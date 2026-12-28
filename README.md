# Promise Ledger

A support agent whose memory keeps the **state** of every promise it made, not just the text of it.

Built for **ContextCon: Remember Everything** (HackerEarth x YugabyteDB), theme *Never Solve It Twice*.

## The problem this fixes

A support agent promises a customer a refund. Four days later finance declines it. The next agent, or the same one in a new session, retrieves the promise, sees a confident sentence about money, and tells the customer it is on its way. That is not a retrieval failure. The retrieval worked. The memory just had no idea the promise had died.

## What Promise Ledger does

Every row in Meko is **one event about one promise**, written with a small header so state can be rebuilt:

```
promise_id=PR-1042 | customer=ravi.menon@example.com | order=5512 | at=2026-12-02 | kind=promise | state=active | text=Refund of Rs 2,400 ... promised within five business days
promise_id=PR-1042 | customer=ravi.menon@example.com | order=5512 | at=2026-12-09 | kind=status  | state=withdrawn | text=Finance declined ... offered a free replacement instead
```

On each message the agent:

1. calls Meko `context_search` for the customer's history,
2. groups the rows by `promise_id` and takes the **latest** event as the current state (active / withdrawn / fulfilled / superseded),
3. answers from that state, naming the records, and refuses to repeat a promise it knows is dead,
4. writes the exchange back to Meko with `conversation_add_message`, including the reasoning, so the decision trace is in Meko too.

Beside the reply the app shows what a plain retrieval agent would have said from the same search. On the seeded hard case that line is *"Good news - refund of Rs 2,400 ... is on its way"*, which is exactly the sentence that costs a company money.

## Try to break it

The button **Add a contradicting record, then re-ask** writes a new withdrawal row into Meko for the promise currently on screen and re-runs the same question. The answer flips from "still live" to "withdrawn" with no code change and no redeploy.

## Run it

```bash
export MEKO_API_KEY=mko_tkn_...      # Meko portal -> Settings -> API keys
export MEKO_DATAPACK_ID=<datapack>   # the datapack that holds the promise rows
python3 app.py                       # http://localhost:8000
```

Seed data lives in `seed.py`. It writes four customers: a refund promised then withdrawn, a replacement still live, a refund already paid with a bank reference (a second refund would be a double payout), and a promise that was replaced by a bigger one.

## Stack

Python standard library only, plus Meko's MCP endpoint (`https://mcp.mekodata.ai/mcp`). No database, no vector store, no framework: Meko is the memory layer.
