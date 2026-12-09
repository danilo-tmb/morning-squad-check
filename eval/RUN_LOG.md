# Update 2 evaluation run log

Model name (exact, same for both arms): Claude Opus 5.5 (claude-opus-5-5)

Responses: save system outputs as `eval/responses/system/<case_id>.json` and baseline outputs as `eval/responses/baseline/<case_id>.txt`. New chat for every case.


## prepare run 2026-11-16T09:54:19

- Date run: 2026-11-16T09:54:19
- Git commit: unavailable (fatal: not a git repository (or any of the parent directories): .git)
- Seed: 20261024
- Sample size: 22 cases (44 outputs: system + baseline)
- Sample per date (Look closer / Needs more info):
  - 2020-02-08: 0 / 2
  - 2020-03-31: 3 / 2
  - 2020-10-31: 2 / 2
  - 2021-01-10: 3 / 2
  - 2021-06-09: 2 / 2
  - 2021-12-01: 0 / 2


## authoring run 2026-11-16 (Claude)

- Model: Claude Opus 5.5, same for both arms. (Plan amended before any output: Claude, not ChatGPT.)
- Method: one fresh, isolated agent per output (44 agents). Each agent saw only its own
  prompt file, with a neutral wrapper: read the file, reply as in a normal chat, save the reply unchanged.
  No web search, no other files, no memory, no retries.
- Limitation: each agent runs with its own general setup instructions, so this is close to,
  but not identical to, a plain chat window.
- Outputs written: 22 system (eval/responses/system/*.json), 22 baseline (eval/responses/baseline/*.txt).
- First answer kept for every case. No edits. Code fences removed: 0.
- Authoring was done by Claude in the planning chat on the developer's request; the developer did not edit outputs.
