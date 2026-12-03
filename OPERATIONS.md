# Operating model (sample)

Designed for production; operated as a prototype. Owners and thresholds are illustrative.

## 1. Release gate
- [ ] Conduct-risk team has reviewed `config/escalation.json` (topics, phrases, teams)
- [ ] Procedure owners have confirmed status, audience and review dates of their procedures
- [ ] `bka eval` passes on the tuning and held-out sets (conduct recall 1.0); a new held-out set written if the old one was used for tuning
- [ ] Every must-pass answer case passes on the target model (not only simulated)
- [ ] Data protection has reviewed redaction and the log format
- [ ] Owner and backup named; previous tag kept for rollback

## 2. Rollout
Pilot with one contact-centre team for six weeks. Success metric fixed before launch: no conduct case answered as a routine question (zero tolerance), at least 70% of questions answered or correctly escalated, thumbs-down below 10%, and every content gap with an owner within a week. Widen to branches if all hold; stop if any conduct miss occurs.

## 3. Monitoring
| Signal | Source | Frequency | Alert |
|---|---|---|---|
| Conduct misses | sampled answers reviewed by the conduct team (20 a week) | weekly | any |
| Routes and "not found" rate | KM report | weekly | not found above 25% |
| Content gaps and overdue reviews | KM report actions | weekly | gap without owner after a week |
| Satisfaction | thumbs-down per procedure | weekly | above 15% with 20 or more uses |
| Answer grounding | `check_answer.py` on sampled answers | weekly | any failure |

Format: `ops/sample-monitoring-log.csv` (invented data).

## 4. Feedback into evals
Every confirmed wrong route or wrong answer becomes a labelled question in `data/gold/questions.jsonl` (and a must-pass answer case if the answer agent was at fault) before the fix ships.

## 5. Change and drift
Re-run `bka eval` and the answer regression set on any change to procedures' status, the escalation phrases, the retrieval settings, the skill or the model version; roll back if conduct recall drops below 1.0.

## 6. Incident runbook
| Incident | Detected by | Contain | Follow-up |
|---|---|---|---|
| A conduct case answered as routine | conduct review, complaint | add the phrase; re-route; contact the customer through the right team | new labelled question |
| Customer data in a log or pack | data protection review | purge the log lines; fix redaction | new redaction test |
| Answer from a superseded or wrong-audience procedure | staff feedback | correct the procedure metadata | new labelled question |
| Injected text in a procedure obeyed | review, check_answer | revert the procedure; stop the assistant for that audience | new injection case |

## 7. Ownership and retirement
Owner: head of knowledge management. Backup: conduct-risk lead. Review every quarter with procedure owners. Retire when the bank's knowledge platform provides routing, citations and the same KM report natively.
