"""A small, dependency-free client for NSE's public MCP servers (Streamable HTTP, JSON-RPC 2.0).

    from nse_mcp import Client
    c = Client("bhavcopy")                    # or "live", or any MCP URL
    c.tools()                                 # tools/list
    c.call("get_52_week_high_low", {"symbol": "RELIANCE"})

The servers need no login. They answer gzip and, now and then, HTTP 502, so every request
is retried (429, 5xx, timeouts and resets) with a short back-off.
"""
import gzip
import json
import threading
import time
import urllib.error
import urllib.request

SERVERS = {
    "bhavcopy": "https://mcp.nseindia.in/bhavcopy/cm/mcp",   # end-of-day Bhavcopy data, ~5 years
    "live": "https://mcp.nseindia.in/cmmkt/mcp",              # CM Market Live snapshots, delayed
}
PROTOCOL = "2025-06-18"
USER_AGENT = "nse-mcp-agents/0.1 (+https://github.com/shivendra-agarwal/nse-mcp-agents)"


class MCPError(Exception):
    """A transport failure, a JSON-RPC error, or a tool that reported isError."""


class Client:
    def __init__(self, server="bhavcopy", timeout=60, retries=3, backoff=1.5):
        self.url = SERVERS.get(server, server)
        self.timeout = timeout
        self.retries = retries
        self.backoff = backoff
        self.session = None
        self._id = 0
        self._lock = threading.Lock()
        self._initialized = False

    # -- transport ---------------------------------------------------------------------------

    def _post(self, payload):
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
            "Accept-Encoding": "gzip",
            "MCP-Protocol-Version": PROTOCOL,
            "User-Agent": USER_AGENT,
        }
        if self.session:
            headers["Mcp-Session-Id"] = self.session
        req = urllib.request.Request(self.url, json.dumps(payload).encode("utf-8"), headers, method="POST")
        body = ctype = None
        err = None
        for attempt in range(self.retries + 1):
            if attempt:
                time.sleep(self.backoff * attempt)
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as r:
                    sid = r.headers.get("Mcp-Session-Id")
                    if sid:
                        self.session = sid
                    body = r.read()
                    if r.headers.get("Content-Encoding") == "gzip" or body[:2] == b"\x1f\x8b":
                        body = gzip.decompress(body)
                    ctype = r.headers.get("Content-Type", "")
                break
            except urllib.error.HTTPError as e:
                err = e
                if e.code < 500 and e.code != 429:
                    break
            except (urllib.error.URLError, OSError) as e:
                err = e
        if body is None:
            raise MCPError("NSE MCP request to %s failed: %s" % (self.url, err))
        return parse_reply(body.decode("utf-8", "replace"), ctype, payload.get("id"))

    def _rpc(self, method, params=None, notify=False):
        payload = {"jsonrpc": "2.0", "method": method, "params": params or {}}
        if not notify:
            with self._lock:
                self._id += 1
                payload["id"] = self._id
        resp = self._post(payload)
        if notify:
            return None
        if resp is None:
            raise MCPError("empty reply to %s" % method)
        if "error" in resp:
            e = resp["error"]
            raise MCPError("%s: %s" % (method, e.get("message", e) if isinstance(e, dict) else e))
        return resp.get("result")

    def initialize(self):
        if not self._initialized:
            self.server_info = self._rpc("initialize", {
                "protocolVersion": PROTOCOL, "capabilities": {},
                "clientInfo": {"name": "nse-mcp-agents", "version": "0.1"}})
            self._rpc("notifications/initialized", notify=True)
            self._initialized = True
        return self.server_info

    # -- MCP methods -------------------------------------------------------------------------

    def tools(self):
        self.initialize()
        return (self._rpc("tools/list") or {}).get("tools", [])

    def call(self, name, args=None):
        """Call a tool. Returns parsed JSON when the tool answers JSON, else the text."""
        self.initialize()
        res = self._rpc("tools/call", {"name": name, "arguments": args or {}}) or {}
        return tool_result(name, res)


def parse_reply(text, ctype, want_id):
    """A JSON body or a text/event-stream body -> the JSON-RPC message for `want_id`."""
    if not text.strip():
        return None
    if "text/event-stream" in (ctype or ""):
        msgs = []
        for line in text.splitlines():
            if line.startswith("data:") and line[5:].strip():
                try:
                    msgs.append(json.loads(line[5:].strip()))
                except ValueError:
                    continue
        for m in msgs:
            if m.get("id") == want_id:
                return m
        return msgs[-1] if msgs else None
    return json.loads(text)


def tool_result(name, res):
    if res.get("isError"):
        msg = " ".join(c.get("text", "") for c in res.get("content", []) if isinstance(c, dict))
        raise MCPError("%s: %s" % (name, msg.strip() or "tool error"))
    if res.get("structuredContent") is not None:
        return res["structuredContent"]
    text = "\n".join(c.get("text", "") for c in res.get("content", [])
                     if isinstance(c, dict) and c.get("type") == "text")
    try:
        return json.loads(text)
    except ValueError:
        return text


_local = threading.local()


def thread_client(server="bhavcopy"):
    """One Client per thread and server, for thread pools."""
    cache = getattr(_local, "clients", None)
    if cache is None:
        cache = _local.clients = {}
    if server not in cache:
        cache[server] = Client(server)
    return cache[server]
