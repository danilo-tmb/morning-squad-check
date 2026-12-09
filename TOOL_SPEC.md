# Squad Morning Check Tool Specifications

## Update 1 triage and display contract

`triage.py` exposes exactly three statuses, with this precedence:
1. **Look closer**: at least one adequately supported adverse wellness rule triggers.
2. **Needs more info**: no supported trigger, but a required measurement, baseline,
   load history, or participation context is inadequate.
3. **Routine**: no additional review trigger was identified by Morning Squad Check
   from the available data. This is not a health, safety, or injury-risk assessment.

Wellness comparisons retain the tools' minimum 10 observations in the previous
28 days. Lower readiness (1–10), fatigue/freshness (1–5; lower means more tired),
and sleep quality (1–5) trigger at or below −1.5 standard deviations. This is a
transparent prototype threshold, not a clinical cutoff. Scale ranges come from
the local SoccerMon PDF (`s41597-024-03386-x.pdf`), Table 1; directions come from
the questionnaire anchors in Figure 2. Soreness is 1–5, but its anchors are not
established there; it remains descriptive. No directional load rule is defined.

Adequacy is checked per interpretation. Missing wellness does not suppress a
separately supported finding, nor does load history below 14 active days. Load
history inadequacy, missing current load, and seven preceding days of recorded
zero load produce explicit context warnings. A supported wellness finding still
takes precedence over these warnings. A changed value against a zero-SD baseline
cannot support a z-score and requires more information; an unchanged constant
value produces no trigger.

The score ranks supported adverse wellness deviations only. `squad_triage`
prioritizes at most five Look closer cases using `flagged`; additional cases keep
their Look closer status. The dashboard reports overflow and clarification counts,
and wellness charts break lines and areas across missing observations.

## Manual AI explanation workflow

`ai_briefs.build_packet` constructs fresh, current-format structured inputs using
the deterministic triage and approved `search_sources` results. It never reads
historical saved packets as model inputs. Routine packets have no retrieved sources
and never need an AI brief. The three primary/backup authoring cases and the Routine
contrast have refreshed packets; other old snapshots are not active inputs.

Follow `BRIEF_RULES.md`: paste those instructions and the fresh packet into ChatGPT,
save only the returned six-field JSON in `briefs_raw/` using the packet filename,
then run `python generate_briefs.py ingest`. There is no API, model client, key,
runtime generation, or automatic repair. Preparation supports an explicit case:
`python generate_briefs.py prepare --date YYYY-MM-DD --player PLAYER --overwrite`.

The response contract is `status`, `brief`, `evidence_used`, `source_ids`,
`abstained`, and `abstention_reason`. The hard limit is 90 words. Needs more info
requires explicit abstention and a verbatim inadequate-data condition. Look closer
requires its supported trigger evidence and no overall abstention. IDs must belong
to the packet, citations must match approved retrieved sources, numbers must occur
in the evidence used (or cited snippet/prototype threshold), and prohibited claims
are rejected. Status changes, malformed/schema-incomplete JSON, and stale packets
are rejected. Validation is a conservative syntactic gate, not semantic proof of
every free-text paraphrase; check wording against the packet before the demo.

Only validated outputs are saved in `briefs/`, with a packet fingerprint. Streamlit
revalidates them against fresh results and source content before displaying a
plain-text AI-generated brief, explicit abstention when appropriate, and separately
identified external citations. Missing briefs receive a simple availability message;
failed grounding checks withhold the explanation. No AI output is shown for Routine.

The active curated library contains S2 (the local SoccerMon paper), with publication,
DOI, local-page/table/figure locators, approved summary and limitations. S1 is excluded
by retrieval and validation. S2 supplies questionnaire/data context, not a validated
clinical threshold or injury/causal claim. Broader sports-science claims require
separately verified sources and are omitted until supported.

### squad_snapshot
* **Tool name**: `squad_snapshot`
* **Input**: A single calendar date (e.g., `'2020-05-19'`).
* **Output**: A pandas DataFrame containing exactly 27 rows (one per squad athlete) and columns for readiness, soreness, fatigue, sleep, daily_load, and acwr.
* **Purpose**: Gives coaching and sports-medicine staff an immediate morning overview of how every player on the team is feeling and loading today.
* **Missing data**: Players who did not submit surveys or log sessions that morning remain in the table with `NaN` for their unrecorded metrics, ensuring no athlete is dropped.

---

### load_reliability
* **Tool name**: `load_reliability`
* **Input**: An athlete identifier and a calendar date, with an optional minimum active-day threshold (default 14).
* **Output**: A dictionary reporting the athlete's ID, date, count of training days with load greater than zero in the prior 28 days (`nonzero_days`), window length (`window_days` = 28), reliability flag (`reliable`), and the count of zero-load training days in the last 7 days (`zero_load_days_last_7`).
* **Purpose**: Prevents misleading injury-risk spikes by verifying that an athlete has accumulated enough consistent training sessions over the past month to make workload ratios trustworthy, while highlighting sudden recent inactivity.
* **Missing data**: Unrecorded days and rest days (zero load) in the 28-day window do not count toward the active-day total; in the 7-day window, blank days are excluded and not counted as zero load.

---

### baseline_compare
* **Tool name**: `baseline_compare`
* **Input**: An athlete identifier and a calendar date.
* **Output**: A dictionary mapping each metric (readiness, soreness, fatigue, sleep, daily_load) to a dictionary containing `status` (`"ok"`, `"insufficient data"`, or `"missing"`), `value`, `average`, `diff`, `std` (the player's own standard deviation over the 28-day window), and `n_days`, with numbers set to `None` when status is not `"ok"`.
* **Purpose**: Shows whether an athlete's physical state today deviates significantly from their personal normal baseline over the past month.
* **Missing data**: Blanks in the prior 28 days are excluded from the baseline average and standard deviation; the metric returns status `"insufficient data"` with numbers as `None` if fewer than 10 history days exist, and returns status `"missing"` with numbers as `None` if today's measurement was not logged.

---

### trend_7d
* **Tool name**: `trend_7d`
* **Input**: An athlete identifier and a calendar date.
* **Output**: A dictionary containing 7-day chronological sequences (oldest to newest, ending on the specified date) for readiness, soreness, fatigue, sleep, daily load, and ACWR.
* **Purpose**: Visualizes an athlete's short-term trajectory over the past week to catch sudden workload spikes or declining wellness trends before an injury occurs.
* **Missing data**: Any day in the 7-day window without recorded data preserves its calendar position and is represented as `None`.

---

### search_sources
* **Tool name**: `search_sources`
* **Input**: A query string (`query`) and an optional integer (`k`, default 3) indicating the maximum number of results to return.
* **Output**: A list of up to `k` dictionaries, each containing `"id"` (source identifier), `"citation"` (bibliographic citation), and `"summary"` (evidence summary). Returns an empty list `[]` if no entries match.
* **Purpose**: Enables retrieval of verified sports science literature and clinical consensus guidelines from `sources/library.json` using keyword matching over citations and summaries, grounding athlete risk briefs in verified external evidence without hallucinating citations.
* **Missing data**: If the query is empty, whitespace-only, or contains no matching keywords, or if `sources/library.json` is missing or empty, an empty list `[]` is returned.
