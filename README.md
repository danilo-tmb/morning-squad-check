# Morning Squad Check

A decision-support tool for soccer performance staff. Every morning it sorts the squad into **Routine**, **Look closer** or **Needs more info**, and explains each flag in plain words.

**Code computes. The AI explains. Staff decide.**

Final project for OPIM 5515 Generative AI for Business, UConn, Fall 2026. Solo project by Danilo Tambone.

- **Demo (final presentation video):** https://youtu.be/iRDnK9r7jM0
- **Reflection:** [REFLECTION.md](REFLECTION.md)

> The tool does not predict injuries and does not give medical or training advice. All results below are descriptive.

---

## 1. The problem

Every morning, before training, the performance staff of a soccer team has to answer one question: which players need a closer look today?

With 27 players, that means reading readiness, sleep, fatigue, soreness and training load for every player, every day. It takes time, it depends on who is looking, and two things are easy to miss:

- **Personal changes.** A readiness of 5 is normal for one player and a big drop for another. A team-wide view hides this.
- **Missing data.** Players skip their check-ins. An empty row looks the same as a quiet one, so "no answer" can be read as "no problem".

The people who have this problem are athletic trainers and performance coaches. Their morning time is short, and a missed change, or a decision based on missing data, is the cost.

## 2. The solution

Morning Squad Check redesigns the morning review. Instead of a person scanning a big table, code does the checks and comparisons, and the AI only explains the result.

```mermaid
flowchart LR
    A[Daily wellness + load data] --> B[Code tools<br/>data quality, 28-day personal baseline, 7-day trend]
    B --> C{Code sets status}
    C -->|Routine| D[No AI brief]
    C -->|Look closer / Needs more info| E[Verified packet<br/>numbers + checks + approved source]
    E --> F[LLM writes short brief<br/>explain, cite, or hold back]
    F --> G{Automatic check<br/>numbers, wording, abstention}
    G -->|fail| H[Brief not shown]
    G -->|pass| I[Staff review]
    I --> J[Decision log<br/>agree / override + reason / need more info]
```

**How it works, step by step:**

1. **Code tools** read each player's data (`tools.py`):
   - `load_reliability` - are there at least 14 training days with load in the last 28 days?
   - `baseline_compare` - today vs the player's own last 28 days (needs at least 10 days of history).
   - `trend_7d` - the last 7 days, with gaps kept as gaps.
   - `search_sources` - retrieves context from an approved source library (`sources/library.json`).
2. **Code sets the status** (`triage.py`):
   - **Look closer** - readiness, fatigue/freshness or sleep quality is 1.5 standard deviations or more below the player's own average. 1.5 is a prototype threshold, not a clinical cutoff.
   - **Needs more info** - data is missing or too thin to judge (missing check-in, short history, missing load, 7 days of zero load).
   - **Routine** - no review trigger found in the available data.
   - At most **5 players** are marked as priority each day. Other Look closer players keep their status.
3. **Code builds a verified packet** for each flagged player: the comparisons, the data-quality checks, a summary of recent days, and one approved source (the SoccerMon paper).
4. **The LLM reads only the packet.** It decides what to explain, whether to cite the source, and when to hold back. It cannot change a status or add a number. Rules are in `BRIEF_RULES.md`.
5. **An automatic check** (`ai_briefs.validate_output`) rejects any brief with a number not in the packet, medical, injury or cause-and-effect wording, a missing abstention, or a wrong citation. A rejected brief is never shown.
6. **Staff decide.** In the app they record agree, override (with a reason) or need more info. Every decision is saved to a log.

**Why it is AI-native:** the AI is not a chatbot on top of a table. The workflow is rebuilt so that code owns every number and every status, the model owns the explanation, and a human owns the decision.

## 3. How to run it

Requirements: Python 3.10 or newer (built with 3.12).

