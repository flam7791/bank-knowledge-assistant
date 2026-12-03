"""bka command line: ask, eval, log, km."""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

from . import core, evaluate, km


def _ctx(args):
    return core.load_procedures(args.procedures), core.load_config(args.config), date.fromisoformat(args.as_of)


def cmd_ask(args) -> int:
    procs, cfg, as_of = _ctx(args)
    pack = core.ask(args.question, args.audience, procs, cfg, as_of)
    text = json.dumps(pack, indent=2, ensure_ascii=False)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
        print(f"route: {pack['route']} ({pack['route_reason']}); {len(pack['evidence'])} passage(s). Evidence pack in {args.out}")
    else:
        print(text)
    return 0


def cmd_eval(args) -> int:
    procs, cfg, as_of = _ctx(args)
    res = evaluate.evaluate(evaluate.load_gold(args.gold), procs, cfg, as_of)
    th = core.load_json(Path(args.config) / "thresholds.json")
    print(f"{res['questions']} questions: route accuracy {res['route_accuracy']}, conduct recall {res['conduct_recall']}, "
          f"hit@k {res['hit_at_k']}, insufficient precision {res['insufficient_precision']}")
    for m in res["misses"]:
        print(f"  miss {m['id']}: expected {m['expected_route']} {m['expected_procedures']}, got {m['route']} {m['retrieved']}")
    if args.out:
        Path(args.out).write_text(json.dumps({k: v for k, v in res.items() if k != "rows"}, indent=2) + "\n", encoding="utf-8")
    failed = [k for k in ("conduct_recall", "route_accuracy", "hit_at_k", "insufficient_precision")
              if res[k] is not None and res[k] < th[k]]
    for k in failed:
        print(f"FAIL: {k} {res[k]} below {th[k]}")
    return 1 if failed else 0


def cmd_log(args) -> int:
    procs, cfg, as_of = _ctx(args)
    rows = km.generate_log(evaluate.load_gold(args.gold), procs, cfg, as_of)
    km.write_log(rows, args.out)
    print(f"Wrote {len(rows)} synthetic log rows to {args.out}")
    return 0


def cmd_km(args) -> int:
    procs, _, as_of = _ctx(args)
    r = km.report(km.read_log(args.log), procs, as_of)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "km_facts.json").write_text(json.dumps(r, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (out / "km_report.md").write_text(km.markdown(r, args.sample), encoding="utf-8")
    print(f"{r['questions']} questions; {len(r['actions_for_owners'])} action(s) for procedure owners. Report in {out}")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="bka", description=__doc__)
    ap.add_argument("--config", default=str(core.CONFIG))
    ap.add_argument("--procedures", default="data/sample/procedures")
    ap.add_argument("--as-of", default=date.today().isoformat())
    sp = ap.add_subparsers(dest="cmd", required=True)
    a = sp.add_parser("ask", help="build the evidence pack for one staff question")
    a.add_argument("question")
    a.add_argument("--audience", required=True, choices=["branch", "contact-centre", "operations"])
    a.add_argument("--out")
    a.set_defaults(fn=cmd_ask)
    e = sp.add_parser("eval", help="score routing and retrieval on the labelled questions; exit 1 below thresholds")
    e.add_argument("--gold", default="data/gold/questions.jsonl")
    e.add_argument("--out")
    e.set_defaults(fn=cmd_eval)
    g = sp.add_parser("log", help="write a synthetic usage log")
    g.add_argument("--gold", default="data/gold/questions.jsonl")
    g.add_argument("--out", default="data/sample/usage_log.csv")
    g.set_defaults(fn=cmd_log)
    k = sp.add_parser("km", help="knowledge-management report from a usage log")
    k.add_argument("--log", default="data/sample/usage_log.csv")
    k.add_argument("--out", default="reports/latest")
    k.add_argument("--sample", action="store_true")
    k.set_defaults(fn=cmd_km)
    args = ap.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
