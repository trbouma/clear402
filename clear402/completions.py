"""OpenAI Chat Completions transport over the existing Clear402 payment path."""

import hashlib
import json
import time

from aiohttp import web

from . import coding, conversation, hosted


def error(status, message, code, **headers):
    kind = "server_error" if status >= 500 else "invalid_request_error"
    return web.json_response(
        {"error": {"message": message, "type": kind, "param": None, "code": code}},
        status=status,
        headers=headers,
    )


def parse_chat(data, history_turns, *, question_limit=500):
    if not isinstance(data, dict) or set(data) - {"model", "messages", "stream", "n"}:
        raise ValueError("Supported fields: model, messages, stream=false and n=1.")
    if (
        data.get("stream", False) is not False
        or type(data.get("n", 1)) is not int
        or data.get("n", 1) != 1
    ):
        raise ValueError("Only one non-streaming completion is supported.")
    model, messages = data.get("model"), data.get("messages")
    if not isinstance(model, str) or not model:
        raise ValueError("Choose a model from /v1/models.")
    if (
        not isinstance(messages, list)
        or len(messages) > 2 * history_turns + 1
        or len(messages) % 2 != 1
    ):
        raise ValueError(
            "Send complete conversation turns followed by one user message."
        )
    for i, item in enumerate(messages):
        if (
            not isinstance(item, dict)
            or set(item) != {"role", "content"}
            or item["role"] != ("assistant" if i % 2 else "user")
            or not isinstance(item["content"], str)
        ):
            raise ValueError(
                "Alternate plain text user and assistant messages, starting with user."
            )
    message = messages[-1]["content"].strip()
    if not 1 <= len(message) <= question_limit:
        raise ValueError(f"Enter a message of up to {question_limit} characters.")
    try:
        message.encode("utf-8")
        history = conversation.validate_history(
            [
                {
                    "question": messages[i]["content"],
                    "answer": messages[i + 1]["content"],
                }
                for i in range(0, len(messages) - 1, 2)
            ],
            history_turns,
            question_limit=question_limit,
        )
    except ValueError:
        raise ValueError(
            "Invalid text or conversation history. Check /api/terms."
        ) from None
    return model, message, history


def register(
    app, routes, describe, charge, history_turns, changes,
    pilot=None, briefing=None, coding_pilot=None, meters=None, meter=None, retired=(), sessions=None,
):
    offers = {}
    for policy, model in routes.items():
        offers.setdefault(model, []).append(policy)

    async def models(request):
        if sessions and sessions.present(request):
            return sessions.discovery(request, coding_pilot, changes, meters, retired)
        operation = request.query.get("operation")
        if operation in ("metered", "metered-coding"):
            data = [
                item.describe() for item in (meters or {}).values()
                if item.available and item.structured == (operation == "metered-coding")
            ]
            return web.json_response(
                {"object": "list", "data": data},
                headers={"Cache-Control": "no-store"},
            )
        if briefing and request.query.get("operation") == "briefings":
            return briefing.models()
        if pilot and request.query.get("operation") == "decisions":
            return pilot.models()
        return web.json_response(
            {
                "object": "list",
                "data": [
                    {
                        "id": model,
                        "object": "model",
                        "created": 0,
                        "owned_by": "clear402",
                        "clear402": [describe(p) for p in policies],
                    }
                    for model, policies in offers.items() if model not in retired
                ],
            }
        )

    async def complete(request):
        if sessions and sessions.present(request):
            return await sessions.complete(request)
        try:
            route = (meters or {}).get(request.query.get("route"))
            reader = request
            if route and route.context_bytes and (
                route.extended or "X-Clear402-Metered" in request.headers
            ):
                reader = request.clone(client_max_size=route.context_bytes)
            data = await reader.json()
        except web.HTTPRequestEntityTooLarge:
            return error(413, "Request too large.", "request_too_large")
        except (ValueError, LookupError, RecursionError, web.HTTPBadRequest):
            return error(400, "Expected a JSON request.", "invalid_json")
        if selected := (meters or {}).get(request.query.get("route")):
            return await meter(selected, request, data)
        if "X-Clear402-Metered" in request.headers:
            return error(400, "Metered offer unavailable.", "invalid_route")
        try:
            is_coding = coding_pilot is not None and coding.requested(data)
            if is_coding:
                model, message, history = coding.parse(data)
            else:
                model, message, history = parse_chat(data, history_turns)
        except RecursionError:
            return error(400, "Conversation too deeply nested.", "invalid_messages")
        except ValueError as exc:
            detail = "Invalid coding conversation" if is_coding else str(exc)
            return error(400, detail, "invalid_messages")
        if model not in offers:
            return error(404, "Unknown model. Check /v1/models.", "model_not_found")
        # Resolve from the trusted rate sheet before inspecting any bearer material.
        selectors = {"route": "route_id", "mint": "mint", "unit": "unit"}
        query = request.query
        if any(
            k not in selectors or not v or len(query.getall(k)) != 1
            for k, v in query.items()
        ):
            return error(400, "Invalid or duplicate payment selector.", "invalid_route")
        matches = [
            p
            for p in offers[model]
            if (p.unit != "sat" or "route" in query or query.get("unit") == "sat")
            and all(getattr(p, selectors[k]) == v for k, v in query.items())
        ]
        if len(matches) != 1:
            return error(
                400,
                "Select one matching offer with ?route= or ?mint= and unit=. See /v1/models.",
                "ambiguous_offer",
            )
        policy = matches[0]
        if is_coding and policy != coding_pilot.policy:
            return error(400, "Coding unavailable for this offer.", "unsupported_coding")
        # Use the same structured inference and recovery path as Decisions.
        return await purchase(
            request, policy, model, message, history, changes, charge,
            decision=coding_pilot if is_coding else None,
        )

    app.router.add_get("/v1/models", models)
    app.router.add_post("/v1/chat/completions", complete)