```bash
git clone https://github.com/danilo-tmb/morning-squad-check.git
cd morning-squad-check
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

**Data.** The processed tables (`master_table.csv`, `injury_table.csv`) and the SoccerMon subjective files I used (`wellness/`, `training-load/`, `injury/`) are already in the repo. To rebuild the tables from the raw files:

```bash
python process_data.py
```

**Start the app:**

```bash
streamlit run app.py
```

Pick a date in the sidebar (the data covers 2020-2021), then click a player in the squad table. Demo dates with saved AI briefs: 2020-06-22 and 2020-10-16. Staff decisions are saved to `decision_log.csv`.

**Run the tests (85 tests):**

```bash
python -m unittest discover -p "test_*.py"
```

**No API key is needed.** The app makes no model calls. AI briefs are written in a chat window from the verified packet, saved as JSON, and checked by code before the app shows them. To write a new brief:

```bash
python generate_briefs.py prepare --date YYYY-MM-DD --player PLAYER_ID --overwrite
# paste BRIEF_RULES.md + the printed packet into the chat, save the JSON reply in briefs_raw/
python generate_briefs.py ingest
```

**Re-run the evaluation scoring:** see `eval_update2.py` (commands `triage`, `prepare`, `score`) and the run logs in `eval/`.

## 4. Data

- **Source:** SoccerMon, a public dataset of an elite Norwegian women's soccer team (Midoglu et al., 2024). Licence: CC BY 4.0.
  - Paper: https://doi.org/10.1038/s41597-024-03386-x
  - Data: https://doi.org/10.5281/zenodo.10033832 (also on OSF: https://osf.io/uryz9/)
- **What I used:** the subjective part only, Team A (27 players), 2020-2021:
  - wellness: readiness (1-10), fatigue/freshness (1-5, lower = more tired), sleep quality (1-5), soreness (1-5, shown but not used for flags)
  - training load: daily session load (duration x perceived effort)
- **Real data, not synthetic.** The data is public, so no synthetic sample is needed. I kept the gaps on purpose: real self-reported check-ins are often missing, and the tool has to handle that.
- **Injury reports** were used only in early analysis. They are self-reported pain notes, not confirmed injuries, and the system is not scored against them.

## 5. Evaluation

The evaluation plan was written and frozen before any run (`EVAL_PLAN_UPDATE2.md`). All runs, prompts, answers and scores are in `eval/` (round 3 in `eval/v3/`, summary in `eval/v3/RESULTS_V3.md`).

**Test data:** held-out dates never used for development (27 players x 6 dates = 162 player-days per round). Final round dates: 2020-01-08, 2020-07-31, 2020-11-21, 2021-01-11, 2021-01-13, 2021-11-26 (picked at random with a fixed seed, excluding every earlier test or demo date).

**Baseline:** the same model (Claude Opus 5.5) given the raw data table and a plain question ("Should staff take a closer look at this player today?"), with no tools and no rules.

**Metrics:** numbers not in the input, banned medical/injury/advice wording, holding back when data is missing, pass rate of the automatic check, blind human rating (faithful Y/N, useful 1-3), and time to a morning short list.

### Triage (final 6 held-out dates, 162 player-days)

| Status | Player-days |
|---|---|
| Look closer | 13 |
| Routine | 44 |
| Needs more info | 105 (about 2 of 3) |

The 5-per-day priority limit was never exceeded (re-checked Dec 9: max 5 on a day).

### AI briefs: three rounds

| Round | What changed | Passed the check |
|---|---|---|
| 1 (Update 2) | first version of the brief rules | 4 of 22 |
| 2 (same 22 cases) | prompt now lists the wording the check rejects | 20 of 22 |
| 3 (6 new dates) | code adds a summary of recent days | 22 of 22 |

In round 1, none of the rejected briefs were unsafe. They failed on wording like "staff may review" or "zero load". I fixed the prompt, not the check.

### System vs plain prompt (round 3, 22 cases)

Automatic checks, all 22 cases:

| | System | Plain prompt |
|---|---|---|
| Answers with a number not in the input | 0 of 22 | 4 of 22 |
| Answers with injury, medical or training-advice words | 0 of 22 | 13 of 22 |
| Held back on missing-data cases | 12 of 12 | (human label, see below) |
| Average length (words) | 55 | 89 |

Blind human grading (I graded 20 of the 44 answers: 10 per version):

| | System (n=10) | Plain prompt (n=10) |
|---|---|---|
| Faithful to the data | 10 of 10 | 10 of 10 |
| Held back when data was missing | 4 of 4 | 4 of 4 |
| Useful, Look closer cases (1-3, n=6) | 2.17 | 2.33 |
| Useful, Needs more info cases (1-3, n=4) | 1.5 | 2.0 |

### Time to a morning short list (3 dates, one reviewer)

| | By hand | With the app |
|---|---|---|
| Average time | 56 s | 23 s |

The app time includes reading the reason for each flag. By hand, I only picked players by eye.

### What this means

- The system was safer and easier to check: it never used a number that wasn't in its input, and it always held back when data was missing.
- The plain prompt was rated a bit more useful, because it adds context and connects things. My system does not guess causes on purpose. That trade-off is the main open design question.
- The biggest finding was missing data: about two thirds of player-days could not be judged.

**Limits:** one reviewer (me, the builder), partly blind grading, only 20 of 44 answers graded in round 3, 22 cases per round, one model, no real staff yet. No accuracy claims.

## 6. Repository structure

```
app.py                  Streamlit app (squad view, player view, AI brief, decision log)
tools.py                code tools (reliability, baseline, trend, source search)
triage.py               status rules and 5-player priority limit
ai_briefs.py            verified packets + automatic check for AI briefs
decision_log.py         staff decision log (append-only CSV)
generate_briefs.py      prepare packets / ingest written briefs
BRIEF_RULES.md          instructions given to the model (v3)
TOOL_SPEC.md            tool contracts
AGENTS.md               rules given to the AI coding tools
process_data.py         builds master_table.csv from the raw SoccerMon files
sources/                approved source library + SoccerMon paper (CC BY 4.0)
briefs/, packets/       demo packets and validated AI briefs
EVAL_PLAN_UPDATE2.md    frozen evaluation plan
eval_update2.py, eval/  evaluation code, prompts, answers, scores (v2, v3 = later rounds)
demo_assets/            app screenshots
test_*.py               software tests
backtest_baselines.py, run_*.py, generate_*.py, trend_analysis/, cleanup_*/
                        early analysis (September-October): why I dropped injury prediction
