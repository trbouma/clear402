import asyncio
import contextlib
import json
import logging
import os
import secrets
import socket
import subprocess as sp
import sys
import tempfile
import time
import traceback
from pathlib import Path

import yaml

root = Path(__file__).resolve().parent.parent


def say(*args):
    print(*args, file=sys.__stdout__, flush=True)


def port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def ready(p, n):
    for _ in range(100):
        if p.poll() is not None:
            raise RuntimeError("process exited")
        try:
            socket.create_connection(("127.0.0.1", n), 0.2).close()
            return
        except OSError:
            time.sleep(0.05)
    raise TimeoutError()


def child(cmd):
    p = sp.Popen(cmd, stdout=sp.DEVNULL, stderr=sp.DEVNULL)
    processes.append(p)
    return p


async def run():
    from acorn.acorn import Acorn, Keys

    import clear402

    mp, rp = port(), port()
    mint = f"http://127.0.0.1:{mp}"
    relay = f"ws://127.0.0.1:{rp}"
    ready(child(["nak", "serve", "--hostname", "127.0.0.1", "--port", str(rp)]), rp)
    python = str(root / "clear/.venv/bin/python")
    ready(
        child(
            [
                python,
                "-c",
                """import uvicorn,secrets,sys
from pathlib import Path
from clear.config import Settings
from clear.main import create_app
conf=Settings(Path('mint.db'),secrets.token_hex(32),__import__('os').environ.pop('LAB_OPERATOR'),currency_alias='Clear Inference Credits',mint_url=sys.argv[1],mint_service_nsec=secrets.token_hex(32))
uvicorn.run(create_app(conf),host='127.0.0.1',port=int(sys.argv[2]),access_log=False)
""",
                mint,
                str(mp),
            ]
        ),
        mp,
    )
    notes = []
    for i in range(5):
        raw = await asyncio.to_thread(
            sp.check_output,
            [
                python,
                "-c",
                """import json,sys,os
from clear.treasury import issue_units
print(json.dumps(issue_units(sys.argv[1],os.environ['LAB_OPERATOR'],int(sys.argv[2]))))
""",
                mint,
                str(price),
            ],
            stderr=sp.DEVNULL,
        )
        notes.append(json.loads(raw)["token"])
    os.environ.pop("LAB_OPERATOR")
    note = json.loads(raw)
    unit = note["unit"]
    say("Clear issued", note["amount"], unit)

    def wallet(key):
        return Acorn(nsec=key, relays=[relay], home_relay=relay, mints=[mint])

    pk, rk = [Keys().private_key_bech32() for _ in range(2)]
    payer = wallet(pk)
    for w in [payer, wallet(rk)]:
        await w.create_instance(keepkey=True)
        await w.load_data()
    say("Acorn wallets initialized")
    rec = await payer.stage_pasted_clear_token(notes.pop())
    assert (await payer.accept_pending_clear_receipt(rec["event_id"]))["accepted"]
    assert (await payer.get_clear_balances())[0]["amount"] == price
    notes.insert(
        0, (await payer.export_clear_token(mint=mint, unit=unit, amount=price))["token"]
    )
    route = {
        "mint": mint,
        "unit": unit,
        "keyset": note["proofs"][0]["id"],
        "model": model,
        "price": price,
    }
    Path("routes.yaml").write_text(yaml.safe_dump({"routes": [route]}))
    os.environ.update(CLEAR402_RELAY=relay, CLEAR402_NSEC=rk)
    from aiohttp import web

    app = await clear402.startup()
    capability = secrets.token_hex(24)

    origin = f"http://127.0.0.1:{port_number}"

    async def handout(request):
        if (
            request.headers.get("Host") != f"127.0.0.1:{port_number}"
            or request.headers.get("X-Demo") != capability
            or not notes
        ):
            raise web.HTTPForbidden()
        response = web.json_response(notes, headers={"Cache-Control": "no-store"})
        notes.clear()
        return response

    app.router.add_post("/demo-notes", handout)
    runner = web.AppRunner(app, access_log=None)
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", port_number).start()
    url = origin + "/#demo=" + capability
    if "--check" in sys.argv:
        from aiohttp import ClientSession

        async with ClientSession(origin) as client:
            assert (await client.get("/")).status == 200
            terms = await (await client.get("/api/terms")).json()
            assert terms["friendly_name"] == "Clear Inference Credits"
            assert terms["price"] == price
            say("Mint label", terms["friendly_name"])
            batch = await (
                await client.post("/demo-notes", headers={"X-Demo": capability})
            ).json()
            h = {}
            for idx, question in enumerate(["How does 402 work?", "Which mint?"]):
                body = {"message": question}
                assert (await client.post("/api/chat", json=body)).status == 402
                if idx:
                    assert (
                        await client.post("/api/chat", json=body, headers=h)
                    ).status == 409
                h = {"X-Cashu": batch[idx], "Idempotency-Key": secrets.token_hex(16)}
                previous = None
                for _ in range(2):
                    response = await client.post("/api/chat", json=body, headers=h)
                    say("chat", idx + 1, response.status)
                    assert response.status == 200
                    result = await response.json()
                    answer = result["detail"]
                    if early == "1" and not _:
                        assert result["settlement"] == "pending"
                        say("Answer returned while payment pending")
                    if _:
                        assert answer == previous
                    previous = answer
                    say("Ollama reply length", len(answer))
                if early == "1":
                    for attempt in range(120):
                        poll = await client.get(
                            "/api/settlement",
                            headers={"X-Clear402-Ticket": result["ticket"]},
                        )
                        if (await poll.json())["settlement"] == "settled":
                            say("Payment confirmed in background")
                            break
                        await asyncio.sleep(0.5)
                    else:
                        raise TimeoutError("Settlement did not finish")
            receiver = wallet(rk)
            await receiver.load_data()
            assert (await receiver.get_clear_balances())[0]["amount"] == 2 * price
            say(
                "PASS: two paid messages, two retries, one rejected reuse, balance",
                2 * price,
            )
        await runner.cleanup()
        return
    say("Opening local chat. Keep the tab open. Ctrl+C stops the demo.")
    await asyncio.to_thread(sp.run, ["/usr/bin/open", url], check=True)
    try:
        await asyncio.Event().wait()
    finally:
        await runner.cleanup()


