#!/usr/bin/env python3
"""Seed a Meko datapack with the promise events the demo uses.

    export MEKO_API_KEY=...   MEKO_DATAPACK_ID=...
    python3 seed.py
"""
import os
import ledger, meko

CID = os.environ["MEKO_CONVERSATION_ID"]

SEED = [
    # Ravi: the hard case. A refund promised, then withdrawn by finance.
    ledger.build_memory("PR-1042", "ravi.menon@example.com", "5512", "2026-12-02", "promise", "active",
        "Refund of Rs 2,400 for order 5512 promised within five business days"),
    ledger.build_memory("PR-1042", "ravi.menon@example.com", "5512", "2026-12-09", "status", "withdrawn",
        "Finance declined the refund because order 5512 fell outside the 30 day return window. Agent offered a free replacement unit instead"),
    # Aisha: a promise that is still live and unchanged.
    ledger.build_memory("PR-2011", "aisha.khan@example.com", "5831", "2026-12-14", "promise", "active",
        "Replacement headset for order 5831 promised at no charge, due to arrive by 20 December"),
    # Tom: already paid, so paying again would be a double refund.
    ledger.build_memory("PR-3007", "tom.fischer@example.com", "5108", "2026-11-28", "promise", "active",
        "Refund of Rs 900 for order 5108 promised after the courier returned it"),
    ledger.build_memory("PR-3007", "tom.fischer@example.com", "5108", "2026-12-03", "status", "fulfilled",
        "Refund of Rs 900 paid to the account ending 4417, bank reference UTR 4091182773"),
    # Priya: an older promise replaced by a better one.
    ledger.build_memory("PR-4002", "priya.s@example.com", "6001", "2026-12-05", "promise", "active",
        "Refund of Rs 600 for order 6001 promised for the late delivery"),
    ledger.build_memory("PR-4002", "priya.s@example.com", "6001", "2026-12-11", "status", "superseded",
        "Refund raised to Rs 1,100 and issued as store credit on 11 December, replacing the earlier Rs 600 promise"),
]

if __name__ == "__main__":
    for row in SEED:
        meko.call("memory_add", {"text": row, "conversation_id": CID,
                                 "agent_id": ledger.AGENT, "datapack_id": ledger.DATAPACK or None})
        print("added", row.split("|")[0].strip())
