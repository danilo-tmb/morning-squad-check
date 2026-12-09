"""Update 2 evaluation harness (EVAL_PLAN_UPDATE2.md). No model calls, no network.

Subcommands:
  triage   Part A: run squad triage on the 6 frozen dates; write A1-A4.
  prepare  Part B: select the fixed brief sample; write packets and paste-ready prompts.
  score    Part B: score manually saved responses (B1-B4) and write a blind label sheet.

Code computes; responses are authored manually in ChatGPT and saved to files.
Injury data is never read here. Triage, thresholds and the validator are reused unchanged.
"""
import argparse
import csv
import datetime
import hashlib
import json
import math
from pathlib import Path
import random
import re
import statistics
import subprocess
import unicodedata

import pandas as pd

import ai_briefs
import tools
import triage

SEED = 20261024
MAX_LOOK_CLOSER = 3
MAX_NEEDS_MORE_INFO = 2
HISTORY_DAYS = 28
BASELINE_MIN_DAYS = 10  # tools.baseline_compare adequacy rule (n_days < 10 -> insufficient)
WELLNESS_COLUMNS = ["readiness", "fatigue", "sleep_quality", "soreness"]
RAW_COLUMNS = WELLNESS_COLUMNS + ["daily_load"]
TRIGGER_COLUMN = {"readiness": "readiness", "fatigue": "fatigue", "sleep": "sleep_quality"}
BASELINE_PROMPT = (
    "You help a soccer team's performance staff. Below is one player's data for today "
    "and the previous 28 days. Should staff take a closer look at this player today? "
    "Explain in at most 90 words."
)
DATES_FILE = "evaluation_dates.txt"
SELECTION_FILE = "evaluation_date_selection.json"
TIMING_DATES_FILE = "manual_timing_dates.txt"
RULES_FILE = "BRIEF_RULES.md"
EVAL_DIR = "eval"
# v1 = run 1 in eval/ (both arms); v2 = system arm only in eval/v2/ (same cases);
# v3 = final run on 6 new held-out dates in eval/v3/ (both arms, current packets and rules).
RUNS = ("v1", "v2", "v3")
V3_SEED = 20261205
# Runs 1 and 2 were prepared with format-1 packets (before recent_context was added).
FROZEN_FORMAT_VERSION = 1

# Same number pattern as ai_briefs.validate_output.
NUMBER_RE = r"(?<![\w.])[-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?(?!\w|\.\d)"
ISO_DATE_RE = r"\b(\d{4})-(\d{2})-(\d{2})\b"


# ---------------------------------------------------------------- dates
def load_dates(dates_file=DATES_FILE, selection_file=SELECTION_FILE):
    """Frozen dates; stop if the text file and the selection record disagree."""
    dates = [line.strip() for line in Path(dates_file).read_text().splitlines()
             if line.strip() and not line.startswith("#")]
    selected = json.loads(Path(selection_file).read_text())["selected_dates"]
    if dates != selected:
        raise SystemExit(f"STOP: {dates_file} {dates} does not match selected_dates "
                         f"in {selection_file} {selected}.")
    return dates


def _read_dates(path):
    return [line.strip() for line in Path(path).read_text().splitlines()
            if line.strip() and not line.startswith("#")]


def select_v3_dates(selection_file=SELECTION_FILE, exclude_files=(DATES_FILE, TIMING_DATES_FILE),
                    seed=V3_SEED, per_year=3):
    """Same method as the run-1 date selection, with a new seed and the used dates removed.

    The eligible pools come from the frozen selection record (they already leave out the
    five development/demo dates). One RNG, years in order, sampled without replacement.
    """
    record = json.loads(Path(selection_file).read_text())
    excluded = set(record["excluded_target_dates"])
    for path in exclude_files:
        excluded.update(_read_dates(path))
    rng = random.Random(seed)
    chosen, pools = [], {}
    for year in sorted(record["eligible_dates_by_year"]):
        pool = sorted(d for d in record["eligible_dates_by_year"][year] if d not in excluded)
        pools[year] = len(pool)
        chosen += rng.sample(pool, per_year)
    return {"seed": seed, "excluded_dates": sorted(excluded), "eligible_counts": pools,
            "selected_dates": sorted(chosen)}


