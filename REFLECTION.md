# Reflection

## What worked

- **Code computes, the AI explains.** Keeping every number and every status in code meant the AI could not invent a value or change a decision. It also made the system easy to test: 85 tests check the rules, and a validator checks every AI brief before it is shown.
- **Comparing each player to her own baseline.** Looking at each player against her own last 28 days found changes that a team-wide view hides. A readiness of 5 can be normal for one player and a big drop for another.
- **Freezing the evaluation plan first.** I fixed the metrics, the test dates and the baseline before running anything. This kept me honest: I could not tune the prompt until my own examples looked good.
- **AI coding tools were fast.** With AI coding tools I went from an idea to a working app with tests much faster than I could have on my own. The key was giving them clear rules (`AGENTS.md`) and checking every change with tests.

## What didn't work

- **My first idea, injury prediction.** At the start I wanted to flag players before an injury. My early tests showed that simple load and wellness rules did worse than random, and a language model should not be the one predicting injuries anyway. In October I changed the scope to triage and explanation. It cost time, but it made the project much better.
- **Too much missing data.** About two thirds of player-days could not be judged because check-ins or load were missing. Saying "needs more info" clearly is better than guessing, but it limits how useful the tool is today.

## What I would do differently

- **Test with real staff earlier.** All the grading and timing was done by me, and I built the system. Feedback from real athletic trainers or performance coaches would tell me much more about what is useful.
- **Pick one coding tool from day 1.** I moved from Antigravity to Codex to Claude Code during the semester. Each switch cost time to set up again. I would choose one tool at the start and keep the project rules in the repo from the beginning.
