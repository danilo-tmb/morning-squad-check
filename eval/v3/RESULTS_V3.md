# Final evaluation - run 3 (v3), automatic metrics

Run Nov 29, 2026. Model: Claude Opus 5.5, both arms, one isolated session per output.
22 cases (10 Look closer, 12 Needs more info) from 6 NEW held-out dates (seed 20261205,
excluding all Update 2 evaluation and timing dates): 2020-01-08, 2020-07-31, 2020-11-21,
2021-01-11, 2021-01-13, 2021-11-26. Rules: BRIEF_RULES v3 (recent context). Validator unchanged.
Human labels pending.

| Metric | System v3 (n=22) | Plain-prompt baseline (n=22) |
|---|---|---|
| Numbers not in the input (B1) | 0 | 4 |
| Flagged by the banned-word rule (B2, raw) | 0 | 16 |
| B2 after removing style words (may, could, because of, ...) | 0 | 13 (injury, injured, prediction, rest day, treat, ...) |
| Abstained on Needs more info (B3) | 12 of 12 | human label pending |
| Passed the full validator (B4) | 22 of 22 | n/a |
| Mean words | 55 (max 76) | 89 (max 101, over the 90 limit) |
| Used the new code-computed recent context | 20 of 22 | n/a |

Compared with earlier runs (system arm):
- Run 1 (v1, Update 2 dates): 4 of 22 passed the validator.
- Run 2 (v2, same 22 cases, wording fix): 20 of 22 passed.
- Run 3 (v3, new dates, recent context + "check-in" wording): 22 of 22 passed.

Run 3 is the first run on cases not used for tuning, so it is the fairest check so far.
Still descriptive only: 22 cases, one model, one reviewer (pending). No predictive claims.

---

# Human review (run 3, partial: 20 of 44 answers graded)

The developer graded labels L01-L20 (blind order), which happen to split evenly:
10 system + 10 baseline (6 Look closer + 4 Needs more info each). L21-L44 were not graded;
the reviewer judged them to repeat the same situations. They are reported as not graded, not filled in.

| | System v3 (n=10) | Baseline (n=10) |
|---|---|---|
| Faithful to the data | 10 of 10 | 10 of 10 |
| Held back when data was missing | 4 of 4 | 4 of 4 |
| Useful, Look closer (n=6) | 2.17 | 2.33 |
| Useful, Needs more info (n=4) | 1.5 | 2.0 |
| Useful, all | 1.9 | 2.2 |

Compared with Update 2 (Look closer usefulness): system 2.2 vs baseline 2.6 then; 2.17 vs 2.33 now.
The added recent context did not clearly raise usefulness. Small samples; one reviewer who built
the system; descriptive only.

Reviewer notes (what staff want):
- Mention the metrics that did not trigger too (e.g. readiness still high).
- When all data is missing, say so plainly; the rest adds little.
- For Needs more info, still give a short view of the most recent records.
- Point out very low values clearly.
- Try to connect changes (e.g. more tired vs a load increase). The system deliberately does not
  infer causes; this is the main trade-off between safety and usefulness.