processes = []
os.umask(0o077)
with (
    tempfile.TemporaryDirectory() as tmp,
    open(os.devnull, "w") as sink,
    contextlib.redirect_stdout(sink),
    contextlib.redirect_stderr(sink),
):
    os.chdir(tmp)
    port_number = int(os.getenv("CLEAR402_DEMO_PORT", "3342"))
    price = int(os.getenv("CLEAR402_DEMO_PRICE", "1"))
    model = os.getenv("CLEAR402_MODEL", "gemma3:1b")
    early = os.getenv("CLEAR402_EARLY_REPLY", "0")
    os.environ.clear()
    os.environ.update(
        CLEAR402_EARLY_REPLY=early,
        HOME=tmp,
        PATH="/opt/homebrew/bin:/usr/bin:/bin",
        LAB_OPERATOR=secrets.token_hex(32),
        NO_PROXY="*",
    )
    sys.path.insert(0, str(root / "clear402"))
    logging.disable(logging.CRITICAL)
    try:
        asyncio.run(run())
    except KeyboardInterrupt:
        pass
    except Exception as e:  # noqa: BLE001 - redact secrets
        say(
            type(e).__name__,
            [
                (Path(x.filename).name, x.lineno, x.name)
                for x in traceback.extract_tb(e.__traceback__)[-7:]
            ],
        )
        sys.exit(1)
    finally:
        for p in processes:
            p.terminate()
            p.wait()