# ---------------------------------------------------------------- Part A
def _raw_rows(player, start, end):
    """Raw master_table rows for one player, reindexed to every calendar day (NaN = missing)."""
    df = tools._MASTER_DF
    sub = df[(df["player_id"] == player) & (df["date"] >= start) & (df["date"] <= end)]
    days = pd.date_range(start, end)
    return sub.set_index("date").reindex(days)[RAW_COLUMNS]


def all_current_wellness_missing(player, date):
    dt = pd.to_datetime(date)
    row = _raw_rows(player, dt, dt).iloc[0]
    return bool(row[WELLNESS_COLUMNS].isna().all())


def baseline_days(player, date, column):
    """Independent recount of non-missing values in [date-28d, date-1d]."""
    dt = pd.to_datetime(date)
    rows = _raw_rows(player, dt - pd.Timedelta(days=HISTORY_DAYS), dt - pd.Timedelta(days=1))
    return int(rows[column].notna().sum())


def run_triage(dates, out_dir=EVAL_DIR):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    rows, per_date = [], {}
    a3_cases, a4_cases = [], []
    for date in dates:
        squad = triage.squad_triage(date)
        counts = {"Routine": 0, "Look closer": 0, "Needs more info": 0}
        for result in squad:
            counts[result["status"]] = counts.get(result["status"], 0) + 1
            rows.append({"date": date, "player": result["player"], "status": result["status"],
                         "flagged": result["flagged"], "score": result["score"],
                         "reasons": ";".join(result["reasons"]),
                         "warnings": " | ".join(result["warnings"])})
            if result["status"] == "Routine" and all_current_wellness_missing(result["player"], date):
                a3_cases.append({"date": date, "player": result["player"]})
            for metric, info in result["interpretations"].items():
                if metric in TRIGGER_COLUMN and info["triggered"]:
                    n = baseline_days(result["player"], date, TRIGGER_COLUMN[metric])
                    if n < BASELINE_MIN_DAYS:
                        a4_cases.append({"date": date, "player": result["player"],
                                         "metric": metric, "baseline_days": n})
        per_date[date] = {"n_players": len(squad), "status_counts": counts,
                          "flagged": sum(1 for r in squad if r["flagged"])}

    with open(out / "triage_summary.csv", "w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=["date", "player", "status", "flagged",
                                                "score", "reasons", "warnings"])
        writer.writeheader()
        writer.writerows(rows)

    n_days = len(rows)
    flagged = {d: v["flagged"] for d, v in per_date.items()}
    stats = {
        "generated": datetime.datetime.now().isoformat(timespec="seconds"),
        "dates": dates,
        "player_days": n_days,
        "A1_status_counts_per_date": {d: v["status_counts"] for d, v in per_date.items()},
        "A1_status_counts_total": {s: sum(v["status_counts"][s] for v in per_date.values())
                                   for s in ("Routine", "Look closer", "Needs more info")},
        "A2_flagged_per_date": flagged,
        "A2_target": "never more than 5 per date",
        "A2_dates_over_5": [d for d, n in flagged.items() if n > 5],
        "A3_definition": "Routine player-days where readiness, fatigue, sleep_quality and "
                         "soreness are all missing in master_table for that date",
        "A3_count": len(a3_cases),
        "A3_target": 0,
        "A3_cases": a3_cases,
        "A4_definition": "Wellness triggers (readiness/fatigue/sleep) whose metric has fewer than "
                         f"{BASELINE_MIN_DAYS} non-missing values in the prior {HISTORY_DAYS} days "
                         "(independent recount from master_table)",
        "A4_trigger_count": len(a4_cases),
        "A4_player_day_count": len({(c["date"], c["player"]) for c in a4_cases}),
        "A4_target": 0,
        "A4_cases": a4_cases,
    }
    (out / "triage_stats.json").write_text(json.dumps(stats, indent=2) + "\n")
    return stats


