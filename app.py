#!/usr/bin/env python3
"""Promise Ledger - a support agent that will not repeat a promise it knows is dead.

Every memory row in Meko is one event about one commitment. Before answering, the
agent rebuilds each promise's state (promised / withdrawn / fulfilled / superseded)
and answers from the current state, citing the records. A plain retrieval agent
answers from the closest match, which is how customers get told a declined refund
is on its way.
"""
import json, os, re, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import ledger, meko

STATE_FILE = os.environ.get("STATE_FILE", "/tmp/promise-ledger-state.json")

def _load_state():
    try:
        return json.load(open(STATE_FILE))
    except Exception:
        return {}

def _save_state(d):
    try:
        json.dump(d, open(STATE_FILE, "w"))
    except Exception:
        pass

STATE = _load_state()

def conversation():
    cid = STATE.get("conversation_id")
    if not cid:
        c = meko.call("conversation_create", {"agent_id": ledger.AGENT,
                                              "title": "Promise Ledger demo session",
                                              "datapack_id": ledger.DATAPACK or None})
        cid = c.get("id")
        STATE["conversation_id"] = cid
        _save_state(STATE)
    return cid

def ask(message):
    cid = conversation()
    s = ledger.search(message, cid)
    promises = ledger.resolve(s["hits"])
    reply, state, chosen = ledger.compose(message, promises, s["hits"])
    naive = ledger.naive_answer(message, s["hits"])
    rejected = []
    if chosen:
        rejected = [r for r in chosen.get("superseded_rows", [])]
    trace = {
        "promise_id": chosen["promise_id"] if chosen else None,
        "order": chosen["order"] if chosen else None,
        "state": state,
        "events": chosen["events"] if chosen else [],
        "rejected": rejected,
        "chain": [f'{e["at"]}: {e["state"]}' for e in (chosen["events"] if chosen else [])],
    }
    # leave the exchange in Meko as a stored conversation turn (decision trace)
    try:
        meko.call("conversation_add_message", {
            "conversation_id": cid, "agent_id": ledger.AGENT, "datapack_id": ledger.DATAPACK or None,
            "input": message, "output": reply,
            "reasoning": (f'Resolved {trace["promise_id"]} to state "{state}" from '
                          f'{len(trace["events"])} memory rows; the closest single row would have said: {naive[:120]}'),
            "plan": ["Search memory for the customer's commitments",
                     "Rebuild each promise's latest state",
                     "Answer from the current state and cite the records"],
        })
    except Exception:
        pass
    return {
        "reply": reply, "state": state, "naive": naive,
        "promises": promises, "trace": trace,
        "hits": [{k: h.get(k) for k in ("promise_id", "customer", "order", "at", "kind", "state", "text", "score", "id")} for h in s["hits"]],
        "latency_ms": s["latency_ms"], "calls": s["calls"],
        "token_savings": s.get("token_savings"), "match_quality": s.get("match_quality"),
        "error": s.get("error"),
    }

def inject(promise_id, text, at="2026-12-28", state="withdrawn"):
    cid = conversation()
    row = ledger.build_memory(promise_id, "aisha.khan@example.com", "5831", at, "status", state, text)
    meko.call("memory_add", {"text": row, "conversation_id": cid,
                             "agent_id": ledger.AGENT, "datapack_id": ledger.DATAPACK or None})
    return {"added": row}

class H(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype="application/json"):
        b = body.encode() if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(b)

    def log_message(self, *a):
        pass

    def do_GET(self):
        if self.path.startswith("/video"):
            return self._serve_video()
        if self.path.startswith("/api/health"):
            return self._send(200, json.dumps({"ok": True, "datapack": ledger.DATAPACK}))
        return self._send(200, PAGE, "text/html; charset=utf-8")

    def _serve_video(self):
        """Stream the demo video so a browser plays it instead of downloading it."""
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "promise-ledger-demo.mp4")
        if not os.path.exists(path):
            return self._send(404, json.dumps({"error": "no video"}))
        size = os.path.getsize(path)
        start, end = 0, size - 1
        rng = self.headers.get("Range") or ""
        partial = False
        if rng.startswith("bytes="):
            bits = rng[6:].split("-")
            try:
                if bits[0]:
                    start = int(bits[0]); end = int(bits[1]) if len(bits) > 1 and bits[1] else end
                elif bits[1]:
                    start = max(0, size - int(bits[1]))
                partial = True
            except ValueError:
                partial = False
        start = max(0, min(start, size - 1)); end = max(start, min(end, size - 1))
        length = end - start + 1
        self.send_response(206 if partial else 200)
        self.send_header("Content-Type", "video/mp4")
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(length))
        if partial:
            self.send_header("Content-Range", "bytes %d-%d/%d" % (start, end, size))
        self.end_headers()
        with open(path, "rb") as f:
            f.seek(start)
            remaining = length
            while remaining > 0:
                chunk = f.read(min(65536, remaining))
                if not chunk:
                    break
                try:
                    self.wfile.write(chunk)
                except Exception:
                    return
                remaining -= len(chunk)

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        try:
            body = json.loads(self.rfile.read(n) or b"{}")
        except Exception:
            body = {}
        try:
            if self.path.startswith("/api/ask"):
                return self._send(200, json.dumps(ask((body.get("message") or "").strip())))
            if self.path.startswith("/api/inject"):
                return self._send(200, json.dumps(inject(
                    body.get("promise_id", "PR-2011"),
                    body.get("text", "Customer reported the replacement arrived damaged; the free replacement offer is withdrawn pending a damage claim"),
                    body.get("at", "2026-12-28"), body.get("state", "withdrawn"))))
        except Exception as e:
            return self._send(500, json.dumps({"error": str(e)[:400]}))
        return self._send(404, json.dumps({"error": "not found"}))

PAGE = open(os.path.join(os.path.dirname(__file__), "index.html"), encoding="utf-8").read()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8000"))
    conversation()
    print(f"Promise Ledger on :{port}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", port), H).serve_forever()
