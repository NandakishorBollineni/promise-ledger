# Promise Ledger

[![A 73 second demo: the agent refuses to repeat a refund that was withdrawn](thumbnail.png)](https://promise-ledger-yop8.onrender.com/video)

Click the still to watch the 73 second demo: https://promise-ledger-yop8.onrender.com/video

A support agent whose memory remembers what happened to each promise it made, not just the sentence it said.

Built for ContextCon: Remember Everything (HackerEarth with YugabyteDB), under the theme Never Solve It Twice.

Live demo (the app itself, no install): https://promise-ledger-yop8.onrender.com

## Why it exists

An agent tells a customer they will get a Rs 2,400 refund. Four days later finance says no. The customer writes again, a new session starts, the agent searches memory, finds the promise, and cheerfully confirms the money is on its way.

Nothing failed to retrieve. The memory just held a sentence with no idea that the promise had since been withdrawn. That is the gap this fills: memory rows carry the state of a commitment, so the agent can tell a dead promise from a live one before it opens its mouth.

## What it does

Each row in Meko is one event about one promise, with a small header so the state can be rebuilt:

```
promise_id=PR-1042 | customer=ravi.menon@example.com | order=5512 | at=2026-12-09 | kind=status | state=withdrawn | text=Finance declined ...
```

When a message arrives the agent searches Meko for that customer's history, groups the rows by promise, and takes the most recent event as the current state: active, withdrawn, fulfilled or superseded. It answers from that state and names the records it used. Then it writes the exchange back to Meko with its reasoning attached, so the decision is traceable later.

Next to the reply the app shows what a plain retrieval agent would have said from the same search. On the seeded hard case that line reads "Good news - refund of Rs 2,400 ... is on its way", which is exactly the sentence that costs a company money.

## Try to break it

There is one button: Add a contradicting record, then re-ask. It writes a new event into Meko for the promise on screen and runs the same question again. The answer changes, because the state changed. No code was edited and nothing was redeployed.

## What is in the box

`app.py` serves the page and the two endpoints. `ledger.py` does the search, the state resolution and the wording. `meko.py` is a small MCP client. `seed.py` writes the four demo customers into a datapack.

The four cases: a refund promised and then declined, a replacement that is still on its way, a refund already paid with a bank reference on file (paying it twice would be money out of the door), and a promise that was replaced by a larger one.

## Run it

```
export MEKO_API_KEY=mko_tkn_...
export MEKO_DATAPACK_ID=<the datapack that holds the promise rows>
python3 app.py
```

Python 3.11, standard library only. Meko is the only external service, reached at https://mcp.mekodata.ai/mcp. There is no database, no vector store and no framework, because Meko is already all three.

Deployment notes and the key rotation step are in DEPLOY.md.

## What it does not do

The replies come from a composer, not a language model. The work being shown off is the memory and the state resolution, and a composer keeps the demo reproducible and free to run. Swap in a model and the same resolved state can be handed to it.

The four customers are invented. The Meko datapack they live in is real, and the button writes to it, so a judge who presses it is changing the same data the app reads.
