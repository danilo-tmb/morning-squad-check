"""Staff decision log: the human checkpoint, saved to a plain CSV file.

The system suggests a status; a staff member records what they decided.
Nothing here changes a status or a brief. Each save is a new row (append-only),
so later changes of mind are visible instead of overwriting history.
"""
import csv
import datetime
import os
from pathlib import Path

# Read at call time (not bound as a default argument) so tests and deployments
# can point the log elsewhere, e.g. MSC_DECISION_LOG=/path/to/log.csv.
LOG_FILE = os.environ.get("MSC_DECISION_LOG", "decision_log.csv")
DECISIONS = (
    "Agree with system status",
    "Override - staff disagree",
    "Need more info - ask player/staff",
)
FIELDS = ["saved_at", "check_date", "player", "system_status", "flagged",
          "brief_shown", "decision", "note"]


def save_decision(check_date, player, system_status, flagged, brief_shown,
                  decision, note="", path=None, now=None):
    if decision not in DECISIONS:
        raise ValueError("Choose a decision." if decision is None else f"Unknown decision: {decision}")
    note = " ".join((note or "").split())  # one line, no stray whitespace
    if decision.startswith("Override") and not note:
        raise ValueError("An override needs a short reason in the note.")
    row = {
        "saved_at": (now or datetime.datetime.now()).strftime("%Y-%m-%d %H:%M:%S"),
        "check_date": check_date, "player": player, "system_status": system_status,
        "flagged": bool(flagged), "brief_shown": brief_shown,
        "decision": decision, "note": note,
    }
    path = Path(path or LOG_FILE)
    new_file = not path.exists() or path.stat().st_size == 0
    with path.open("a", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        if new_file:
            writer.writeheader()
        writer.writerow(row)
    return row


def load_decisions(check_date=None, path=None):
    path = Path(path or LOG_FILE)
    if not path.exists():
        return []
    with path.open(newline="") as f:
        rows = list(csv.DictReader(f))
    return [r for r in rows if check_date is None or r["check_date"] == check_date]


def latest_by_player(check_date, path=None):
    """Most recent decision per player for one check date (rows are append-only, so file order is time order)."""
    latest = {}
    for row in load_decisions(check_date, path):
        latest[row["player"]] = row
    return latest
