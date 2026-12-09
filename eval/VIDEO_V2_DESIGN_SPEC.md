# Morning Squad Check - Update 2 video: design spec (autonomous mode)

## Brief
- Purpose: OPIM 5515 Update 2 class video (graded), watched together in class, then 10-min Q&A.
- Audience: professor and classmates (business analytics, GenAI course). Projected screen.
- Must show (guidelines): evaluation results (metrics, test data, how well it works), agentic workflow
  (agent decisions, tools, data, human checkpoints), comparison with Update 1 and what changed because of evaluation.
- Length: <= 5:00, 1920x1080, 30 fps, English. Narration: AI voice (kokoro am_michael), script = VIDEO_SCRIPT.md (fact-checked vs RESULTS.md).
- Data: public SoccerMon data, anonymized IDs as in the app. No new numbers; every number from RESULTS.md.

## Requirement -> execution decisions
| Requirement | Decision |
|---|---|
| Real product, not a mock | Fresh capture of the real Streamlit app on held-out date 2020-10-31 (copy of repo, 2x). Capture copy only: default date/player set by env var; brief caption changed to "Authored with Claude Opus 5.5..." because the four briefs shown come from evaluation run 2 (Claude), not ChatGPT. Flag to user: update app caption in Codex. |
| Briefs shown must be validated | Only run-2 briefs that pass ai_briefs.validate_output were loaded (C08, C09, C10, C11). |
| Results must be honest | Same numbers and limits as v1 video; no accuracy claims. |
| Narration-led class video | Calm, professional motion; no beat-sync; BGM very low under voice; two versions (BGM / no BGM). |

## Visual direction (chosen): "Streamlit-native, editorial calm"
Grown from the app's own tokens (sampled from capture):
- Font: Source Sans (Streamlit's own, copied from the streamlit package); code/IDs: Source Code.
- bg #FFFFFF, panel #F8F8F7 (sidebar), ink #2F2D2B, muted #615F5D, faint #92918F, border #DCD8D4.
- Accents used as the app uses them: adverse/flag red #FE2C23; favorable green #16A34A; chart sky #38BDF8 / #E1F5FE; baseline amber #F59E0B.
- Owner color code in the workflow: code = ink, AI model = sky, check = amber, human = green.
- Motion personality (preset "professional trust" moved toward "calm education"): main moves 21-42f,
  entrances bezier(0,0,0.2,1), no overshoot on fades; landings that carry a physical metaphor keep the card's own overshoot
  (pill deal outBack, odometer half-step). Holds generous (narration-paced).
- Styleframe step skipped: strict product tokens exist (the app itself) and the v1 slides validated layout/copy.

## Feature -> shot mapping (one hero motion per shot, no repeats)
| # | Content | Card / style | Why |
|---|---|---|---|
| S1 | Title | blur-slide | default calm title reveal |
| S2 | Problem: 27 players, one row of many | crane-rise-reveal | start on one real flagged row, rise to the whole squad dashboard |
| S3 | 6-step agentic workflow | canvas-materialize-moves / diagram-cascade (adapted to a chain) | lines lead nodes = "each step feeds the next" |
| S4 | What staff see | PageCam tour (flat, 2x texture) | real player view -> baseline table -> checked AI brief |
| S5 | Evaluation design | doc-park-left-pill-deal | plan document stays as the source, findings dealt beside it |
| S6 | Triage result 40/10/112 | hatch-depth | placeholder bars become real counts |
| S7 | System vs plain prompt table | row-embed | each metric row embeds as it is spoken |
| S8 | What changed (prompt fix) | before-after-slider-scrub | same case, run-1 rejected vs run-2 passed brief |
| S9 | Human grade + timing | odometer-digit-roll | one hero metric (23 s) |
| S10 | Update 1 -> Update 2 -> Next | platform-hinge-rise | two pieces of evidence, then the conclusion |
| S11 | Limits + AI disclosure | marker-underline-title | quiet close on "honest" |
Transitions: 10f blur dissolve between scenes (shot-transitions, blur relay family).

## Timeline
Scene length = 0.4 s lead + narration + 0.7 s tail. Visual beats inside each scene are pinned to sentence start times
(src/vo.json, measured from per-sentence TTS). Total ~4:53.

## Recorded deviations from cards (with reasons)
- before-after-slider-scrub: bar rests at 0% (not 8%) and the slow scrub ends at 100% (not 40%): the two layers are
  text cards, and any partial split garbles words; the end state must show the passed run-2 brief in full.
- hatch-depth: one colour per status instead of one accent - status colours carry meaning in the app.
- diagram-cascade: chain instead of tree; node timing pinned to narration; details moved to one panel (Q11 >= 32px).
- doc-park-left-pill-deal: 5 pills instead of 3 (scene is 37 s, ~7 s per pill, so the one-sentence-per-pill rule holds).
- row-embed: rows are rendered HTML (results table), no page-crop texture; no empty-slot patch needed.
- odometer-digit-roll: 2 digits (23) + static "s".
- No beat-sync: narration-led class video; BGM bed at 0.07 under the voice.
- hatch-depth: morphs ~50f apart (not <=7f) because each bar morphs when its number is spoken; reads as three
  separate reveals, not one flicker.
- before-after: the fling/hold/scrub through partial splits (~2 s) is kept: it is the card's motion grammar; the end
  state shows the passed brief in full.
- S4: a 38px quote card of the real brief is added at the end so the brief text is readable (Q11).
