"""Prepare verified packets and ingest manually authored ChatGPT JSON."""
import argparse
import json
from pathlib import Path
import random

import ai_briefs
import triage


def load_dates(dates_file="dates.txt"):
    return [line.strip() for line in Path(dates_file).read_text().splitlines()
            if line.strip() and not line.startswith("#")]


def get_selected_players(date_str, seed=42):
    squad = triage.squad_triage(date_str)
    flagged = [player for player in squad if player["flagged"]]
    remaining = sorted([player for player in squad if not player["flagged"]], key=lambda p: p["player"])
    rng = random.Random(seed + int(date_str.replace("-", "")))
    return flagged, rng.sample(remaining, min(2, len(remaining)))


def prepare(dates_file="dates.txt", packets_dir="packets", seed=42,
            date=None, player=None, overwrite=False):
    """Default sample preparation skips existing files; explicit refresh is opt-in."""
    if bool(date) != bool(player):
        raise ValueError("Specify both date and player, or neither.")
    targets = [(date, player)] if date else [
        (dt, entry["player"]) for dt in load_dates(dates_file)
        for entry in sum(get_selected_players(dt, seed), [])
    ]
    destination = Path(packets_dir)
    destination.mkdir(parents=True, exist_ok=True)
    saved = skipped = 0
    for dt, identifier in targets:
        packet = ai_briefs.build_packet(identifier, dt)
        path = destination / f"{packet['date']}_{packet['player']}.json"
        if path.exists() and not overwrite:
            skipped += 1
            continue
        path.write_text(json.dumps(packet, indent=2, ensure_ascii=False, allow_nan=False) + "\n")
        saved += 1
        print(f"Packet saved: {path} ({packet['status']})")
    return {"saved": saved, "skipped": skipped}


def ingest(briefs_raw_dir="briefs_raw", briefs_dir="briefs", packets_dir="packets"):
    """No model call. Reject invalid/stale responses; save only validated outputs."""
    raw_dir = Path(briefs_raw_dir)
    saved = invalid = skipped = 0
    if not raw_dir.exists():
        print("No raw responses found. Save ChatGPT's JSON in briefs_raw/ first.")
        return {"saved": 0, "invalid": 0, "skipped": 0}
    for path in sorted(raw_dir.glob("*.json")):
        try:
            packet_path = Path(packets_dir) / path.name
            packet = json.loads(packet_path.read_text())
            current = ai_briefs.build_packet(packet["player"], packet["date"])
            if ai_briefs.fingerprint(packet) != ai_briefs.fingerprint(current):
                raise ai_briefs.GroundingError("Stale packet: prepare a fresh packet before authoring")
            expected_name = f"{packet['date']}_{packet['player']}.json"
            if path.name != expected_name:
                raise ai_briefs.GroundingError("Packet filename mismatch")
            if packet["status"] == "Routine":
                skipped += 1
                print(f"Skipped Routine response: {path.name}; no AI brief is needed.")
                continue
            output = ai_briefs.validate_output(path.read_text(), current)
            destination = Path(briefs_dir)
            destination.mkdir(parents=True, exist_ok=True)
            envelope = {"format_version": ai_briefs.FORMAT_VERSION,
                        "authoring_method": "manual ChatGPT authoring",
                        "packet_fingerprint": ai_briefs.fingerprint(current), "output": output}
            (destination / path.name).write_text(json.dumps(envelope, indent=2, ensure_ascii=False) + "\n")
            saved += 1
            print(f"Validated brief saved: {destination / path.name}")
        except (ValueError, TypeError, KeyError, OSError):
            invalid += 1
            print(f"{path.name}: {ai_briefs.FAILED_GROUNDING}")
    return {"saved": saved, "invalid": invalid, "skipped": skipped}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    prep = sub.add_parser("prepare", help="Write verified packets without calling a model")
    prep.add_argument("--date")
    prep.add_argument("--player")
    prep.add_argument("--overwrite", action="store_true", help="Refresh only explicitly requested artifacts")
    prep.add_argument("--dates-file", default="dates.txt")
    prep.add_argument("--packets-dir", default="packets")
    ins = sub.add_parser("ingest", help="Validate saved ChatGPT responses")
    ins.add_argument("--briefs-raw-dir", default="briefs_raw")
    ins.add_argument("--briefs-dir", default="briefs")
    ins.add_argument("--packets-dir", default="packets")
    args = vars(parser.parse_args())
    command = args.pop("command")
    try:
        result = prepare(**args) if command == "prepare" else ingest(**args)
        print(json.dumps(result))
        if result.get("invalid", 0):
            raise SystemExit(1)
    except ValueError as exc:
        parser.error(str(exc))