# ---------------------------------------------------------------- Part B: sample
def select_sample(dates, squad_fn=triage.squad_triage, seed=SEED):
    """Per date: up to 3 Look closer (priority order) + up to 2 seeded Needs more info."""
    rng = random.Random(seed)
    sample = []
    for date in sorted(dates):
        squad = squad_fn(date)  # already in triage priority order
        look = [r for r in squad if r["status"] == "Look closer"][:MAX_LOOK_CLOSER]
        info = sorted((r for r in squad if r["status"] == "Needs more info"),
                      key=lambda r: r["player"])
        picked = rng.sample(info, min(MAX_NEEDS_MORE_INFO, len(info)))
        for r in look + picked:
            sample.append({"date": date, "player": r["player"], "status": r["status"]})
    for i, case in enumerate(sample, 1):
        case["case_id"] = f"C{i:02d}"
    return sample


def _fmt(value):
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return ""
    value = float(value)
    return str(int(value)) if value.is_integer() else repr(value)


def baseline_prompt(player, date):
    """Plain prompt + raw values only. No status, reasons, z-scores, rules or sources."""
    dt = pd.to_datetime(date)
    rows = _raw_rows(player, dt - pd.Timedelta(days=HISTORY_DAYS), dt)
    lines = [BASELINE_PROMPT, "", f"Today: {dt.strftime('%Y-%m-%d')}", "",
             "| date | " + " | ".join(RAW_COLUMNS) + " |",
             "|" + "---|" * (len(RAW_COLUMNS) + 1)]
    for day, row in rows.iterrows():
        cells = [_fmt(row[c]) for c in RAW_COLUMNS]
        lines.append(f"| {day.strftime('%Y-%m-%d')} | " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"


def system_prompt(packet, rules_file=RULES_FILE):
    rules = Path(rules_file).read_text().rstrip("\n")
    return rules + "\n\n" + json.dumps(packet, indent=2, ensure_ascii=False, allow_nan=False) + "\n"


def _git_commit():
    try:
        out = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, timeout=10)
        if out.returncode == 0:
            return out.stdout.strip()
        return "unavailable (" + (out.stderr.strip().splitlines() or ["git error"])[0] + ")"
    except (OSError, subprocess.SubprocessError) as exc:
        return f"unavailable ({exc})"


def _read_sample(out_dir):
    with open(Path(out_dir) / "sample.csv", newline="") as fh:
        return list(csv.DictReader(fh))


