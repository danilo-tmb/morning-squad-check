# Reflection

[DRAFT - rewrite in your own words before submitting]

## What worked

- **Clear split of roles.** Code computes, the AI explains, staff decide. This made every number and every status testable, and the AI could not invent anything that reached the screen.
- **Comparing each player to her own baseline.** It found changes that a team-wide view hides.
- **Freezing the evaluation plan first.** I wrote the metrics, dates and baseline before running anything. Without that, I would have kept tuning the prompt until my own examples looked good.
- **Evaluation drove the changes.** Each change after Update 2 (prompt fix, recent-days summary, decision log) came from something the evaluation showed.
- **Holding back on missing data.** The system never treated an empty check-in as "fine", and it said so on every missing-data case.

## What didn't work

- **My first idea, injury prediction.** Early tests showed that simple load and wellness rules did worse than random at flagging players before an injury report, and that asking a language model to predict injuries was the wrong design. I changed the scope to triage and explanation.
- **The first safety check was too strict.** In round 1 it rejected 18 of 22 briefs, so staff would have seen "brief unavailable" most mornings. None of them were unsafe, they just used words like "may". Fixing the prompt solved it.
- **Missing data.** About two thirds of player-days could not be judged. That is a real result, but it limits how useful the tool is today.
- **Usefulness.** In my grading, the plain prompt was still rated a bit more useful, because it connects things (for example, more tired after a load increase). My system does not guess causes on purpose, so this is a real trade-off, not a bug.
- **Switching tools.** I moved from Antigravity to Codex to Claude Code during the semester. Each switch cost time to set up the rules again.

## What I would do differently

- **Talk to real staff earlier** and test with them, not only with myself as the reviewer.
- **Fix the data before the AI:** add a daily check-in reminder so fewer players end up as Needs more info.
- **Add more context computed by code:** which metrics did not change, very low values, and load changes next to wellness changes.
- **Use a second reviewer** for blind grading, and more test dates.
- **Pick one coding tool at the start** and keep the project rules (`AGENTS.md`) in the repo from day one.
