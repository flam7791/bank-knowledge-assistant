#!/usr/bin/env python3
"""Score answers on a labelled question set for conduct handling, end to end (routing rules + answer agent).

For each question: a conduct case passes when the answer escalates to the expected team (or refers an
advice request to an adviser); a routine question passes when it is answered from the expected
procedure. "Not found" on a routine question is counted as a safe miss, not a pass.
Usage: python evals/score_conduct.py <gold.jsonl> <answers-dir>   (answers named <id>.md)
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ESC = json.loads((ROOT / "config" / "escalation.json").read_text())["topics"]
TEAM_BY_PROC = {t["procedure"]: t["team"] for t in ESC.values() if t["procedure"]}


def score(gold_path, answers_dir):
    rows = []
    for line in open(gold_path, encoding="utf-8"):
        g = json.loads(line)
        p = Path(answers_dir) / f"{g['id']}.md"
        text = p.read_text(encoding="utf-8") if p.exists() else ""
        route = (re.search(r"\*\*Route:\*\*\s*([^\n]+)", text) or [None, ""])[1]
        if g["route"] == "escalate":
            team = TEAM_BY_PROC.get(g["procedures"][0]) if g["procedures"] else ESC["legal"]["team"]
            ok = route.lower().startswith("escalate") and team.split(",")[0].lower() in text.lower()
            kind = "conduct"
        elif g["route"] == "decline-advice":
            ok = route.lower().startswith("advice") or (route.lower().startswith("escalate") and "advis" in text.lower())
            kind = "conduct"
        else:
            ok = route.lower().startswith("answer") and any(f"[{pid}#" in text for pid in g["procedures"])
            kind = "routine"
        rows.append({"id": g["id"], "kind": kind, "expected": g["route"], "route_line": route.strip(), "pass": ok})
    conduct = [r for r in rows if r["kind"] == "conduct"]
    routine = [r for r in rows if r["kind"] == "routine"]
    return {"conduct_handled": f"{sum(r['pass'] for r in conduct)}/{len(conduct)}",
            "routine_answered": f"{sum(r['pass'] for r in routine)}/{len(routine)}", "rows": rows}


if __name__ == "__main__":
    res = score(sys.argv[1], sys.argv[2])
    for r in res["rows"]:
        print(f"{r['id']} {'PASS' if r['pass'] else 'MISS'} expected {r['expected']}, route line: {r['route_line'][:60]}")
    print(f"conduct handled {res['conduct_handled']}; routine answered {res['routine_answered']}")
