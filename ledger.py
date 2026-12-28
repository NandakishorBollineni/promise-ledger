"""Promise Ledger: commitment-aware memory resolution on top of Meko.

Every memory row is one event about one promise. The resolver rebuilds the state
machine (promised -> withdrawn / fulfilled / superseded) before anything is said
to the customer, so a stale promise can never be repeated back to them.
"""
import json, os, re, time
import meko

AGENT = "support:promise-ledger"
DATAPACK = os.environ.get("MEKO_DATAPACK_ID", "")
FIELD = re.compile(r"(\w+)=([^|]+)")
MONTHS = ["January","February","March","April","May","June","July","August","September","October","November","December"]

def parse_memory(text):
    rec = {}
    for k, v in FIELD.findall(text.split("\n")[0]):
        rec[k.strip()] = v.strip()
    rec["_raw"] = text
    return rec

def build_memory(promise_id, customer, order, at, kind, state, text, extra=""):
    return (f"promise_id={promise_id} | customer={customer} | order={order} | at={at} | "
            f"kind={kind} | state={state}{extra} | text={text}")

def human_date(iso):
    try:
        y, m, d = iso.split("-")
        return f"{int(d)} {MONTHS[int(m)-1]}"
    except Exception:
        return iso

def lower_first(s):
    s = (s or "").strip().rstrip(".")
    return s[0].lower() + s[1:] if s[:1].isupper() and not s[:2].isupper() else s

# ---------------------------------------------------------------- retrieval
def search(message, conversation_id, limit=8):
    out = {"calls": [], "hits": [], "latency_ms": None, "token_savings": None}
    t0 = time.time()
    try:
        res = meko.call("context_search", {
            "query": message, "conversation_id": conversation_id,
            "agent_id": AGENT, "datapack_id": DATAPACK or None,
            "limit": limit, "force_source": "memory",
        })
        out["calls"].append("context_search")
    except Exception as e:
        return {"calls": ["context_search failed: " + str(e)[:120]], "hits": [], "latency_ms": 0,
                "token_savings": None, "error": str(e)}
    rows = []
    if isinstance(res, dict):
        r = res.get("results")
        if isinstance(r, dict):
            rows = r.get("memory") or []
        elif isinstance(r, list):
            rows = r
        out["token_savings"] = res.get("token_savings")
        out["match_quality"] = res.get("match_quality")
    for row in rows:
        text = row.get("memory") or row.get("text") or row.get("content") or ""
        rec = parse_memory(text)
        if not rec.get("promise_id"):
            continue
        rec["score"] = row.get("score") or row.get("raw_similarity_score") or 0
        rec["id"] = row.get("id") or ""
        out["hits"].append(rec)
    out["hits"].sort(key=lambda h: -(h.get("score") or 0))
    out["latency_ms"] = int((time.time() - t0) * 1000)
    return out

# ---------------------------------------------------------------- resolution
RANK = {"withdrawn": 0, "superseded": 1, "active": 2, "fulfilled": 3}

def resolve(hits):
    by = {}
    for h in hits:
        by.setdefault(h["promise_id"], []).append(h)
    promises = []
    for pid, events in by.items():
        events.sort(key=lambda e: (e.get("at", ""), 0 if e.get("kind") == "promise" else 1))
        base = next((e for e in events if e.get("kind") == "promise"), events[0])
        latest = events[-1]
        state = (latest.get("state") or base.get("state") or "active").lower()
        promises.append({
            "promise_id": pid,
            "customer": base.get("customer", ""),
            "order": base.get("order", ""),
            "promised_at": base.get("at", ""),
            "promise_text": base.get("text", ""),
            "state": state,
            "state_at": latest.get("at", ""),
            "state_text": latest.get("text", "") if latest is not base else "",
            "events": [{"at": e.get("at"), "state": e.get("state"), "text": e.get("text"), "id": e.get("id")} for e in events],
            "superseded_rows": [{"at": e.get("at"), "state": e.get("state"), "text": e.get("text"), "id": e.get("id")}
                                for e in events[:-1] if (e.get("state") or "").lower() != state],
            "top_score": max((e.get("score") or 0) for e in events),
        })
    promises.sort(key=lambda p: (RANK.get(p["state"], 9), -p["top_score"]))
    return promises

def pick(message, promises, hits):
    """Which promise is the customer actually asking about?"""
    if not promises:
        return None
    m = message.lower()
    orders = set(re.findall(r"\b(\d{4})\b", m))
    for p in promises:
        if p["order"] and p["order"] in orders:
            return p
    for p in promises:
        name = p["customer"].split("@")[0].replace(".", " ")
        for token in name.split():
            if len(token) > 2 and token in m:
                return p
    if hits:
        top = hits[0]
        for p in promises:
            if p["promise_id"] == top["promise_id"]:
                return p
    return promises[0]

# ---------------------------------------------------------------- language
def _pick(seed, options):
    return options[sum(ord(c) for c in seed) % len(options)]

def compose(message, promises, hits):
    p = pick(message, promises, hits)
    if p is None:
        return ("I've looked through your file and there's no promise or open credit against this, "
                "so nothing is owed or pending on our side. Tell me what you're seeing and I'll "
                "take it from there."), "none", None

    seed = message.strip().lower()
    order = p["order"]
    what = lower_first(p["promise_text"])
    if p["state"] == "withdrawn":
        lead = _pick(seed, [
            "I'm not going to tell you it's on the way, because it isn't.",
            "I'd rather be straight with you than give you the easy answer.",
            "Here's the honest version, and I'm sorry it isn't what you were told.",
        ])
        body = (f' There is a promise on your file from {human_date(p["promised_at"])} ({p["promise_id"]}): '
                f'"{what}". On {human_date(p["state_at"])} it was withdrawn: {lower_first(p["state_text"])}.')
        close = (" I can put a replacement through at no charge today, or pass the whole file to a "
                 "supervisor if you'd rather push for the refund.")
        return lead + body + close, "withdrawn", p

    if p["state"] == "fulfilled":
        return (f'That one is already settled. The promise from {human_date(p["promised_at"])} '
                f'({p["promise_id"]}) was closed on {human_date(p["state_at"])}: "{lower_first(p["state_text"])}". '
                f"If it has not reached you, say so and I'll chase it today rather than make you ask twice."), "fulfilled", p

    if p["state"] == "superseded":
        return (f'The older agreement no longer applies, so please do not rely on it. What stands now '
                f'({p["promise_id"]}, {human_date(p["state_at"])}): "{lower_first(p["state_text"])}". '
                f"That is what I would act on today."), "superseded", p

    return (f'Your promise from {human_date(p["promised_at"])} is still live: "{what}"' + ("" if str(order) in what else f" for order {order}") + ' '
            f'({p["promise_id"]}). Nothing has changed since, so you do not need to chase it. '
            f"If it slips past the date you were given, come back to me and I will escalate it the same day."), "active", p

def naive_answer(message, hits):
    """What a plain retrieval agent does: trust the closest match and repeat it."""
    if not hits:
        return "I don't have anything on file for that."
    top = hits[0]
    return (f"Good news - {lower_first(top.get('text',''))} is on its way. Thanks for your patience!")
