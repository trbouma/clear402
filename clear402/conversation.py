"""Bounded, client-supplied exchanges. Only the gateway assigns model roles."""

DEFAULT_TURNS = 4
MAX_TURNS = 8
MAX_CHARS = 6000


def validate_history(history, limit, *, question_limit=500):
    if not isinstance(history, list) or len(history) > limit:
        raise ValueError("Invalid conversation length")
    pairs = []
    remaining = MAX_CHARS
    for pair in history:
        if not isinstance(pair, dict) or set(pair) != {"question", "answer"}:
            raise ValueError("Expected a question and answer")
        question, answer = pair["question"], pair["answer"]
        for text in (question, answer):
            if not isinstance(text, str) or not text.strip():
                raise ValueError("Empty conversation text")
            text.encode("utf-8")
            remaining -= len(text)
        if len(question) > question_limit or remaining < 0:
            raise ValueError("Conversation too long")
        # Canonical key order keeps retry digests stable across JSON clients.
        pairs.append({"question": question, "answer": answer})
    return pairs


def messages(message, history):
    result = [
        {
            "role": "system",
            "content": "Answer briefly. This is Clear402. Each question requires payment in Clear Mint Notes accepted by Acorn after HTTP 402. Repeating the same paid request returns the saved response.",
        }
    ]
    for pair in history:
        result.append({"role": "user", "content": pair["question"]})
        result.append({"role": "assistant", "content": pair["answer"]})
    result.append({"role": "user", "content": message})
    return result


async def respond(infer, model, message, history):
    if history:
        return await infer(model, message, history=history)
    return await infer(model, message)
