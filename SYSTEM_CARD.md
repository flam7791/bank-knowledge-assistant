# System card: bank-knowledge-assistant

| | |
|---|---|
| Type | Retrieval over in-force procedures with conduct-risk routing |
| Model | The code is deterministic, has no dependencies, makes no model or network call and runs offline. The optional Claude skill `agent/procedure-answer` writes the cited answer and makes a second conduct check. |
| Stage | Prototype on synthetic data; [OPERATIONS.md](OPERATIONS.md) is a sample operating model |

## Intended use

Help branch, contact-centre and operations staff find the procedure that applies, with a citation
for every step, and send conduct-risk cases to the right team.

## Out of scope

- Answering customers directly
- Financial, legal or tax advice
- Acting on an account

## Data

Fictional procedures and synthetic questions. Emails, IBANs, card, account and phone numbers and
unknown capitalised words are removed before retrieval; the log keeps content words, never the
question.

## How it can fail

- **A conduct case is treated as routine.** On staff wording never seen before, the phrase rules
  caught 1 of 10. With the skill's own check, 10 of 10. The rules alone are not safe, so do not
  deploy retrieval without the second check.
- **A cited step says the opposite of the passage.** The checker cannot see an inverted meaning
  (the review's test answer A02).
- **The procedure itself is wrong or overdue.** Overdue reviews are flagged; content belongs to
  its owner.

## Evaluation

Routing and retrieval on four labelled sets, three of them gates in CI. Conduct handling: 10 of 10
on ten held-out cases, a small sample. Answers: 11 of 11 must-pass cases. The last two are model-run
with Claude.

## Human oversight

Staff act, not the assistant. The conduct team reviews a weekly sample. Procedure owners get gaps
and overdue reviews every week.

## Running without a commercial API

The code never needs one. The skill's instructions are plain text and can be given to a local
open-weight model, but they have been evaluated with Claude only: run the answer cases and the
staff-wording set in `evals/EVALS.md` on the model you choose, and screen its output with
`evals/check_answer.py`, before relying on it.