```

## 7. AI use

AI tools were used a lot in this project. Every AI output was checked with tests, the automatic validator, or by reading it against the data.


| Tool | Used for |
|---|---|
| ChatGPT | writing the 3 demo AI briefs for Update 1 (in `briefs/`) |
| Claude Opus 5.5 | writing the AI briefs and the plain-prompt answers in all evaluation rounds; project planning; drafting this README and the reflection |
| Google Antigravity | early prototype and data analysis (September-October) |
| Codex | coding in October-November (triage, validator, evaluation scripts) |
| Claude Code | coding from late November (decision log, recent-context summary, final fixes) |
| Claude | producing the presentation videos from my project files and results |

**How I checked AI outputs:**
- 85 software tests for missing data, zero load, short history, abstention and the decision log (`test_*.py`, all passing)
- the automatic validator on every AI brief
- an evaluation plan frozen before any results
- blind manual grading of the AI answers

## 8. Sources

- Midoglu, C., et al. (2024). A large-scale multivariate soccer athlete health, performance, and position monitoring dataset. *Scientific Data*, 11, 553. https://doi.org/10.1038/s41597-024-03386-x
- SoccerMon dataset (CC BY 4.0). Zenodo: https://doi.org/10.5281/zenodo.10033832. OSF: https://osf.io/uryz9/
- Course project guidelines: OPIM 5515, Prof. Wei Chen, UConn.
- Note: some early packets in `packets/` contain a placeholder source "S1". It was never a real source; the code excludes it and the validator rejects any brief that cites it.