async def purchase(
    request, policy, model, message, history, changes, charge, *, decision=None
):
    """Use the same payment header, challenge and recovery contract for both operations."""
    auth = request.headers.getall("Authorization", [])
    tokens = request.headers.getall("X-Cashu", [])
    if auth:
        scheme, _, value = auth[0].partition(" ")
        if (
            len(auth) != 1
            or tokens
            or scheme.lower() != "bearer"
            or "," in value
            or not value.startswith("cashuB")
        ):
            return error(
                400,
                "Send one Cashu token via Bearer or X-Cashu.",
                "invalid_payment",
            )
        tokens = [value]
    keys = request.headers.getall("Idempotency-Key", [])
    selections = request.headers.getall("X-Clear402-Change", [])
    split = changes.get(policy) if selections else None
    if selections and (not split or selections != [split.quote]):
        return error(
            409,
            "Change offer unavailable or stale. Review the terms.",
            "invalid_change_offer",
        )
    if tokens and policy.unit == "sat" and not split:
        return error(
            409,
            "Cashu sats require the current change quote.",
            "invalid_change_offer",
        )
    # Keep the original SDK fallback for exact payments only.
    if tokens and not keys and not split:
        keys = [
            hashlib.sha256(tokens[0].encode("utf-8", "surrogateescape")).hexdigest()
        ]
    response = await charge(
        request, policy, message, history, tokens, keys, split=split, decision=decision
    )
    result = json.loads(response.body)
    if response.status != 200:
        if response.status == 402:
            return error(
                402,
                result["detail"],
                "payment_required",
                **{"X-Cashu": response.headers["X-Cashu"]},
            )
        failure = response.headers.get("X-Clear402-Failure")
        if failure in (
            "provider_unavailable", "purchase_cancelled",
            "coding_output_limit", "coding_invalid_response", "coding_timeout",
        ):
            headers = {"X-Clear402-Failure": failure, "Cache-Control": "no-store"}
            if hosted.PROVIDER_REASON in response.headers:
                headers[hosted.PROVIDER_REASON] = response.headers[hosted.PROVIDER_REASON]
            return error(response.status, result["detail"], failure, **headers)
        return error(response.status, result["detail"], "clear402_error")
    if isinstance(decision, coding.Pilot):
        choice = json.loads(result["detail"])
    elif decision:
        return decision.response(result)
    else:
        choice = {
            "index": 0,
            "message": {"role": "assistant", "content": result["detail"]},
            "finish_reason": "stop",
        }
    # Optional whitespace between tokens does not create a new completion.
    tender = "".join(tokens[0].split())
    completion_id = hashlib.sha256(("completion:" + tender).encode()).hexdigest()[:32]
    return web.json_response(
        {
            "id": "chatcmpl-" + completion_id,
            "object": "chat.completion",
            "created": int(time.time()),
            "model": model,
            "choices": [choice],
            **{
                key: result[key]
                for key in ("settlement", "ticket", "payment")
                if key in result
            },
        }
    )
