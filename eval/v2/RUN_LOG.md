# Update 2 evaluation run log - v2 (system arm only)

Model name (exact): Claude Opus 5.5 (claude-opus-5-5)

Responses: save system outputs as `eval/v2/responses/system/<case_id>.json`. New chat for every case. Run 1 files in `eval/` are final and are not modified.


## prepare run 2026-11-16T10:15:22

- Date run: 2026-11-16T10:15:22
- Git commit: unavailable (fatal: not a git repository (or any of the parent directories): .git)
- BRIEF_RULES.md sha256: 3eafe319bfce19de7ac1f492d421bab95945b62879fdb1aa976e13e679152c3d
- Sample size: 22 cases (system arm only), same cases as eval/sample.csv
- Packets: fresh build, fingerprints identical to eval/packets/


## authoring run 2026-11-16 (Claude)

- Same method as run 1: one fresh, isolated agent per output, neutral wrapper, first answer kept, no edits, no retries.
- Outputs: 22 system responses. Code fences removed: 0.
- Note: same 22 cases as run 1, so this checks the prompt fix; it is not an independent test.
