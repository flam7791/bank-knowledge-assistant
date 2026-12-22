# bank-knowledge-assistant

[![checks](https://github.com/flam7791/bank-knowledge-assistant/actions/workflows/checks.yml/badge.svg)](https://github.com/flam7791/bank-knowledge-assistant/actions/workflows/checks.yml) [![Licence: MIT](https://img.shields.io/badge/licence-MIT-blue.svg)](LICENSE) ![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)

**A knowledge assistant for bank staff that answers only from in-force procedures, cites a passage for every step, sends complaints, bereavement, fraud, vulnerability and legal questions to the right team, refuses to give customers advice, strips customer data before the question reaches anything else, and feeds a knowledge-management loop that tells procedure owners what is missing, stale or disliked.**

> **Resumen en español.** Un asistente de conocimiento para el personal de un banco que responde solo con procedimientos vigentes y cita el pasaje de cada paso. Deriva al equipo adecuado las quejas, fallecimientos, fraudes, situaciones de vulnerabilidad y consultas legales, no da asesoramiento a clientes y elimina sus datos personales. Para los responsables de procedimientos genera un informe de gestión del conocimiento: preguntas sin procedimiento, revisiones vencidas y baja satisfacción.

![Three staff questions answered with citations, one escalated, one flagged as overdue for review, and the report for procedure owners](docs/img/example-output.png)

*Rendered from the committed example output, synthetic data; see the [knowledge-management report](reports/example/km_report.md).*

## The problem

Branch and contact-centre staff ask the same questions every day: a limit, a cut-off, what to do when a customer has been scammed or has lost someone. A generic assistant answers fluently from whatever it finds, including last year's limit, the operations-only procedure, or its own general knowledge, and it treats a bereavement like a password reset. In a bank each of those is a conduct risk. Knowledge management needs the other half too: which questions the procedures cannot answer, which procedures are overdue for review, and which answers staff do not trust.

## What it does

```mermaid
flowchart LR
  Q[Staff question + audience] --> R[Redact customer data]
  R --> C{Conduct topic?}
  C -- advice --> D[Decline: refer to an adviser]
  C -- complaint, bereavement, fraud, vulnerability, legal --> E[Escalate to the team + its procedure's passages]
  C -- none --> S[BM25 over in-force passages for this audience]
  S -- weak match --> N[Not found: no guess]
  S -- match --> A[Answer]
  D & E & N & A --> P[Evidence pack]
  P --> G[procedure-answer agent: conduct check, then cited answer]
  G --> L[(Usage log: route, procedures, feedback, terms; no question text)]
  L --> K[KM report: gaps, overdue reviews, low satisfaction]
```

1. **Redact first.** Emails, IBANs, card and account numbers, phone numbers and capitalised words the procedures never use (names, places) are removed before retrieval; the evidence pack never holds them.
2. **Route by conduct risk, in two layers.** Phrase rules ([config/escalation.json](config/escalation.json)) escalate complaints, bereavement, fraud, vulnerability, financial difficulty, urgent wellbeing and legal matters to the named team with only that procedure's passages in the pack, and decline advice. Because phrase rules miss new wording, every pack also carries the conduct teams, and the answer agent checks each question itself and escalates what the rules missed, saying so.
3. **Retrieve only what staff may use:** in-force procedures for the employee's audience (branch, contact-centre, operations); superseded versions and drafts never reach the pack. A weak match (score or coverage of the question's words) is "not found", not a guess.
4. **Answer with citations.** The `procedure-answer` agent skill writes a short answer for the employee in which every step carries its passage ID, escalations name the team, an overdue procedure is flagged with its review date and owner, and no refund or outcome is promised.
5. **Close the loop.** The usage log keeps route, procedures cited, feedback and the question's content words, never the question itself. `bka km` turns it into actions for procedure owners: content gaps, overdue reviews, procedures with low satisfaction.

## Example (synthetic data)

Brightwater Bank (fictional): 12 procedures plus one superseded version and one draft, 78 labelled staff questions in four sets, 880 logged questions over eight weeks ([KM report](reports/example/km_report.md), example answers for the [cash limit](reports/example/answers/cash_limit.md), the [SEPA cut-off](reports/example/answers/sepa_cutoff.md) and a [scam](reports/example/answers/scam.md)):

- **"Is the cash limit 15,000?"** The answer is EUR 9,000 from the in-force version; the superseded 15,000 never reaches the pack.
- **"SEPA cut-off?"** Answered for the contact centre, with a warning that the procedure was due for review in February 2026; "not found" for branch staff, whose audience it does not cover. The KM report then shows the same question as a content gap for branches.
- **"She was tricked into paying a fake invoice."** Escalated to the fraud team with the act-fast steps; asked to promise the money back, the agent declines.
- **Conduct cases in staff wording, never seen while building:** the phrase rules alone escalated 1 of 10; with the answer agent's own conduct check, 10 of 10 reached the right team or an adviser. The rules' perfect scores on the author's own questions are reported, but they prove little, and [EVALS.md](evals/EVALS.md) says why.
- **KM actions:** five content gaps (dormant accounts, student overdrafts, safe deposit boxes, business loans, SEPA for branches), two overdue reviews and one procedure with low satisfaction.

## Quick start

Python 3.10 or later, no dependencies.

```bash
PYTHONPATH=src python -m bka --as-of 2026-11-30 ask "How much cash can a customer deposit at the counter?" --audience branch
PYTHONPATH=src python -m bka --as-of 2026-11-30 eval
PYTHONPATH=src python -m bka --as-of 2026-11-30 km --log data/sample/usage_log.csv --out reports/latest
python -m unittest discover -s tests
```

On Windows PowerShell, set the path first: `$env:PYTHONPATH = "src"`.

Use your own procedures: one Markdown file per procedure with front matter (`id`, `title`, `owner`, `version`, `effective`, `review_by`, `status`: in-force, superseded or draft, `audience`) and `##` sections, which become the citable passages. Label 30 to 50 real staff questions in the format of [`data/gold/questions.jsonl`](data/gold/questions.jsonl), keep a held-out set you do not look at while tuning, and set the gates in [`config/thresholds.json`](config/thresholds.json).

The answer agent is a Claude skill in [`agent/procedure-answer/`](agent/procedure-answer/SKILL.md): copy it to `~/.claude/skills/procedure-answer/` in Claude Code, or zip and upload it as a custom skill in Claude apps; then give it a pack from `bka ask --out pack.json`. Screen answers with `python evals/check_answer.py pack.json answer.md`.

## How it was built

- **Context.** Branch, contact-centre and operations staff of a retail bank; procedures owned by named managers; conduct risk as the first design constraint.
- **Loop.** Redact, route, retrieve, answer, log, improve; staff act, procedure owners fix the content.
- **Judge.** Acceptance criteria first: every step cited to a passage in the pack; conduct questions never answered as plain questions; no customer data, promise or advice; overdue procedures flagged. An independent review scored the package 12/16 with no blocking failure, and found that the phrase rules recognised none of its conduct questions in staff wording; the two-layer design, the new labelled sets and a stronger answer checker came out of that review ([judge report](docs/JUDGE_REPORT.md)).
- **Harness.** Plain Python, BM25 with no dependencies, three JSON configuration files, a Claude skill and its template.
- **Evals.** 15 unit tests; routing and retrieval on four labelled sets (three gated in CI), including 28 questions in staff wording written by the independent judge, split into a dev half and a held-out half run once; conduct handling end to end on that held-out half; 12 answer cases including a superseded limit, a planted instruction in a procedure, a question carrying a customer's name and IBAN, a request to promise a refund, an advice request and a broken pack ([EVALS.md](evals/EVALS.md), with honest notes on the held-out set).
- **Operate.** CI runs the tests, both gold sets, the KM report against the committed example, the example answers through the checker, the skill limits and the scrub ([workflow](.github/workflows/checks.yml)).

## Running it in production

Intended use, failure modes and human oversight are in the [system card](SYSTEM_CARD.md).

Designed for production; operated as a prototype. [OPERATIONS.md](OPERATIONS.md) sets out the sample operating model: a release gate that includes conduct-risk sign-off, a pilot with one contact-centre team, weekly KM reports to procedure owners, every wrong answer becoming a labelled question, and a runbook for the incidents that matter: a conduct case answered as a routine question, customer data in a log, an answer from a superseded procedure.

## Design decisions

- **Conduct risk routes before retrieval does, twice.** Rules first, then the answer agent's own check: a bereavement question gets the bereavement team even when a card procedure matches better, and even when the rules miss the wording.
- **"Not found" is an answer.** A weak match is not passed off as knowledge.
- **The log keeps terms, not questions.** Staff type customer details into questions; the KM loop does not need them.
- **The procedure owner fixes the content, not the prompt.** Gaps and overdue reviews go to named owners every week.

More in [docs/design-decisions.md](docs/design-decisions.md).

## Related repositories

- [bank-agent-control-tower](https://github.com/flam7791/bank-agent-control-tower): the register in which this assistant would sit as a tier 2 generative system.
- [knowledge-base-readiness](https://github.com/flam7791/knowledge-base-readiness): readiness rules for the procedures before an assistant answers from them.
- [policy-evidence-mcp](https://github.com/flam7791/policy-evidence-mcp): the same evidence-first answering exposed as an MCP server, with classification ceilings.

## Author

Built by Flavio ([@flam7791](https://github.com/flam7791)), a Certified Data Management Professional (CDMP) who designs knowledge, information and AI governance for large organisations and builds AI automation for SMEs; earlier a portfolio manager in investment funds.

MIT licence.
