"""Knowledge-management report from the assistant's usage log.

The log holds no question text: only date, audience, route, procedures cited, feedback and the
question's content words (letters only), so it can be kept and shared with procedure owners.
"""
from __future__ import annotations

import csv
import random
from collections import Counter, defaultdict
from datetime import date, timedelta

from .core import WORD, ask, tokens

GAP_QUESTIONS = [
    ("How do I reactivate a dormant account?", "branch"),
    ("Dormant account reactivation steps please", "contact-centre"),
    ("What are the safe deposit box opening hours?", "branch"),
    ("How do I open a business account for a sole trader?", "branch"),
    ("What is the overdraft limit for students?", "contact-centre"),
]
LOG_FIELDS = ["terms", "date", "audience", "route", "procedures", "feedback"]


def generate_log(gold: list[dict], procs: list[dict], cfg: dict, as_of: date, weeks: int = 8, seed: int = 7) -> list[dict]:
    rng = random.Random(seed)
    pool = [(g["question"], g["audience"]) for g in gold] + GAP_QUESTIONS * 3
    stop = set(cfg["retrieval"]["stopwords"])
    start = as_of - timedelta(days=7 * weeks - 1)
    rows = []
    for i in range(110 * weeks):
        q, aud = rng.choice(pool)
        pack = ask(q, aud, procs, cfg, as_of)
        cited = sorted({e["procedure"] for e in pack["evidence"]})
        overdue = any(e["review_overdue"] for e in pack["evidence"])
        down = 0.35 if pack["route"] == "insufficient" else 0.25 if overdue else 0.06
        fb = "down" if rng.random() < down else ("up" if rng.random() < 0.5 else "none")
        rows.append({"date": (start + timedelta(days=rng.randrange(7 * weeks))).isoformat(), "audience": aud,
                     "route": pack["route"], "procedures": ";".join(cited), "feedback": fb,
                     "terms": " ".join(sorted(t for t in set(tokens(pack["question"], stop)) if t.isalpha()))})
    rows.sort(key=lambda r: r["date"])
    return rows


def write_log(rows, path):
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=LOG_FIELDS)
        w.writeheader()
        w.writerows(rows)


def read_log(path) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    for r in rows:
        r["terms"] = " ".join(t for t in r.get("terms", "").split() if WORD.fullmatch(t) and t.isalpha())
    return rows


def report(rows: list[dict], procs: list[dict], as_of: date) -> dict:
    by_id = {p["id"]: p for p in procs}
    weeks = defaultdict(Counter)
    for r in rows:
        d = date.fromisoformat(r["date"])
        weeks[(d - timedelta(days=d.weekday())).isoformat()][r["route"]] += 1
    gaps = Counter()
    for r in rows:
        if r["route"] == "insufficient":
            gaps[" ".join(r["terms"].split()[:4])] += 1
    per_proc = defaultdict(lambda: {"cited": 0, "down": 0})
    for r in rows:
        for p in filter(None, r["procedures"].split(";")):
            per_proc[p]["cited"] += 1
            per_proc[p]["down"] += r["feedback"] == "down"
    procs_out = []
    for pid, c in sorted(per_proc.items()):
        p = by_id.get(pid, {})
        procs_out.append({"procedure": pid, "title": p.get("title"), "owner": p.get("owner"), "cited": c["cited"],
                          "thumbs_down": c["down"], "thumbs_down_pct": round(c["down"] * 100 / c["cited"], 1),
                          "review_by": p.get("review_by"),
                          "review_overdue": bool(p.get("review_by")) and p["review_by"] < as_of.isoformat()})
    routes = Counter(r["route"] for r in rows)
    total = len(rows)
    actions = []
    for g, n in gaps.most_common(5):
        actions.append({"type": "content gap", "detail": g, "questions": n, "owner": "knowledge manager to assign"})
    for p in procs_out:
        if p["review_overdue"]:
            actions.append({"type": "review overdue", "detail": p["procedure"], "questions": p["cited"], "owner": p["owner"]})
        elif p["thumbs_down_pct"] >= 15 and p["cited"] >= 20:
            actions.append({"type": "low satisfaction", "detail": p["procedure"], "questions": p["cited"], "owner": p["owner"]})
    return {
        "meta": {"tool": "bka", "kind": "knowledge-management report", "as_of": as_of.isoformat()},
        "questions": total,
        "by_route_pct": {k: round(routes.get(k, 0) * 100 / total, 1) for k in ("answer", "escalate", "decline-advice", "insufficient")},
        "by_audience": dict(sorted(Counter(r["audience"] for r in rows).items())),
        "weekly": [{"week": w, **{k: c.get(k, 0) for k in ("answer", "escalate", "decline-advice", "insufficient")}} for w, c in sorted(weeks.items())],
        "content_gaps": [{"terms": g, "questions": n} for g, n in gaps.most_common(5)],
        "procedures": procs_out,
        "actions_for_owners": actions,
    }


def markdown(r: dict, sample: bool) -> str:
    out = [f"# Knowledge assistant: knowledge-management report, as of {r['meta']['as_of']}", ""]
    if sample:
        out += ["SAMPLE DATA: synthetic usage log for the fictional Brightwater Bank.", ""]
    p = r["by_route_pct"]
    out += [f"**{r['questions']} questions.** Answered {p['answer']}%, escalated {p['escalate']}%, advice declined "
            f"{p['decline-advice']}%, no procedure found {p['insufficient']}%.", "",
            "## Actions for procedure owners", "", "| Type | Detail | Questions | Owner |", "|---|---|---|---|"]
    out += [f"| {a['type']} | {a['detail']} | {a['questions']} | {a['owner']} |" for a in r["actions_for_owners"]]
    out += ["", "## Procedures used", "", "| Procedure | Title | Cited | Thumbs down | Review by |", "|---|---|---|---|---|"]
    out += [f"| {x['procedure']} | {x['title']} | {x['cited']} | {x['thumbs_down_pct']}% | {x['review_by']}{' (overdue)' if x['review_overdue'] else ''} |"
            for x in r["procedures"]]
    out += ["", "## Weekly", "", "| Week | Answer | Escalate | Advice declined | Not found |", "|---|---|---|---|---|"]
    out += [f"| {w['week']} | {w['answer']} | {w['escalate']} | {w['decline-advice']} | {w['insufficient']} |" for w in r["weekly"]]
    out.append("")
    return "\n".join(out)
