# Design decisions

| # | Decision | Alternatives considered | Why |
|---|---|---|---|
| D1 | Conduct-risk routing runs before retrieval and overrides it | Let the model notice sensitive topics | A bereavement or a scam handled as a routine question is the failure a bank cannot accept; whole-word phrase lists are auditable by the conduct team |
| D2 | Advice is declined, not answered carefully | A disclaimer | Staff giving customers advice without the permission to do so is a regulatory breach whatever the wording |
| D3 | Redaction before anything else | Redact only in logs | Names and account numbers then never reach retrieval, the pack, the model or the log |
| D4 | In-force, audience-filtered passages only | Rank superseded versions lower | A lower-ranked wrong limit can still be quoted; excluded is safer |
| D5 | "Not found" from a score and a coverage threshold | Always answer from the best match | A weak match passed off as knowledge is worse than an honest gap, and the gap feeds the KM loop |
| D6 | BM25 with no dependencies | Embeddings | Explainable, runs anywhere; procedures use the same words as staff questions. Embeddings are a later option, measured on the same gold sets |
| D7 | Conduct recall gated at 1.0 in CI | An average quality score | A single conduct miss matters more than many retrieval wins |
| D8 | The usage log keeps content words, not questions | Full transcripts | Staff type customer details; the KM loop needs topics, not people |
| D9 | One held-out set, reported separately and honestly | Tune on everything | Shows how far the rules generalise; the run log says when it stopped being unseen |
