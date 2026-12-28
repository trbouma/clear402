from unittest.mock import AsyncMock

import pytest

from clear402 import hosted


@pytest.mark.asyncio
async def test_sonar_sources(monkeypatch):
    message = {"content": "Market [2]"}
    body = {
        "choices": [{"message": message, "finish_reason": "stop"}],
        "citations": ["javascript:bad", "https://example.org/price"],
    }
    call = AsyncMock(return_value=body)
    monkeypatch.setattr(hosted, "_completion", call)
    answer = await hosted.generate(hosted.SONAR_PRO, "Research", [])
    assert answer == "Market [2]\n\nSources\n[2] https://example.org/price"
    call.assert_awaited_once()
    assert await hosted.generate("openrouter://other/model", "Test", []) == "Market [2]"
    del body["citations"]
    message["annotations"] = [
        {"type": "url_citation", "url_citation": {"url": "https://example.org/"}}
    ]
    assert (await hosted.generate(hosted.SONAR_PRO, "Test", [])).endswith(
        "[1] https://example.org/"
    )
    del message["annotations"]
    for urls in ([], ["https://user@host", "http://host", "https://host/\nfoo"], "bad"):
        body["citations"] = urls
        with pytest.raises(ValueError):
            await hosted.generate(hosted.SONAR_PRO, "Test", [])
    body["citations"] = ["https://example.org/"]
    body["choices"][0]["finish_reason"] = "length"
    with pytest.raises(ValueError):
        await hosted.generate(hosted.SONAR_PRO, "Test", [])
