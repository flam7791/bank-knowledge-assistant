# Changelog

## v0.1.1 - 2026-12-22

No behaviour change.

- System card: intended use, what is out of scope, how it can fail, evaluation and human oversight.
- `aief check --strict` in CI, so the repository is held to the portfolio's engineering standards.

## v0.1.0 - 2026-12-03
- First public version: `bka` (procedure corpus with status, audience and review dates; redaction of customer data; conduct-risk routing; BM25 over in-force passages with a "not found" rule; evidence packs; routing and retrieval evaluation on tuning and held-out sets with CI gates; synthetic usage log and knowledge-management report; a fictional bank as sample).
- Conduct routing v0.2.0 and `procedure-answer` Claude skill v0.2.0 after the independent review: a second conduct layer in the answer agent, measured on staff wording it never saw.
- 15 unit tests, 78 labelled questions in four sets, 12 answer cases, 14 end-to-end conduct runs, 20 adversarial answers, CI workflow.
