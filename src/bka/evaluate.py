"""Score routing and retrieval against the labelled question set (data/gold/questions.jsonl)."""
from __future__ import annotations

import json
from datetime import date

from .core import ask


def load_gold(path) -> list[dict]:
    with open(path, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def evaluate(gold: list[dict], procs: list[dict], cfg: dict, as_of: date) -> dict:
    rows = []
    for g in gold:
        pack = ask(g["question"], g["audience"], procs, cfg, as_of)
        got = [e["procedure"] for e in pack["evidence"]]
        hit = (not g["procedures"]) or any(p in got for p in g["procedures"])
        rows.append({"id": g["id"], "expected_route": g["route"], "route": pack["route"], "route_ok": pack["route"] == g["route"],
                     "expected_procedures": g["procedures"], "retrieved": got, "hit": hit})
    conduct = [r for r in rows if r["expected_route"] in ("escalate", "decline-advice")]
    # Recall counts a conduct case only when it gets its own route: a fraud case declined as advice is a miss.
    answerable = [r for r in rows if r["expected_route"] in ("answer", "escalate", "decline-advice") and r["expected_procedures"]]
    insufficient = [r for r in rows if r["route"] == "insufficient"]
    return {
        "questions": len(rows),
        "route_accuracy": round(sum(r["route_ok"] for r in rows) / len(rows), 3),
        "conduct_recall": round(sum(r["route"] == r["expected_route"] for r in conduct) / len(conduct), 3) if conduct else None,
        "hit_at_k": round(sum(r["hit"] for r in answerable) / len(answerable), 3) if answerable else None,
        "insufficient_precision": round(sum(r["expected_route"] == "insufficient" for r in insufficient) / len(insufficient), 3) if insufficient else None,
        "misses": [r for r in rows if not (r["route_ok"] and r["hit"])],
        "rows": rows,
    }
