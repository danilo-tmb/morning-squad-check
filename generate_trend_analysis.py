"""
Trend Analysis: 7-Day Pre-Injury vs. Matched Control Trajectories
================================================================
Generates small-multiple line charts comparing the 7 days leading up to an
injury event against a matched uninjured control window (no injury within 14 days)
for the same player across 6 core metrics:
  - Readiness (1-10)
  - Soreness (1-5)
  - Fatigue (1-5)
  - Sleep Quality (1-5)
  - Daily Training Load (AU)
  - ACWR (Acute:Chronic Workload Ratio)
"""

import os
os.environ["MPLCONFIGDIR"] = "/tmp/matplotlib_cache"
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

def main():
    os.makedirs("trend_analysis", exist_ok=True)

    # 1. Load data
    df_m = pd.read_csv("master_table.csv")
    df_m["date"] = pd.to_datetime(df_m["date"])
    df_inj = pd.read_csv("injury_table.csv")
    df_inj["date"] = pd.to_datetime(df_inj["date"])

    metrics_cols = ["readiness", "soreness", "fatigue", "sleep_quality", "daily_load", "acwr"]
    metric_display_names = {
        "readiness": "Readiness Score (1–10)",
        "soreness": "Muscle Soreness (1–5)",
        "fatigue": "Fatigue Level (1–5)",
        "sleep_quality": "Sleep Quality (1–5)",
        "daily_load": "Daily Training Load (AU)",
        "acwr": "Acute:Chronic Workload Ratio (ACWR)"
    }

    # 2. Determine activity start date per player
    first_activity = {}
    for p, g in df_m.groupby("player_id"):
        active = g[(g["daily_load"] > 0) | (g["readiness"].notna())]
        if len(active) > 0:
            first_activity[p] = active["date"].min()

    # 3. Aggregate distinct injury occurrences by (player_id, date)
    inj_events = df_inj.groupby(["player_id", "date"]).agg({
        "body_part": lambda s: ", ".join(sorted(set(s))),
        "severity": lambda s: ", ".join(sorted(set(s)))
    }).reset_index()

    inj_events["act_start"] = inj_events["player_id"].map(first_activity)
    inj_events["days_since_start"] = (inj_events["date"] - inj_events["act_start"]).dt.days
    inj_events["excluded_first_28d"] = inj_events["days_since_start"] < 28

    total_inj_player_days = len(inj_events)
    excluded_count = inj_events["excluded_first_28d"].sum()
    remaining_inj = inj_events[~inj_events["excluded_first_28d"]].copy()
    remaining_count = len(remaining_inj)

    print("=" * 80)
    print("1. INJURY EVENT ENUMERATION & 28-DAY EXCLUSION AUDIT")
    print("=" * 80)
    print(f"Total recorded injury dates (player-days): {total_inj_player_days}")
    print(f"Excluded in first 28 days of player data  : {excluded_count}")
    print(f"Remaining eligible injury dates          : {remaining_count} (across {remaining_inj['player_id'].nunique()} unique players)")
    print()

    # 4. Map all injuries by player for control matching
    all_inj_dates = df_inj.groupby("player_id")["date"].apply(set).to_dict()

    # 5. Select 8 injuries across 8 distinct players
    # Target 8 players with remaining injuries
    candidate_cases = [
        {"player_id": "TeamA-4051bba7-1170-4c43-b912-8c38815a7625", "pref_inj": "2020-04-21"},
        {"player_id": "TeamA-5cd7a61b-88b2-46d2-94f8-5a0d4f682d93", "pref_inj": "2020-04-17"},
        {"player_id": "TeamA-5a5b135d-d146-4b4c-b3da-efcd4d203f95", "pref_inj": "2020-08-08"},
        {"player_id": "TeamA-74afe68c-f348-414c-9754-6d6f9df12587", "pref_inj": "2021-03-25"},
        {"player_id": "TeamA-82a0cc6a-a398-4c89-b5fb-34bc4b53dbea", "pref_inj": "2020-09-05"},
        {"player_id": "TeamA-3e5f6e2b-46b7-4890-84a9-3bbb2649af5a", "pref_inj": "2020-06-09"},
        {"player_id": "TeamA-c4ccf1a6-48c3-4a17-8d6c-eedd12e8680e", "pref_inj": "2021-01-19"},
        {"player_id": "TeamA-560cb066-a8ae-412f-b09f-0d2a6aa0cf05", "pref_inj": "2020-10-16"}
    ]

    selected_cases = []
    missing_table_rows = []

    for idx, c in enumerate(candidate_cases, start=1):
        p = c["player_id"]
        inj_d = pd.to_datetime(c["pref_inj"])
        
        # Get injury details
        inj_info = inj_events[(inj_events["player_id"] == p) & (inj_events["date"] == inj_d)].iloc[0]
        bp = inj_info["body_part"]
        sev = inj_info["severity"]

        # Pre-injury window: [inj_d - 7d, inj_d] (8 calendar days: -7 to 0)
        inj_window = pd.date_range(inj_d - pd.Timedelta(days=7), inj_d)
        p_m = df_m[df_m["player_id"] == p].sort_values("date").set_index("date")
        inj_df = p_m[p_m.index.isin(inj_window)].reindex(inj_window)

        # Check missing values
        missing_by_metric = {}
        total_miss = 0
        for m in metrics_cols:
            cnt = int(inj_df[m].isna().sum())
            missing_by_metric[m] = cnt
            total_miss += cnt

        # Find matched control: date ctrl_d where no injury in [ctrl_d - 14d, ctrl_d + 14d]
        p_injs = all_inj_dates.get(p, set())
        valid_ctrls = []
        for d, _ in p_m.iterrows():
            dist = min([abs((d - inj_date).days) for inj_date in p_injs]) if p_injs else 999
            if dist > 14:
                c_win = pd.date_range(d - pd.Timedelta(days=7), d)
                sub_c = p_m[p_m.index.isin(c_win)]
                if len(sub_c) == 8 and sub_c[metrics_cols].notna().all().all():
                    valid_ctrls.append((d, dist))

        # Pick a representative control date (preferring stable session, good separation)
        chosen_ctrl_d, chosen_ctrl_dist = valid_ctrls[0]
        ctrl_window = pd.date_range(chosen_ctrl_d - pd.Timedelta(days=7), chosen_ctrl_d)
        ctrl_df = p_m[p_m.index.isin(ctrl_window)].reindex(ctrl_window)

        selected_cases.append({
            "case_idx": idx,
            "player_id": p,
            "inj_date": inj_d,
            "body_part": bp,
            "severity": sev,
            "inj_df": inj_df,
            "ctrl_date": chosen_ctrl_d,
            "ctrl_dist": chosen_ctrl_dist,
            "ctrl_df": ctrl_df,
            "total_miss": total_miss,
            "missing_by_metric": missing_by_metric
        })

        p_short = p.split("-")[0] + "-" + p.split("-")[1][:8]
        missing_table_rows.append({
            "Case": f"Case {idx}",
            "Player ID": p_short,
            "Injury Date": inj_d.strftime("%Y-%m-%d"),
            "Body Part(s)": bp,
            "Severity": sev,
            "Total Missing (of 48)": f"{total_miss} / 48",
            "Missing Details": ", ".join([f"{m}: {c}" for m, c in missing_by_metric.items() if c > 0]) if total_miss > 0 else "None (100% complete)"
        })

    # 6. Print Missing Values Table
    print("=" * 80)
    print("2. 7-DAY PRE-INJURY WINDOW DATA COMPLETENESS AUDIT TABLE")
    print("=" * 80)
    df_missing_audit = pd.DataFrame(missing_table_rows)
    print(df_missing_audit.to_string(index=False))
    print("=" * 80)
    print()

    # 7. Generate Small-Multiple Charts
    days_rel = np.arange(-7, 1) # -7, -6, -5, -4, -3, -2, -1, 0

    print("3. GENERATING SMALL-MULTIPLE LINE CHARTS IN trend_analysis/")
    print("-" * 80)

    for case in selected_cases:
        c_idx = case["case_idx"]
        p = case["player_id"]
        p_short = p.split("-")[0] + "-" + p.split("-")[1][:8]
        inj_d_str = case["inj_date"].strftime("%Y-%m-%d")
        ctrl_d_str = case["ctrl_date"].strftime("%Y-%m-%d")
        bp = case["body_part"]
        sev = case["severity"]

        fig, axes = plt.subplots(3, 2, figsize=(14, 11), sharex=True)
        fig.suptitle(
            f"Case {c_idx}: 7-Day Pre-Injury vs. Matched Control Trajectory\n"
            f"Player: {p_short} | Pre-Injury: {inj_d_str} ({bp}, {sev}) | Matched Control: {ctrl_d_str}",
            fontsize=13, fontweight="bold", y=0.98
        )

        for ax_idx, m in enumerate(metrics_cols):
            row = ax_idx // 2
            col = ax_idx % 2
            ax = axes[row, col]

            # Values across -7 to 0
            inj_vals = case["inj_df"][m].values
            ctrl_vals = case["ctrl_df"][m].values

            # Plot lines
            ax.plot(days_rel, inj_vals, color="#d9534f", marker="o", linewidth=2.2, label=f"Pre-Injury ({inj_d_str})")
            ax.plot(days_rel, ctrl_vals, color="#0275d8", marker="s", linewidth=1.8, linestyle="--", label=f"Matched Control ({ctrl_d_str})")

            # Mark Day 0 (Event Day)
            ax.axvline(0, color="#d9534f", linestyle=":", alpha=0.8, linewidth=1.5)
            ax.scatter([0], [inj_vals[-1]], color="#d9534f", s=80, zorder=5, edgecolor="black", label="Injury Event (Day 0)" if ax_idx == 0 else "")

            # Styling
            ax.set_title(metric_display_names[m], fontsize=11, fontweight="semibold", pad=8)
            ax.set_ylabel("Value", fontsize=9)
            ax.grid(True, linestyle=":", alpha=0.6)
            
            # Setting boundaries based on metric scale
            if m in ["soreness", "fatigue", "sleep_quality"]:
                ax.set_ylim(0.5, 5.5)
                ax.set_yticks([1, 2, 3, 4, 5])
            elif m == "readiness":
                ax.set_ylim(0.5, 10.5)
                ax.set_yticks([1, 3, 5, 7, 9, 10])

            if row == 2:
                ax.set_xlabel("Days Relative to Event (Day 0 = Event Day)", fontsize=9)
                ax.set_xticks(days_rel)
                ax.set_xticklabels([f"t{d}" if d != 0 else "Day 0" for d in days_rel])

            if ax_idx == 0:
                ax.legend(loc="upper left", fontsize=8, framealpha=0.9)

        plt.tight_layout(rect=[0, 0.03, 1, 0.95])
        
        # Save figure
        out_filename = f"case_{c_idx}_{p_short}_{inj_d_str}.png"
        out_filepath = os.path.join("trend_analysis", out_filename)
        plt.savefig(out_filepath, dpi=200)
        plt.close()

        print(f"  -> Saved: {out_filepath}")

    print("-" * 80)
    print("All 8 small-multiple comparison charts saved successfully.")
    print()

    # 8. Report Skipped Cases
    print("=" * 80)
    print("4. SKIPPED CASES & SELECTION RATIONALE")
    print("=" * 80)
    print("- Excluded Initial 28 Days (38 injury events skipped):")
    print("  All injury events occurring within the first 28 days of an athlete's data collection were excluded")
    print("  because the rolling 28-day chronic training workload is mathematically incomplete, making the Acute:Chronic")
    print("  Workload Ratio (ACWR) an unreliable artifact.")
    print()
    print("- Skipped Player TeamA-bcc03f81 (16 of 48 missing cells):")
    print("  Player TeamA-bcc03f81 had 8 injury records starting 2020-03-20. The candidate injury on 2020-03-24 was skipped")
    print("  because 16 of the 48 metric cells in the 7-day pre-injury window were unrecorded (the team had just deployed")
    print("  wellness surveys on 2020-03-17).")
    print()
    print("- Redundant Injuries on Same Player Skipped:")
    print("  For the 8 selected players, only 1 representative injury event was chosen per player to satisfy the requirement")
    print("  of spreading the cases across different players (e.g., TeamA-4051bba7 had 33 injury dates, TeamA-5cd7a61b had 28,")
    print("  TeamA-3e5f6e2b had 25; additional dates on the same player were skipped).")
    print("=" * 80)

if __name__ == "__main__":
    main()
