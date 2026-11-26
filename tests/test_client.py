import gzip
import io
import json
import os
import sys
import unittest
import urllib.error
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from nse_mcp import client as C  # noqa: E402


class FakeResp(io.BytesIO):
    def __init__(self, body, headers):
        super().__init__(body)
        self.headers = headers

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class ParseTests(unittest.TestCase):
    def test_json_body(self):
        self.assertEqual(C.parse_reply('{"id": 1, "result": {}}', "application/json", 1)["id"], 1)

    def test_event_stream_picks_matching_id(self):
        text = 'event: message\ndata: {"id": 7, "result": {"a": 1}}\n\ndata: {"id": 8, "result": {"a": 2}}\n'
        self.assertEqual(C.parse_reply(text, "text/event-stream", 8)["result"]["a"], 2)

    def test_tool_result_variants(self):
        self.assertEqual(C.tool_result("t", {"structuredContent": {"x": 1}}), {"x": 1})
        self.assertEqual(C.tool_result("t", {"content": [{"type": "text", "text": '{"y": 2}'}]}), {"y": 2})
        self.assertEqual(C.tool_result("t", {"content": [{"type": "text", "text": "plain"}]}), "plain")
        with self.assertRaises(C.MCPError):
            C.tool_result("t", {"isError": True, "content": [{"type": "text", "text": "bad symbol"}]})


class TransportTests(unittest.TestCase):
    def _ok(self, payload, gz=True):
        body = json.dumps(payload).encode()
        if gz:
            body = gzip.compress(body)
        return FakeResp(body, {"Content-Type": "application/json", "Content-Encoding": "gzip" if gz else "",
                               "Mcp-Session-Id": "s1"})

    def test_retries_502_then_succeeds(self):
        err = urllib.error.HTTPError("u", 502, "Bad Gateway", {}, None)
        seq = [err, self._ok({"jsonrpc": "2.0", "id": 1, "result": {"ok": True}})]

        def fake_open(req, timeout=None):
            x = seq.pop(0)
            if isinstance(x, Exception):
                raise x
            return x
        c = C.Client("bhavcopy", backoff=0)
        with mock.patch("urllib.request.urlopen", fake_open):
            self.assertEqual(c._rpc("ping"), {"ok": True})
        self.assertEqual(c.session, "s1")

    def test_4xx_is_not_retried(self):
        calls = []

        def fake_open(req, timeout=None):
            calls.append(1)
            raise urllib.error.HTTPError("u", 404, "Not Found", {}, None)
        c = C.Client("bhavcopy", backoff=0)
        with mock.patch("urllib.request.urlopen", fake_open):
            with self.assertRaises(C.MCPError):
                c._rpc("ping")
        self.assertEqual(len(calls), 1)

    def test_jsonrpc_error(self):
        c = C.Client("bhavcopy", backoff=0)
        with mock.patch("urllib.request.urlopen",
                        lambda req, timeout=None: self._ok({"id": 1, "error": {"message": "nope"}}, gz=False)):
            with self.assertRaises(C.MCPError):
                c._rpc("tools/list")


if __name__ == "__main__":
    unittest.main()
