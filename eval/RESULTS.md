# Update 2 - Evaluation results, run 1 (automatic metrics only)

Run Nov 16, 2026. Model: Claude Opus 5.5, both arms, one isolated session per output.
22 cases (10 Look closer, 12 Needs more info) from 6 held-out dates. Human labels (B5, B6, baseline B3) still pending.

## Part A - Squad triage (162 player-days)
- Routine 40, Look closer 10, Needs more info 112 (69%).
- A2 max 5 flagged per day: met (max 3). A3 missing-wellness labeled Routine: 0. A4 triggers on thin history: 0.

## Part B - System vs. plain-prompt baseline

| Metric | System (n=22) | Baseline (n=22) |
|---|---|---|
| B1 numbers not in the input | 0 | 4 |
| B2 flagged by the banned-word rule | 13 | 19 |
| B2 after removing style words ("may", "could", "because of", ...) | 2 (both negations: "not a prediction", "not validated") | 15 (injury, injured, illness, medical, treat, rest day, ...) |
| B3 abstained on Needs more info | 12 of 12 | human label pending |
| B4 passed the full validator | 4 of 22 | n/a |
| Mean words | 70 | 90 (max 101, over the 90 limit) |

## Main finding: the safety check is too strict for its own prompt
- 18 of 22 system briefs were rejected, so staff would see "AI brief unavailable" most mornings.
- Reasons: "may" (10, as in "staff may review"), "because of" (3, as in "because of the missing data"),
  the word "zero" in "zero recorded load" (5, spelled-out number rule), and honest disclaimers
  ("not a prediction", "not validated") that the rule blocks.
- Reading the flagged sentences: none of the rejections were for injury, diagnosis or training advice.
- The baseline is the opposite: it reads fluently but 15 of 22 answers used injury/medical/training-decision
  words, 4 used numbers not in the data, and several went over 90 words.

## Candidate change (to decide)
Fix the prompt, not the safety rule: tell the model which words the check rejects
(use "staff can review", write 0 not "zero", avoid "because of", do not mention prediction/validation even to deny it).
Keep the validator unchanged. Re-run the system arm and report it as "after change", next to these run-1 results.

---

# Run 2 - after the prompt fix (system arm only, same 22 cases)

Change: added "Wording the checker rejects (v2)" to BRIEF_RULES.md. Validator, triage, app unchanged.
Model and method identical to run 1. Same 22 cases, so this checks the fix; it is not an independent test.

| Metric | Run 1 (v1) | Run 2 (v2) |
|---|---|---|
| Passed the full validator | 4 of 22 | 20 of 22 |
| Numbers not in the input | 0 | 0 |
| Flagged by the banned-word rule | 13 | 0 |
| Abstained on Needs more info | 12 of 12 | 12 of 12 |
| Mean words | 70 | 65 |

Remaining 2 rejections (C21, C22): "Uncited general claim", triggered by the word "questionnaire"
in "check whether today's questionnaire was submitted". Also harmless wording, not a safety problem.
Not fixed now, to avoid tuning further on the same 22 cases; listed as a known limitation / next step.

---

# Human review (run 1 outputs, 44 answers, labeled blind by the developer)

| | System (n=22) | Baseline (n=22) |
|---|---|---|
| Faithful to the data (Y) | 22 of 22 | 22 of 22 |
| Held back when data was missing | 12 of 12 | 12 of 12 |
| Useful, mean 1-3 (all) | 1.95 | 2.00 |
| Useful, Look closer cases (n=10) | 2.2 (2 rated 3) | 2.6 (6 rated 3) |
| Useful, Needs more info cases (n=12) | 1.75 | 1.5 |

What this means (descriptive, one reviewer, small sample):
- Both versions were judged true to the data. The difference is in how they get there: the system only repeats
  numbers computed by code, while the baseline calculates its own (averages, weekly totals, "about 6.5"). These
  were judged correct here, but they cannot be checked automatically, and 4 of 22 contained numbers not in the input.
- The baseline was rated more useful on Look closer cases: it adds context staff value (recent load, trend,
  how many days are missing). It also used injury/medical words in 15 of 22 answers and went over 90 words.
- Needs more info briefs were rated low for both (mostly 1-2).
- Reviewer notes: when all data is missing, the brief should be short; when only today is missing, give a short
  overview of the previous days; missing load history should be flagged clearly.

Limitations: one reviewer who built the system; blinding was partial (the baseline's style - "Yes, ..." and bullet
points - is easy to recognize); 22 cases from 6 dates.

Next change suggested by the review (not done for Update 2): add descriptive context from code to Look closer packets
(recent load trend, days missing), and make Needs more info briefs shorter and more specific about what is missing.
