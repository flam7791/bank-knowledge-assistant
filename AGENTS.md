# AGENTS.md

Instructions for coding agents working in this repository.

## Commands

```bash
python -m unittest discover -s tests
PYTHONPATH=src python -m bka --as-of 2026-11-30 eval                                  # tuning set, gated
PYTHONPATH=src python -m bka --as-of 2026-11-30 eval --gold data/gold/heldout.jsonl   # held-out, gated
PYTHONPATH=src python -m bka --as-of 2026-11-30 km --out reports/example --sample
python evals/make_cases.py
python evals/check_answer.py <pack.json> <answer.md>
python tools/check_limits.py --platform claude-skill agent/procedure-answer
python tools/scrub_check.py .
```

## Invariants nobody may weaken

1. Conduct recall stays at 1.0: never remove an escalation phrase or lower the gate to make a change pass.
2. Redaction runs before retrieval, routing and logging; the evidence pack and the usage log never hold customer data or question text.
3. Superseded and draft procedures, and procedures outside the employee's audience, never reach the pack.
4. A weak match is "not found"; never lower `min_score` or `min_coverage` without re-running both gold sets and writing a new held-out set.
5. Never tune on `data/gold/heldout.jsonl` or `data/gold/staff_heldout.jsonl`; record every held-out run in `evals/EVALS.md`. Phrase rules are a floor, not the safeguard: the answer agent's conduct check (skill Rule 2) stays.
6. The answer agent cites every step, promises nothing and gives no advice; `check_answer.py` screens it.
7. No runtime dependencies and no model calls in the pipeline.
