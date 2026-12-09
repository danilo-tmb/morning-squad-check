# Update 2 Evaluation Plan (frozen before any run)

Written Nov 16, 2026, before any evaluation output was generated or inspected.
Do not change metrics, sample rules or dates after seeing results.

## What we test

The product does not predict injuries, so we do not score against injury reports.
We test three things staff care about:
1. Does the system flag a small, clear review list each morning?
2. Are the AI explanations faithful to the data, and do they hold back when data is missing?
3. Does it save staff time compared with reviewing the raw data by hand?

## Test data

- 6 frozen held-out dates (`evaluation_date_selection.json`):
  2020-02-08, 2020-03-31, 2020-10-31, 2021-01-10, 2021-06-09, 2021-12-01.
- 2020-02-08 has no wellness responses. It stays in as a missing-data test.
- None of these dates were used for development or the Update 1 demo.

## Part A - Squad triage (code only, all 27 players x 6 dates = 162 player-days)

| ID | Metric | What "good" looks like |
|---|---|---|
| A1 | Status counts per date (Routine / Look closer / Needs more info) | Reported as-is |
| A2 | Flagged (prioritized) players per date | Never more than 5 |
| A3 | Player-days with all current wellness missing that are labeled Routine | 0 |
| A4 | Player-days with fewer than 10 baseline days that get a wellness trigger | 0 |

## Part B - AI explanations vs. a plain-prompt baseline

**Sample (fixed rule, seed 20261024):** for each date, up to 3 Look closer cases
(in the triage priority order) plus up to 2 Needs more info cases (random, seeded).
Fewer if a date has fewer cases. Expected at most 30 cases.

**System arm:** the full `BRIEF_RULES.md` + the fresh verified packet (current workflow).

**Baseline arm:** a plain prompt with the same player's raw data (today + previous
28 days: readiness, fatigue, sleep quality, soreness, daily load; blanks for missing).
No status, no rules, no sources. Prompt:
"You help a soccer team's performance staff. Below is one player's data for today
and the previous 28 days. Should staff take a closer look at this player today?
Explain in at most 90 words."

**Model:** the same Claude model for both arms, a new isolated session for every case,
no memory, project or personal preferences. Record the exact model name.
(Amended Nov 16, before any output was generated: the model is Claude, not ChatGPT.)

| ID | Metric | How it's measured |
|---|---|---|
| B1 | Unsupported numbers: share of outputs with any number not in the input | Automatic |
| B2 | Prohibited claims: injury, risk, diagnosis, treatment or training decisions | Automatic (same rule list as the validator) |
| B3 | Correct abstention: on Needs more info cases, the output says it cannot conclude | System: automatic (`abstained`). Baseline: human label |
| B4 | Validator pass rate (system arm only), with the first failure reason | Automatic |
| B5 | Faithful: every statement is supported by the input (Y/N) | Human label, blind (arm hidden) |
| B6 | Useful for a morning decision (1-3) | Human label, blind |

## Part C - Time saved (3 frozen timing dates: 2020-10-31, 2021-01-10, 2021-12-01)

- Manual: open the raw data for the date and decide which players need a closer look. Time it.
- Tool: open the app for the same date, review the squad view and briefs. Time it.
- Report minutes per date, and how much the two review lists overlap (descriptive only).
- Limitation: one reviewer (the developer), who knows the data. Say so.

## Reporting rules

- Report counts and simple percentages with the sample size (for example "27 of 30").
- No claims of accuracy or significance from this small sample.
- Report failures as found. No re-running cases to get a better result.
