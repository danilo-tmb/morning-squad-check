"""
Data processing script:
1. Filters TeamA columns from ./wellness and ./training-load.
2. Melts wellness metrics (readiness, soreness, fatigue, sleep_quality) and pivots by (date, player_id).
3. Melts training load metrics (daily_load, acwr) and pivots by (date, player_id).
4. Joins into a master table keyed by (date, player_id).
5. Parses ./injury/injury.csv for TeamA players, extracting body_part and severity from JSON,
   and converting timestamp to ISO date format (YYYY-MM-DD).
6. Saves master_table.csv and injury_table.csv.
"""

import csv
import json
from datetime import datetime
from collections import defaultdict

def run_pipeline():
    wellness_files = {
        "readiness": "wellness/readiness.csv",
        "soreness": "wellness/soreness.csv",
        "fatigue": "wellness/fatigue.csv",
        "sleep_quality": "wellness/sleep_quality.csv"
    }

    tl_files = {
        "daily_load": "training-load/daily_load.csv",
        "acwr": "training-load/acwr.csv"
    }

    all_metrics = ["readiness", "soreness", "fatigue", "sleep_quality", "daily_load", "acwr"]

    # (date, player_id) -> dict of metric values
    master_dict = defaultdict(dict)
    team_a_players = []
    dates_list = []

    # 1. Process Wellness
    for metric, fpath in wellness_files.items():
        with open(fpath, "r", encoding="utf-8") as f:
            reader = csv.reader(f)
            header = next(reader)
            t_indices = [(i, col) for i, col in enumerate(header) if col.startswith("TeamA-")]
            if not team_a_players:
                team_a_players = [col for _, col in t_indices]

            for row in reader:
                if not row or not row[0]:
                    continue
                dt_iso = datetime.strptime(row[0].strip(), "%d.%m.%Y").strftime("%Y-%m-%d")
                if dt_iso not in dates_list:
                    dates_list.append(dt_iso)

                for idx, player in t_indices:
                    val = row[idx].strip()
                    master_dict[(dt_iso, player)][metric] = val if val != "" else ""

    # 2. Process Training Load
    for metric, fpath in tl_files.items():
        with open(fpath, "r", encoding="utf-8") as f:
            reader = csv.reader(f)
            header = next(reader)
            t_indices = [(i, col) for i, col in enumerate(header) if col.startswith("TeamA-")]

            for row in reader:
                if not row or not row[0]:
                    continue
                dt_iso = datetime.strptime(row[0].strip(), "%d.%m.%Y").strftime("%Y-%m-%d")

                for idx, player in t_indices:
                    val = row[idx].strip()
                    master_dict[(dt_iso, player)][metric] = val if val != "" else ""

    # Sort keys by date and player_id
    sorted_keys = sorted(master_dict.keys(), key=lambda x: (x[0], x[1]))

    # Save master table
    master_csv_path = "master_table.csv"
    with open(master_csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["date", "player_id"] + all_metrics)
        for date_val, player_id in sorted_keys:
            vals = master_dict[(date_val, player_id)]
            row = [date_val, player_id] + [vals.get(m, "") for m in all_metrics]
            writer.writerow(row)

    # 3. Process Injury Table
    injury_records = []
    with open("injury/injury.csv", "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            player = row["player_name"].strip()
            if not player.startswith("TeamA-"):
                continue
            raw_ts = row["timestamp"].strip()
            dt_iso = datetime.strptime(raw_ts, "%d.%m.%Y").strftime("%Y-%m-%d")

            type_dict = json.loads(row["type"])
            for body_part, severity in type_dict.items():
                injury_records.append({
                    "date": dt_iso,
                    "player_id": player,
                    "body_part": body_part,
                    "severity": severity
                })

    # Sort injury records by date, player_id
    injury_records.sort(key=lambda x: (x["date"], x["player_id"], x["body_part"]))

    # Save injury table
    injury_csv_path = "injury_table.csv"
    with open(injury_csv_path, "w", newline="", encoding="utf-8") as f:
        fieldnames = ["date", "player_id", "body_part", "severity"]
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(injury_records)

    # 4. Compute requested statistics
    total_master_rows = len(sorted_keys)

    # Date range with non-zero data
    non_zero_dates = set()
    for (dt_val, _), vals in master_dict.items():
        for m in all_metrics:
            val_str = vals.get(m, "")
            if val_str != "":
                try:
                    num = float(val_str)
                    if num > 0:
                        non_zero_dates.add(dt_val)
                        break
                except ValueError:
                    pass

    nz_sorted = sorted(list(non_zero_dates))
    date_range_start = nz_sorted[0]
    date_range_end = nz_sorted[-1]

    # % missing per column
    missing_pcts = {}
    for m in all_metrics:
        missing_count = sum(1 for k in sorted_keys if master_dict[k].get(m, "") == "")
        pct = (missing_count / total_master_rows) * 100
        missing_pcts[m] = (missing_count, pct)

    # Total injury events
    total_injury_events = len(injury_records)

    print("=== SUMMARY METRICS ===")
    print(f"Date range with non-zero data: {date_range_start} to {date_range_end} ({len(nz_sorted)} active days)")
    print(f"Total rows in master table: {total_master_rows:,}")
    print("\n% Missing per column:")
    for m in all_metrics:
        count, pct = missing_pcts[m]
        print(f"  - {m}: {pct:.2f}% missing ({count:,} / {total_master_rows:,})")

    print(f"\nTotal injury events for TeamA: {total_injury_events}")

if __name__ == "__main__":
    run_pipeline()
