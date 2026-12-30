"""Run with the extension's isolated Python. No Keychain access or paid calls."""

import base64
import hashlib
import json
import os
import struct
import sys
import tempfile
import time
import unittest
import zlib
from pathlib import Path
from unittest.mock import patch

import httpx
import server as s
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

KEY = "sk-" + "a" * 64


def png():
    def chunk(kind, data):
        return (
            struct.pack(">I", len(data))
            + kind
            + data
            + struct.pack(">I", zlib.crc32(kind + data))
        )

    return (
        s.PNG[:8]
        + chunk(b"IHDR", struct.pack(">IIBBBBB", 1024, 1024, 8, 0, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(bytes(1025 * 1024)))
        + chunk(b"IEND", b"")
    )


def signed(row):
    row.pop("rate_version", None)
    return dict(
        row,
        rate_version=hashlib.sha256(
            json.dumps(["session-image-v1", row], sort_keys=True).encode()
        ).hexdigest(),
    )


class Tests(unittest.TestCase):
    def setUp(self):
        self.approve = self.enterContext(patch.object(s, "approve"))
        self.launch = self.enterContext(patch.object(s.subprocess, "run"))
        self.launch.return_value.returncode = 0
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.terms = signed(
            dict(
                **s.ASSET,
                model=s.MODEL,
                provider="openrouter",
                max_tender=100000,
                n=1,
                size="1024x1024",
                quality="low",
                output_format="png",
                response_format="b64_json",
                download_seconds=86400,
                max_prompt_chars=1500,
                pricing="metered-v2",
                output_per_million=25000000,
                input_per_million=0,
                cached_input_per_million=0,
                max_charge=5000,
                denominator=1000000,
                rounding="ceil_total",
            )
        )
        self.balance = dict(**s.ASSET, state="active", available=145000, reserved=0)
        self.calls = []
        self.paid = {}
        self.drop = False
        self.corrupt = False
        self.expired = False

    def mock(self, r):
        self.assertEqual(str(r.url).split("/v1/")[0], s.ORIGIN)
        if r.method == "GET":
            if r.url.path == "/v1/session/balance":
                return httpx.Response(200, json=self.balance)
            self.assertEqual(r.url.path, "/v1/images/models")
            return httpx.Response(200, json={"object": "list", "data": [self.terms]})
        self.assertEqual(r.url.path, "/v1/images/generations")
        rid = r.headers["Idempotency-Key"]
        self.calls.append((rid, r.content))
        if rid not in self.paid:
            raw = png()
            now = int(time.time()) - (90000 if self.expired else 0)
            fixed = "price" in self.terms
            receipt = {
                "terms": self.terms,
                "id": "c" * 64,
                "charged": 5000 if fixed else 4900,
                "remaining": 140000,
                "created": now,
                "expires_at": now + 86400,
                "sha256": hashlib.sha256(raw).hexdigest(),
            }
            if not fixed:
                receipt.update(
                    usage={
                        "prompt_tokens": 99,
                        "completion_tokens": 196,
                        "total_tokens": 295,
                    }
                )
            self.paid[rid] = {
                "receipt": receipt,
                "data": [
                    {
                        "media_type": "image/png",
                        "b64_json": base64.b64encode(raw).decode(),
                    }
                ],
            }
        if self.drop:
            self.drop = False
            raise httpx.ReadTimeout("lost response")
        body = self.paid[rid]
        if self.expired:
            return httpx.Response(
                410,
                json={"error": {"code": "image_expired"}, "receipt": body["receipt"]},
            )
        if self.corrupt:
            body = dict(body, receipt=dict(body["receipt"], charged=1))
        return httpx.Response(200, json=body)

    def call(self, key=KEY, **args):
        with httpx.Client(
            transport=httpx.MockTransport(self.mock), base_url=s.ORIGIN
        ) as client:
            return s.run(client, key.encode(), self.home, **args)

    def test_discovery(self):
        self.assertTrue(self.call()["ready"])
        for changed in [
            {"available": 4999},
            {"available": 0, "reserved": 5000},
            {"state": "depleted"},
        ]:
            self.balance.update(changed)
            self.assertFalse(self.call()["ready"])
            with self.assertRaises(s.Problem):
                self.call(prompt="test")
        self.balance.update(unit="other")
        with self.assertRaises(s.Problem):
            self.call()
        self.assertFalse(self.calls)

    def test_offer_validation(self):
        for change in [
            {"rate_version": "0" * 64},
            {"model": "other"},
            {"max_charge": 5001},
            {"output_per_million": 25000001},
            {"input_per_million": 1},
            {"keyset_id": "other"},
        ]:
            row = dict(self.terms, **change)
            with self.assertRaises(s.Problem):
                s.verify_offer(row if "rate_version" in change else signed(row))

    def test_lost_response(self):
        self.drop = True
        text = "A private prompt for this illustration"
        first = self.call(prompt=text)
        rid = first["request_id"]
        self.launch.assert_not_called()
        self.assertEqual(first["status"], "unconfirmed")
        self.assertEqual(self.call()["pending_requests"], [rid])
        with self.assertRaises(s.Problem):
            self.call(key="sk-" + "b" * 64, recover=rid)
        self.balance.update(available=0, reserved=145000)
        self.terms = {}
        result = self.call(recover=rid)
        self.assertEqual(result["charged"], 4900)
        self.assertEqual(
            self.launch.call_args.args[0],
            ["/usr/bin/open", "-b", "com.apple.Preview", result["path"]],
        )
        self.assertNotIn(
            "CUSTOM_COMPUTE_SAFEBOX_API_KEY", self.launch.call_args.kwargs["env"]
        )
        self.assertEqual(result["preview"], "launch requested")
        self.assertIn("Do not call read_image", result["detail"])
        self.assertNotIn("iVBOR", json.dumps(result))
        self.assertEqual(Path(result["path"]).read_bytes(), png())
        self.assertEqual(self.call(prompt=text), result)
        self.assertEqual(len(set(self.calls)), 1)
        self.assertEqual(len(self.paid), 1)
        journal = (self.home / ".clear402-images" / "requests.sqlite3").read_bytes()
        self.assertNotIn(text.encode(), journal)
        self.assertNotIn(KEY.encode(), journal)

    def test_preview_failure_preserves_settlement(self):
        self.launch.return_value.returncode = 1
        self.launch.side_effect = [
            OSError(),
            s.subprocess.TimeoutExpired("open", 8),
            self.launch.return_value,
        ]
        for variant in (1, 2, 3):
            result = self.call(prompt="snow", variant=variant)
            self.assertEqual(result["status"], "saved")
            self.assertEqual(result["preview"], "open manually")
            self.assertEqual(result["charged"], 4900)
            self.assertEqual(Path(result["path"]).read_bytes(), png())
            self.assertEqual(self.call()["pending_requests"], [])
            self.assertEqual(len(self.calls), variant)

    def test_fixed_and_variation(self):
        self.terms = signed(
            dict(
                {
                    k: v
                    for k, v in self.terms.items()
                    if k
                    not in (
                        "pricing",
                        "output_per_million",
                        "input_per_million",
                        "cached_input_per_million",
                        "max_charge",
                        "denominator",
                        "rounding",
                    )
                },
                price=5000,
            )
        )
        self.assertEqual(self.call(prompt="lake")["charged"], 5000)
        self.call(prompt="lake", variant=2)
        self.assertEqual(len(self.paid), 2)

    def test_corrupt_and_conflicting_file(self):
        self.corrupt = True
        first = self.call(prompt="lake")
        self.launch.assert_not_called()
        self.assertEqual(first["status"], "unconfirmed")
        self.assertFalse((self.home / "Pictures").exists())
        self.corrupt = False
        rid = first["request_id"]
        folder = self.home / "Pictures" / "Clear402"
        folder.mkdir(parents=True)
        dest = folder / (rid + ".png")
        dest.write_bytes(b"keep")
        self.assertEqual(self.call(recover=rid)["status"], "unconfirmed")
        self.assertEqual(dest.read_bytes(), b"keep")
        self.launch.assert_not_called()

    def test_expired(self):
        self.expired = True
        result = self.call(prompt="lake")
        self.launch.assert_not_called()
        self.assertIsNone(result["path"])
        self.assertEqual(result["status"], "download expired")

    def test_cancel(self):
        self.approve.side_effect = s.Problem("cancel")
        with self.assertRaises(s.Problem):
            self.call(prompt="lake")
        self.assertFalse(self.calls)
        self.assertEqual(self.call()["pending_requests"], [])

    def test_prompt(self):
        for value in ["", KEY, "a" * 1501, "abc\nxyz"]:
            with self.assertRaises(s.Problem):
                self.call(prompt=value)
        self.assertFalse(self.calls)


class Protocol(unittest.IsolatedAsyncioTestCase):
    async def test_stdio(self):
        command = StdioServerParameters(
            command=sys.executable,
            args=["-I", str(Path(s.__file__).resolve())],
            env={"CUSTOM_COMPUTE_SAFEBOX_API_KEY": "invalid"},
        )
        async with stdio_client(command) as (r, w), ClientSession(r, w) as session:
            await session.initialize()
            tools = (await session.list_tools()).tools
            self.assertEqual(
                {t.name: t.annotations.readOnlyHint for t in tools},
                {"image_offer": True, "generate_image": False, "recover_image": False},
            )
            for tool in tools:
                if tool.name != "image_offer":
                    self.assertIn("Do not call read_image", tool.description)
            self.assertTrue((await session.call_tool("image_offer", {})).isError)
            self.assertTrue(
                (
                    await session.call_tool(
                        "generate_image", {"prompt": "test", "variant": 0}
                    )
                ).isError
            )


if __name__ == "__main__":
    os.umask(0o077)
    unittest.main()
