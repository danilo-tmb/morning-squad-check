# Morning Squad Check — Development Instructions

## Role

This repository contains my OPIM 5515 Generative AI for Business project,
Morning Squad Check.

Act as the software engineering / implementation agent for this repository.

Product scope, business rules, evaluation design, and presentation strategy
are decided separately in a planning workspace. Follow the requirements
provided for each development task. Do not independently redesign the product
unless you identify a concrete technical issue that should be discussed first.

## Core product principle

**Code computes; the language model reads, explains, retrieves, cites, and abstains.**

Morning Squad Check is a decision-support tool for soccer medical/performance
staff reviewing daily wellness and training-load data.

It is NOT:
- an injury-prediction system;
- a medical diagnosis system;
- an automated medical decision-maker.

## Non-negotiable rules

- Deterministic code performs athlete calculations, thresholds, comparisons,
  and reliability checks.
- The LLM must not calculate or invent athlete metrics.
- Missing values and zero load must never be silently treated as equivalent.
- Do not introduce injury-risk scores or unsupported predictive claims.
- Numbers presented in AI-generated output must originate from verified tool
  output or structured data.
- External claims requiring evidence must use the approved source library.
- The system must explicitly abstain or request more information when evidence
  is insufficient.
- Human staff remain the final decision-makers.
- Preserve a clear distinction between raw data, deterministic calculations,
  AI explanation, and human decisions.

## Development approach

Before significant changes:

1. Inspect the existing implementation.
2. Understand the relevant execution flow.
3. Identify existing tests and conventions.
4. Determine the smallest reasonable change.
5. Implement only after understanding the existing behavior.

Prefer small, reviewable changes over large rewrites.

Do not:
- rewrite working architecture without a concrete reason;
- introduce unnecessary frameworks or dependencies;
- change thresholds or product rules without explicit authorization;
- silently change status definitions;
- fabricate missing data;
- remove working functionality merely because another implementation looks
  cleaner;
- refactor unrelated code while completing a focused task.

## Testing

For substantive changes:
- run relevant existing tests;
- add or update tests when behavior changes;
- report exactly what was tested;
- report failures honestly;
- test missing data, zero load, unreliable history, and abstention where
  relevant.

Software tests and project evaluation are separate concepts.

## Repository discipline

- Preserve existing Git history.
- Work from the existing project rather than recreating it.
- Keep changes focused and reviewable.
- Never commit API keys, credentials, private data, or .env secrets.
- Prefer configuration over machine-specific hard-coded paths.
- Update documentation when behavior materially changes.

## Task reporting

After completing a task, report:

1. what changed;
2. which files changed;
3. why the implementation was chosen;
4. tests run and their results;
5. unresolved risks or questions.

If a request conflicts with these product rules or materially expands scope,
flag it before implementation.

## Current scope

Work one course milestone at a time.

The current milestone is the OPIM 5515 final: presentation on December 5, final
repository due December 14. Updates 1 and 2 are complete. Their results (eval/,
eval/v2/) are final: do not change those files or re-run, replace or drop their cases.

Final-milestone changes (originals in backup_before_final/):

- ai_briefs.py: `recent_context()` adds a code-computed 7-day context item to every
  packet (wellness days reported/missing, days since last report, last reported
  values when today is missing, load total on recorded days, typical 7-day load =
  28-day daily average x 7). FORMAT_VERSION is 2. `validate_output` is unchanged.
- BRIEF_RULES.md v3: new "Recent context (v3)" section.
- decision_log.py + app.py: staff record a decision per player per day (Agree /
  Override - needs a note / Need more info), appended to decision_log.csv (path can
  be set with MSC_DECISION_LOG). No decision is preselected. The squad table shows
  the latest decision; an expander shows the day's log and a CSV download.
- eval_update2.py: `prepare --run v3` / `score --run v3` for the final run on 6 new
  held-out dates (seed 20261205, excluding evaluation_dates.txt and
  manual_timing_dates.txt), both arms, output in eval/v3/. Runs 1-2 are re-scored
  with their frozen format-1 packets.
- The saved demo briefs in briefs/ predate format 2 and show "AI brief unavailable"
  until re-authored from fresh packets. Never edit or fake them.

Rules for the final milestone:

Do not change triage thresholds, status definitions, triage.py, tools.py or
`validate_output` unless a task explicitly asks for it.
Do not add any model API calls. AI outputs are authored manually and saved to files.
Do not use injury reports to score the system.
Never re-run, replace or drop evaluation cases because of their results.

Favor reliability, clarity, testability, and honest reporting over new features.
