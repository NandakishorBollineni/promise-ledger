"""Minimal MCP client for Meko Cloud (streamable HTTP, JSON-RPC over POST)."""
import json, os, re, urllib.request, urllib.error

MCP_URL = os.environ.get("MEKO_MCP_URL", "https://mcp.mekodata.ai/mcp")
KEY = os.environ.get("MEKO_API_KEY", "")
UA = "meko-mcp-installer/1.0"

class MekoError(RuntimeError):
    pass

def _post(payload, session=None, timeout=60):
    headers = {
        "Authorization": "Bearer " + KEY,
        "User-Agent": UA,
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
    }
    if session:
        headers["Mcp-Session-Id"] = session
    req = urllib.request.Request(MCP_URL, data=json.dumps(payload).encode(), headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        sid = r.headers.get("Mcp-Session-Id")
        body = r.read().decode("utf-8", "replace")
    if not body.strip():
        return {}, (session or sid)
    data = None
    for line in body.splitlines():
        if line.startswith("data: "):
            data = json.loads(line[6:])
    if data is None:
        try:
            data = json.loads(body)
        except Exception:
            raise MekoError("unparseable response: " + body[:300])
    if "error" in data:
        raise MekoError(str(data["error"])[:500])
    return data.get("result", data), (session or sid)

def call(tool, args, session=None):
    init = {"jsonrpc": "2.0", "id": 1, "method": "initialize",
            "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                       "clientInfo": {"name": "promise-ledger", "version": "1.0"}}}
    _, session = _post(init, session)
    _post({"jsonrpc": "2.0", "method": "notifications/initialized"}, session)
    res, _ = _post({"jsonrpc": "2.0", "id": 2, "method": "tools/call",
                    "params": {"name": tool, "arguments": args}}, session)
    # result: {content:[{type:text,text:...}], isError?}
    if isinstance(res, dict) and res.get("isError"):
        raise MekoError("tool error: " + json.dumps(res)[:400])
    texts = []
    if isinstance(res, dict):
        for c in res.get("content", []) or []:
            if c.get("type") == "text":
                texts.append(c.get("text", ""))
    raw = "\n".join(texts)
    try:
        return json.loads(raw)
    except Exception:
        return {"_raw": raw}
