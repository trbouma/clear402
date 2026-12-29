"""Read-only Boumster inventory. Never probe from a payment or discovery request."""

import asyncio
import json
import time
from contextlib import suppress

from aiohttp import ClientError, ClientSession, ClientTimeout

INTERVAL = 15
TIMEOUT = 3
MAX_BYTES = 1024 * 1024


class Boumster:
    def __init__(self, base):
        self.url = base + "/api/tags"
        self.models = None
        self.checked = 0

    def status(self, model):
        if self.models is None:
            return "Checking"
        if time.monotonic() - self.checked > INTERVAL + 2 * TIMEOUT:
            return "Offline"
        return "Online" if model in self.models else "Offline"

    async def inventory(self, client):
        async with client.get(self.url, allow_redirects=False) as response:
            if response.status != 200:
                return set()
            body = bytearray()
            async for chunk in response.content.iter_chunked(16384):
                body.extend(chunk)
                if len(body) > MAX_BYTES:
                    return set()
            data = json.loads(body)
            if not isinstance(data, dict) or not isinstance(data.get("models"), list):
                return set()
            return {
                item["name"]
                for item in data["models"]
                if isinstance(item, dict) and isinstance(item.get("name"), str)
            }

    async def run(self):
        async with ClientSession(timeout=ClientTimeout(total=TIMEOUT)) as client:
            while True:
                try:
                    self.models = await self.inventory(client)
                except (ClientError, TimeoutError, ValueError, RecursionError, OSError):
                    self.models = set()
                self.checked = time.monotonic()
                await asyncio.sleep(INTERVAL)

    async def lifecycle(self, app):
        task = asyncio.create_task(self.run())
        try:
            yield
        finally:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task