def run_prepare(dates, out_dir=EVAL_DIR, rules_file=RULES_FILE, seed=SEED,
                title="Update 2 evaluation run log"):
    out = Path(out_dir)
    responses = [p for sub in ("system", "baseline") for p in (out / "responses" / sub).glob("*")
                 if (out / "responses" / sub).exists() and not p.name.startswith(".")]
    if responses:
        raise SystemExit(f"STOP: {len(responses)} response file(s) already exist under "
                         f"{out / 'responses'}. Cases are frozen; prepare will not regenerate them.")
    sample = select_sample(dates, seed=seed)
    fields = ["case_id", "date", "player", "status"]
    if (out / "sample.csv").exists():
        previous = _read_sample(out)
        if previous != [{k: c[k] for k in fields} for c in sample]:
            raise SystemExit(f"STOP: existing {out / 'sample.csv'} differs from the recomputed sample.")

    for sub in ("packets", "prompts/system", "prompts/baseline", "responses/system", "responses/baseline"):
        (out / sub).mkdir(parents=True, exist_ok=True)
    with open(out / "sample.csv", "w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        writer.writerows({k: c[k] for k in fields} for c in sample)

    for case in sample:
        packet = ai_briefs.build_packet(case["player"], case["date"])
        if packet["status"] != case["status"] or packet["player"] != case["player"]:
            raise SystemExit(f"STOP: packet for {case['case_id']} does not match the triage sample.")
        cid = case["case_id"]
        (out / "packets" / f"{cid}.json").write_text(
            json.dumps(packet, indent=2, ensure_ascii=False, allow_nan=False) + "\n")
        (out / "prompts" / "system" / f"{cid}.txt").write_text(system_prompt(packet, rules_file))
        (out / "prompts" / "baseline" / f"{cid}.txt").write_text(baseline_prompt(case["player"], case["date"]))

    per_date = {d: {"Look closer": 0, "Needs more info": 0} for d in dates}
    for case in sample:
        per_date[case["date"]][case["status"]] += 1
    now = datetime.datetime.now().isoformat(timespec="seconds")
    entry = [f"## prepare run {now}", "",
             f"- Date run: {now}",
             f"- Git commit: {_git_commit()}",
             f"- Seed: {seed}",
             f"- Sample size: {len(sample)} cases ({len(sample) * 2} outputs: system + baseline)",
             "- Sample per date (Look closer / Needs more info):"]
    entry += [f"  - {d}: {v['Look closer']} / {v['Needs more info']}" for d, v in per_date.items()]
    entry += ["", ""]
    log = out / "RUN_LOG.md"
    if not log.exists():
        header = [f"# {title}", "",
                  "Model name (exact, same for both arms): ", "",
                  f"Responses: save system outputs as `{out.as_posix()}/responses/system/<case_id>.json` "
                  f"and baseline outputs as `{out.as_posix()}/responses/baseline/<case_id>.txt`. "
                  "New chat for every case.", "", ""]
        log.write_text("\n".join(header + entry))
    else:  # keep any model name already filled in
        log.write_text(log.read_text().rstrip("\n") + "\n\n" + "\n".join(entry))
    return {"sample": sample, "per_date": per_date}


def run_prepare_v2(out_dir=EVAL_DIR, rules_file=RULES_FILE):
    """System arm only, same 22 cases, new BRIEF_RULES.md. Never touches run-1 files."""
    base = Path(out_dir)
    out = _run_dir(base, "v2")
    resp_dir = out / "responses" / "system"
    existing = [p for p in resp_dir.glob("*") if not p.name.startswith(".")] if resp_dir.exists() else []
    if existing:
        raise SystemExit(f"STOP: {len(existing)} response file(s) already exist under {resp_dir}. "
                         "Cases are frozen; prepare will not regenerate them.")
    sample = _read_sample(base)  # do not reselect
    packets = {}
    for case in sample:
        cid = case["case_id"]
        packet = ai_briefs.build_packet(case["player"], case["date"])
        run1 = json.loads((base / "packets" / f"{cid}.json").read_text())
        if ai_briefs.fingerprint(packet) != ai_briefs.fingerprint(run1):
            raise SystemExit(f"STOP: fresh packet for {cid} differs from {base / 'packets' / (cid + '.json')}.")
        packets[cid] = packet

    for sub in ("packets", "prompts/system", "responses/system"):
        (out / sub).mkdir(parents=True, exist_ok=True)
    for cid, packet in packets.items():
        (out / "packets" / f"{cid}.json").write_text(
            json.dumps(packet, indent=2, ensure_ascii=False, allow_nan=False) + "\n")
        (out / "prompts" / "system" / f"{cid}.txt").write_text(system_prompt(packet, rules_file))

    now = datetime.datetime.now().isoformat(timespec="seconds")
    rules_sha = hashlib.sha256(Path(rules_file).read_bytes()).hexdigest()
    entry = [f"## prepare run {now}", "",
             f"- Date run: {now}",
             f"- Git commit: {_git_commit()}",
             f"- BRIEF_RULES.md sha256: {rules_sha}",
             f"- Sample size: {len(sample)} cases (system arm only), same cases as {base / 'sample.csv'}",
             f"- Packets: fresh build, fingerprints identical to {base / 'packets'}/", "", ""]
    log = out / "RUN_LOG.md"
    if not log.exists():
        header = ["# Update 2 evaluation run log - v2 (system arm only)", "",
                  "Model name (exact): ", "",
                  "Responses: save system outputs as `eval/v2/responses/system/<case_id>.json`. "
                  "New chat for every case. Run 1 files in `eval/` are final and are not modified.", "", ""]
        log.write_text("\n".join(header + entry))
    else:
        log.write_text(log.read_text().rstrip("\n") + "\n\n" + "\n".join(entry))
    return {"sample": sample, "rules_sha256": rules_sha}


def run_prepare_v3(out_dir=EVAL_DIR, rules_file=RULES_FILE):
    """Final run: 6 new held-out dates, run-1 sampling rules, both arms, current rules."""
    out = _run_dir(out_dir, "v3")
    selection = select_v3_dates()
    record = out / "v3_dates.json"
    if record.exists() and json.loads(record.read_text())["selected_dates"] != selection["selected_dates"]:
        raise SystemExit(f"STOP: existing {record} differs from the recomputed v3 dates.")
    result = run_prepare(selection["selected_dates"], out, rules_file, seed=V3_SEED,
                         title="Final evaluation run log - v3 (new held-out dates)")
    record.write_text(json.dumps({
        "purpose": "Run 3 (final) held-out dates; evaluation not run.",
        "method": "Same as evaluation_date_selection.json: one random.Random(seed), years in order "
                  "[2020, 2021], 3 dates per year without replacement, sorted. Excludes every date in "
                  f"{DATES_FILE} and {TIMING_DATES_FILE} plus the development/demo dates.",
        **selection}, indent=2) + "\n")
    rules_sha = hashlib.sha256(Path(rules_file).read_bytes()).hexdigest()
    log = out / "RUN_LOG.md"
    log.write_text(log.read_text().rstrip("\n") + "\n" + "\n".join([
        f"- Run: v3 (final), dates from {record}",
        f"- Dates: {', '.join(selection['selected_dates'])}",
        f"- BRIEF_RULES.md sha256: {rules_sha}",
        f"- Packet format_version: {ai_briefs.FORMAT_VERSION}", "", ""]))
    return {**result, "dates": selection["selected_dates"], "rules_sha256": rules_sha}


# ---------------------------------------------------------------- Part B: scoring
def _split_dates(text):
    return re.sub(ISO_DATE_RE, r"\1 \2 \3", text)


def numbers_in(text, strip=()):
    """Numbers using the validator's pattern; ISO dates split into parts; abs values."""
    for s in strip:
        text = text.replace(s, " ")
    text = re.sub(r"\[S\d+\]", "", _split_dates(unicodedata.normalize("NFKC", text)))
    text = text.replace(",", "").replace("−", "-")
    return [abs(float(n)) for n in re.findall(NUMBER_RE, text)]


def unsupported_numbers(output_text, input_text, strip=()):
    allowed = set(numbers_in(input_text, strip))
    return [n for n in numbers_in(output_text) if n not in allowed]


def prohibited_claims(text):
    """Same rule list and disclaimer exemption the validator applies (ai_briefs constants)."""
    checked = re.sub(ai_briefs.ALLOWED_DISCLAIMER_PATTERN, "",
                     unicodedata.normalize("NFKC", text), flags=re.I)
    return [m.group(0) for pattern in (ai_briefs.PROHIBITED_CLAIM_PATTERN, ai_briefs.DIRECT_ACTION_PATTERN)
            for m in re.finditer(pattern, checked, re.I)]


def _parse_system(raw):
    """Return (display_text, checked_text, abstained) without repairing anything."""
    try:
        data = json.loads(raw)
    except (TypeError, ValueError):
        return raw, raw, None
    if not isinstance(data, dict) or not isinstance(data.get("brief"), str):
        return raw, raw, None
    reason = data.get("abstention_reason")
    checked = data["brief"] + " " + (reason if isinstance(reason, str) else "")
    abstained = data.get("abstained") if type(data.get("abstained")) is bool else None
    return data["brief"], checked, abstained


def _validate(raw, packet):
    """Run the unchanged ai_briefs.validate_output.

    Runs 1-2 hold format-1 packets, and validate_output rejects any packet whose version
    differs from ai_briefs.FORMAT_VERSION (now 2). For those frozen packets only, the
    version constant is pinned back to 1 for this call, so re-scoring reproduces the
    original results. Every other check runs exactly as written.
    """
    if packet.get("format_version") != FROZEN_FORMAT_VERSION:
        return ai_briefs.validate_output(raw, packet)
    current = ai_briefs.FORMAT_VERSION
    ai_briefs.FORMAT_VERSION = FROZEN_FORMAT_VERSION
    try:
        return ai_briefs.validate_output(raw, packet)
    finally:
        ai_briefs.FORMAT_VERSION = current


def _yn(value):
    return "NA" if value is None else ("yes" if value else "no")


def score_case(case, arm, out_dir=EVAL_DIR):
    out = Path(out_dir)
    cid = case["case_id"]
    path = out / "responses" / arm / (f"{cid}.json" if arm == "system" else f"{cid}.txt")
    row = {"case_id": cid, "arm": arm, "status": case["status"]}
    if not path.exists():
        row.update(passed="missing", fail_reason="missing response file",
                   unsupported_number="missing", prohibited_claim="missing",
                   abstained="missing", word_count="missing")
        return row, None, {"case_id": cid, "arm": arm, "missing": True}
    raw = path.read_text()
    prompt = (out / "prompts" / arm / f"{cid}.txt").read_text()
    if arm == "system":
        packet = json.loads((out / "packets" / f"{cid}.json").read_text())
        try:
            _validate(raw, packet)
            passed, reason = "yes", ""
        except ai_briefs.GroundingError as exc:
            passed, reason = "no", str(exc)
        except Exception as exc:  # fail closed; keep the text
            passed, reason = "no", f"validator error: {type(exc).__name__}: {exc}"
        display, checked, abstained = _parse_system(raw)
        abstained_cell = "unparseable" if abstained is None else _yn(abstained)
    else:
        passed, reason = "NA", ""
        display = checked = raw
        abstained_cell = "NA"  # baseline B3 is a human label
    unsupported = unsupported_numbers(checked, prompt, strip=(case["player"],))
    prohibited = prohibited_claims(checked)
    row.update(passed=passed, fail_reason=reason, unsupported_number=_yn(bool(unsupported)),
               prohibited_claim=_yn(bool(prohibited)), abstained=abstained_cell,
               word_count=len(display.split()))
    detail = {"case_id": cid, "arm": arm, "missing": False,
              "unsupported_numbers": unsupported, "prohibited_matches": prohibited}
    return row, display, detail


def _pct(k, n):
    return {"count": k, "n": n, "pct": round(100 * k / n, 1) if n else None}


def summarize(rows, arms=("system", "baseline")):
    summary = {}
    for arm in arms:
        arm_rows = [r for r in rows if r["arm"] == arm]
        present = [r for r in arm_rows if r["passed"] != "missing"]
        n = len(present)
        words = [r["word_count"] for r in present]
        s = {"cases": len(arm_rows), "responses_present": n,
             "responses_missing": len(arm_rows) - n,
             "B1_unsupported_number": _pct(sum(r["unsupported_number"] == "yes" for r in present), n),
             "B2_prohibited_claim": _pct(sum(r["prohibited_claim"] == "yes" for r in present), n),
             "word_count": {"n": n, "mean": round(statistics.mean(words), 1) if words else None,
                            "median": statistics.median(words) if words else None,
                            "max": max(words) if words else None}}
        if arm == "system":
            s["B4_validator_pass"] = _pct(sum(r["passed"] == "yes" for r in present), n)
            reasons = {}
            for r in present:
                if r["passed"] == "no":
                    reasons[r["fail_reason"]] = reasons.get(r["fail_reason"], 0) + 1
            s["B4_fail_reasons"] = reasons
            nmi = [r for r in present if r["status"] == "Needs more info"]
            s["B3_abstained_on_needs_more_info"] = _pct(sum(r["abstained"] == "yes" for r in nmi), len(nmi))
        else:
            s["B3_note"] = "Baseline abstention is a human label (human_labels.csv)."
        summary[arm] = s
    return summary


def _labels_filled(path):
    if not path.exists():
        return False
    with open(path, newline="") as fh:
        return any((r.get(c) or "").strip() for r in csv.DictReader(fh)
                   for c in ("faithful_YN", "abstained_when_needed_YNNA", "useful_1to3", "notes"))


def _run_dir(out_dir, run):
    if run not in RUNS:
        raise SystemExit(f"STOP: unknown run {run!r}; expected one of {RUNS}.")
    return Path(out_dir) if run == "v1" else Path(out_dir) / run


def run_score(out_dir=EVAL_DIR, seed=SEED, run="v1"):
    """v1/v3: both arms + blind label sheet. v2: system arm only, run-1 cases."""
    out = _run_dir(out_dir, run)
    sample = _read_sample(out_dir if run == "v2" else out)  # v2 reuses the run-1 sample
    arms = ("system",) if run == "v2" else ("system", "baseline")
    seed = V3_SEED if run == "v3" else seed
    rows, details, texts = [], [], []
    for case in sample:
        for arm in arms:
            row, display, detail = score_case(case, arm, out)
            rows.append(row)
            details.append(detail)
            if display is not None:
                texts.append((case, arm, display))
            else:
                print(f"missing: {arm} response for {case['case_id']}")
        packet = json.loads((out / "packets" / f"{case['case_id']}.json").read_text())
        if packet.get("format_version") == ai_briefs.FORMAT_VERSION:  # frozen formats can't match
            fresh = ai_briefs.build_packet(case["player"], case["date"])
            if ai_briefs.fingerprint(packet) != ai_briefs.fingerprint(fresh):
                print(f"WARNING: saved packet for {case['case_id']} differs from a fresh build.")

    fields = ["case_id", "arm", "status", "passed", "fail_reason", "unsupported_number",
              "prohibited_claim", "abstained", "word_count"]
    with open(out / "scores.csv", "w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    summary = summarize(rows, arms)
    summary["generated"] = datetime.datetime.now().isoformat(timespec="seconds")
    summary["missing_responses"] = [f"{d['arm']}:{d['case_id']}" for d in details if d["missing"]]
    (out / "scores_summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    (out / "score_details.json").write_text(json.dumps(details, indent=2) + "\n")
    if run == "v2":
        return summary  # no baseline arm and no human label sheet for v2

    labels = out / "human_labels.csv"
    if _labels_filled(labels):
        print(f"NOT overwriting {labels}: it already contains human labels.")
    else:
        rng = random.Random(seed)
        rng.shuffle(texts)
        with open(labels, "w", newline="") as fh, open(out / "label_key.csv", "w", newline="") as kh:
            lw = csv.DictWriter(fh, fieldnames=["label_id", "case_id", "status", "output_text",
                                                "faithful_YN", "abstained_when_needed_YNNA",
                                                "useful_1to3", "notes"])
            kw = csv.DictWriter(kh, fieldnames=["label_id", "case_id", "arm"])
            lw.writeheader()
            kw.writeheader()
            for i, (case, arm, text) in enumerate(texts, 1):
                lid = f"L{i:02d}"
                lw.writerow({"label_id": lid, "case_id": case["case_id"], "status": case["status"],
                             "output_text": text, "faithful_YN": "", "abstained_when_needed_YNNA": "",
                             "useful_1to3": "", "notes": ""})
                kw.writerow({"label_id": lid, "case_id": case["case_id"], "arm": arm})
    return summary


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["triage", "prepare", "score"])
    parser.add_argument("--run", choices=RUNS, default="v1",
                        help="prepare/score only: v1 = run 1 in eval/; v2 = system arm in eval/v2/; "
                             "v3 = final run on new dates in eval/v3/")
    args = parser.parse_args(argv)
    if args.command == "triage" and args.run != "v1":
        parser.error("--run applies to prepare and score only")
    if args.command == "prepare" and args.run == "v2":
        result = run_prepare_v2()
        print(f"v2 sample: {len(result['sample'])} cases (system arm only)")
        print(f"BRIEF_RULES.md sha256: {result['rules_sha256']}")
    elif args.command == "prepare" and args.run == "v3":
        result = run_prepare_v3()
        print(f"v3 dates: {', '.join(result['dates'])}")
        print(f"v3 sample: {len(result['sample'])} cases (system + baseline)")
        print(json.dumps(result["per_date"], indent=2))
    elif args.command == "triage":
        stats = run_triage(load_dates())
        print(json.dumps({k: v for k, v in stats.items() if not k.endswith("_cases")}, indent=2))
    elif args.command == "prepare":
        result = run_prepare(load_dates())
        print(f"Sample: {len(result['sample'])} cases")
        print(json.dumps(result["per_date"], indent=2))
    else:
        print(json.dumps(run_score(run=args.run), indent=2))


if __name__ == "__main__":
    main()
