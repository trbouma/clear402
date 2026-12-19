from pathlib import Path

import pytest
from aiohttp import web
from aiohttp.test_utils import TestServer

from clear402.check_models import check_models


@pytest.mark.asyncio
async def test_vpn_model_probe(monkeypatch):
    monkeypatch.setenv(
        "CLEAR402_ROUTES",
        str(Path(__file__).resolve().parents[1] / "deploy/routes.yaml"),
    )
    app = web.Application()
    models = []
    prompts = []

    async def tags(request):
        return web.json_response({"models": models})

    async def chat(request):
        prompts.append(await request.json())
        return web.json_response({"done": True, "message": {"content": "OK"}})

    app.router.add_get("/api/tags", tags)
    app.router.add_post("/api/chat", chat)
    async with TestServer(app) as server:
        monkeypatch.setenv("CLEAR402_OLLAMA_URL", str(server.make_url("/")))
        with pytest.raises(SystemExit, match="Missing Ollama tags"):
            await check_models(True)
        models.append({"name": "gemma3:1b"})
        await check_models()
        assert not prompts
        await check_models(True)
        assert len(prompts) == 1
        assert prompts[0]["model"] == "gemma3:1b"
