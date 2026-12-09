import os
os.environ["MPLCONFIGDIR"] = "/tmp/matplotlib_cache"
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import shutil

# 1. Load data
df_m = pd.read_csv("master_table.csv")
df_m["date"] = pd.to_datetime(df_m["date"])
df_inj = pd.read_csv("injury_table.csv")
df_inj["date"] = pd.to_datetime(df_inj["date"])

# 2. Player first activity
first_act = {}
for p, g in df_m.groupby("player_id"):
    act = g[(g["daily_load"] > 0) | (g["readiness"].notna())]
    if len(act) > 0:
        first_act[p] = act["date"].min()

print("=" * 80)
print("1. EACH PLAYER'S FIRST-ACTIVITY DATE")
print("=" * 80)
act_list = []
for p, d in sorted(first_act.items()):
    p_short = p.split("-")[0] + "-" + p.split("-")[1][:8]
    act_list.append({"Player ID": p_short, "Full Player ID": p, "First Activity Date": d.strftime("%Y-%m-%d")})
df_act = pd.DataFrame(act_list)
print(df_act[["Player ID", "First Activity Date"]].to_string(index=False))
print()

# 2. Daily load and ACWR for first 35 days of activity for TeamA-74afe68c and TeamA-bcc03f81
print("=" * 80)
print("2. DAILY LOAD AND ACWR FOR FIRST 35 DAYS OF ACTIVITY")
print("=" * 80)

p1 = "TeamA-74afe68c-f348-414c-9754-6d6f9df12587"
p2 = "TeamA-bcc03f81-2733-45d3-abf1-f7a709c63e68"

for label, p in [("TeamA-74afe68c (Brief Player)", p1), ("TeamA-bcc03f81", p2)]:
    start_d = first_act[p]
    g = df_m[df_m["player_id"] == p].sort_values("date")
    sub = g[g["date"] >= start_d].head(35).copy()
    sub["day_num"] = range(1, len(sub) + 1)
    print(f"--- {label} | First Activity: {start_d.strftime('%Y-%m-%d')} ---")
    print(sub[["day_num", "date", "daily_load", "acwr"]].to_string(index=False))
    print()

# 3. Independent injury episodes (player-onsets, merging reports within 7 days)
print("=" * 80)
print("3. INDEPENDENT INJURY EPISODES AUDIT (MERGING WITHIN 7 DAYS)")
print("=" * 80)

# Merging reports for the same player within 7 days (all body parts)
df_inj_p = df_inj.sort_values(["player_id", "date"]).reset_index(drop=True)
episodes_player = []
for player, group in df_inj_p.groupby("player_id"):
    dates = group["date"].drop_duplicates().sort_values().tolist()
    cur_onset = dates[0]
    last_date = dates[0]
    for d in dates[1:]:
        if (d - last_date).days <= 7:
            last_date = d
        else:
            episodes_player.append({"player_id": player, "onset": cur_onset, "end_date": last_date})
            cur_onset = d
            last_date = d
    episodes_player.append({"player_id": player, "onset": cur_onset, "end_date": last_date})

df_ep_p = pd.DataFrame(episodes_player)
df_ep_p["act_start"] = df_ep_p["player_id"].map(first_act)
df_ep_p["days_since_start"] = (df_ep_p["onset"] - df_ep_p["act_start"]).dt.days
df_ep_p["excluded_28d"] = df_ep_p["days_since_start"] < 28

rem_ep_p = df_ep_p[~df_ep_p["excluded_28d"]]

# Also merging within (player_id, body_part) with gap <= 7d
df_inj_bp = df_inj.sort_values(["player_id", "body_part", "date"]).reset_index(drop=True)
episodes_bp = []
for (player, bp), group in df_inj_bp.groupby(["player_id", "body_part"]):
    dates = group["date"].sort_values().tolist()
    cur_onset = dates[0]
    last_date = dates[0]
    for d in dates[1:]:
        if (d - last_date).days <= 7:
            last_date = d
        else:
            episodes_bp.append({"player_id": player, "body_part": bp, "onset": cur_onset, "end_date": last_date})
            cur_onset = d
            last_date = d
    episodes_bp.append({"player_id": player, "body_part": bp, "onset": cur_onset, "end_date": last_date})

df_ep_bp = pd.DataFrame(episodes_bp)
df_ep_bp["act_start"] = df_ep_bp["player_id"].map(first_act)
df_ep_bp["days_since_start"] = (df_ep_bp["onset"] - df_ep_bp["act_start"]).dt.days
df_ep_bp["excluded_28d"] = df_ep_bp["days_since_start"] < 28

rem_ep_bp = df_ep_bp[~df_ep_bp["excluded_28d"]]
unique_rem_onsets_bp = rem_ep_bp.drop_duplicates(subset=["player_id", "onset"])

print(f"A. Merging reports within 7 days per player (any body part):")
print(f"   - Total episodes before exclusion : {len(df_ep_p)}")
print(f"   - Excluded in first 28 days       : {df_ep_p['excluded_28d'].sum()}")
print(f"   - Remaining episodes post-28d     : {len(rem_ep_p)} across {rem_ep_p['player_id'].nunique()} players")
print()
print(f"B. Merging reports within 7 days per (player, body part):")
print(f"   - Total episodes before exclusion : {len(df_ep_bp)}")
print(f"   - Excluded in first 28 days       : {df_ep_bp['excluded_28d'].sum()}")
print(f"   - Remaining episodes post-28d     : {len(rem_ep_bp)} (covering {len(unique_rem_onsets_bp)} unique player-onset dates across {rem_ep_bp['player_id'].nunique()} players)")
print()

# 4. Total injuries count (player-days and raw rows)
print("=" * 80)
print("4. TOTAL INJURIES AND 28-DAY EXCLUSION COUNTS (ITEM 1 OUTPUT)")
print("=" * 80)
inj_events = df_inj.groupby(["player_id", "date"]).agg({
    "body_part": lambda s: ", ".join(sorted(set(s))),
    "severity": lambda s: ", ".join(sorted(set(s)))
}).reset_index()
inj_events["act_start"] = inj_events["player_id"].map(first_act)
inj_events["days_since_start"] = (inj_events["date"] - inj_events["act_start"]).dt.days
inj_events["excluded_first_28d"] = inj_events["days_since_start"] < 28

total_inj_player_days = len(inj_events)
excluded_count = inj_events["excluded_first_28d"].sum()
remaining_inj = inj_events[~inj_events["excluded_first_28d"]].copy()
remaining_count = len(remaining_inj)

print(f"Total raw injury records in injury_table.csv : {len(df_inj)}")
print(f"Total injury player-days (calendar events)   : {total_inj_player_days}")
print(f"Excluded for falling in player's first 28d   : {excluded_count}")
print(f"Remaining eligible injury dates              : {remaining_count} across {remaining_inj['player_id'].nunique()} players")
print()

# 5. Four Case Pairs and full missing table
print("=" * 80)
print("5. FOUR CASE PAIRS, CONTROLS, AND FULL MISSING VALUES TABLE")
print("=" * 80)

cases = [
    {"idx": 1, "player_id": "TeamA-4051bba7-1170-4c43-b912-8c38815a7625", "inj_date": "2020-04-21"},
    {"idx": 2, "player_id": "TeamA-5cd7a61b-88b2-46d2-94f8-5a0d4f682d93", "inj_date": "2020-04-17"},
    {"idx": 3, "player_id": "TeamA-5a5b135d-d146-4b4c-b3da-efcd4d203f95", "inj_date": "2020-08-08"},
    {"idx": 4, "player_id": "TeamA-74afe68c-f348-414c-9754-6d6f9df12587", "inj_date": "2021-03-25"}
]

metrics_cols = ["readiness", "soreness", "fatigue", "sleep_quality", "daily_load", "acwr"]
metric_display_names = {
    "readiness": "Readiness Score (1–10)",
    "soreness": "Muscle Soreness (1–5)",
    "fatigue": "Fatigue Level (1–5)",
    "sleep_quality": "Sleep Quality (1–5)",
    "daily_load": "Daily Training Load (AU)",
    "acwr": "Acute:Chronic Workload Ratio (ACWR)"
}

selected_cases = []
missing_table_rows = []

for c in cases:
    c_idx = c["idx"]
    p = c["player_id"]
    inj_d = pd.to_datetime(c["inj_date"])
    act_d = first_act[p]
    p_injs = set(df_inj[df_inj["player_id"] == p]["date"].unique())
    p_m = df_m[df_m["player_id"] == p].sort_values("date").set_index("date")

    inj_info = inj_events[(inj_events["player_id"] == p) & (inj_events["date"] == inj_d)].iloc[0]
    bp = inj_info["body_part"]
    sev = inj_info["severity"]

    # Pre-injury window: days -7 to -1 only (7 calendar days)
    inj_window = pd.date_range(inj_d - pd.Timedelta(days=7), inj_d - pd.Timedelta(days=1))
    inj_df = p_m[p_m.index.isin(inj_window)].reindex(inj_window)

    missing_by_metric = {}
    total_miss = 0
    for m in metrics_cols:
        cnt = int(inj_df[m].isna().sum())
        missing_by_metric[m] = cnt
        total_miss += cnt

    # Control search:
    # 1. At least 28 days after first activity
    # 2. No injury within 14 days either side: min distance to any injury > 14
    # 3. Closest calendar date to injury date
    # 4. Complete data across days -7 to -1
    cands = []
    for d, _ in p_m.iterrows():
        days_act = (d - act_d).days
        if days_act < 28:
            continue
        dist_inj = min([abs((d - idate).days) for idate in p_injs]) if p_injs else 999
        if dist_inj <= 14:
            continue
        c_win = pd.date_range(d - pd.Timedelta(days=7), d - pd.Timedelta(days=1))
        sub_c = p_m[p_m.index.isin(c_win)]
        if len(sub_c) == 7 and sub_c[metrics_cols].notna().all().all():
            cands.append({
                "ctrl_date": d,
                "cal_dist": abs((d - inj_d).days),
                "days_since_act": days_act,
                "dist_inj": dist_inj,
                "ctrl_df": sub_c
            })

    cands.sort(key=lambda x: x["cal_dist"])
    best_ctrl = cands[0]
    ctrl_d = best_ctrl["ctrl_date"]
    ctrl_days_since_act = best_ctrl["days_since_act"]
    ctrl_df = best_ctrl["ctrl_df"]

    selected_cases.append({
        "case_idx": c_idx,
        "player_id": p,
        "inj_date": inj_d,
        "body_part": bp,
        "severity": sev,
        "inj_df": inj_df,
        "ctrl_date": ctrl_d,
        "ctrl_days_since_act": ctrl_days_since_act,
        "ctrl_df": ctrl_df,
        "total_miss": total_miss,
        "missing_by_metric": missing_by_metric
    })

    p_short = p.split("-")[0] + "-" + p.split("-")[1][:8]
    missing_table_rows.append({
        "Case": f"Case {c_idx}",
        "Player ID": p_short,
        "Injury Date": inj_d.strftime("%Y-%m-%d"),
        "Days -7 to -1 Window": f"{(inj_d - pd.Timedelta(days=7)).strftime('%Y-%m-%d')} to {(inj_d - pd.Timedelta(days=1)).strftime('%Y-%m-%d')}",
        "Body Part(s)": bp,
        "Severity": sev,
        "Missing (out of 42)": f"{total_miss} / 42 ({(total_miss/42)*100:.1f}%)",
        "Control Date": ctrl_d.strftime("%Y-%m-%d"),
        "Control Days Since First Act": f"{ctrl_days_since_act}d",
        "Cal Dist (Inj vs Ctrl)": f"{best_ctrl['cal_dist']}d"
    })

df_missing = pd.DataFrame(missing_table_rows)
print(df_missing.to_string(index=False))
print()

# 6. Regenerate charts using days -7 to -1 only (exclude Day 0)
days_rel = np.arange(-7, 0) # [-7, -6, -5, -4, -3, -2, -1]
print("=" * 80)
print("6. REGENERATING CHARTS (-7 to -1 DAYS ONLY, NO DAY 0)")
print("=" * 80)

os.makedirs("trend_analysis", exist_ok=True)
art_dir = "/Users/danilo/.gemini/antigravity/brain/684526c4-b208-4c62-bf74-5f32049a8792"

for case in selected_cases:
    c_idx = case["case_idx"]
    p = case["player_id"]
    p_short = p.split("-")[0] + "-" + p.split("-")[1][:8]
    inj_d_str = case["inj_date"].strftime("%Y-%m-%d")
    ctrl_d_str = case["ctrl_date"].strftime("%Y-%m-%d")
    bp = case["body_part"]
    sev = case["severity"]

    fig, axes = plt.subplots(3, 2, figsize=(14, 10.5), sharex=True)
    fig.suptitle(
        f"Case {c_idx}: 7-Day Pre-Injury vs. Matched Control Trajectory (Days -7 to -1 Only)\n"
        f"Player: {p_short} | Pre-Injury Window: {inj_d_str} (Onset) | Matched Control: {ctrl_d_str} ({case['ctrl_days_since_act']}d post-start)",
        fontsize=12.5, fontweight="bold", y=0.98
    )

    for ax_idx, m in enumerate(metrics_cols):
        row = ax_idx // 2
        col = ax_idx % 2
        ax = axes[row, col]

        inj_vals = case["inj_df"][m].values
        ctrl_vals = case["ctrl_df"][m].values

        ax.plot(days_rel, inj_vals, color="#d9534f", marker="o", linewidth=2.2, label=f"Pre-Injury ({inj_d_str} onset)")
        ax.plot(days_rel, ctrl_vals, color="#0275d8", marker="s", linewidth=1.8, linestyle="--", label=f"Matched Control ({ctrl_d_str})")

        ax.set_title(metric_display_names[m], fontsize=11, fontweight="semibold", pad=8)
        ax.set_ylabel("Value", fontsize=9)
        ax.grid(True, linestyle=":", alpha=0.6)

        if m in ["soreness", "fatigue", "sleep_quality"]:
            ax.set_ylim(0.5, 5.5)
            ax.set_yticks([1, 2, 3, 4, 5])
        elif m == "readiness":
            ax.set_ylim(0.5, 10.5)
            ax.set_yticks([1, 3, 5, 7, 9, 10])

        if row == 2:
            ax.set_xlabel("Days Relative to Event (t-7 to t-1; Event Day Excluded)", fontsize=9)
            ax.set_xticks(days_rel)
            ax.set_xticklabels([f"t{d}" for d in days_rel])

        if ax_idx == 0:
            ax.legend(loc="upper left", fontsize=8.5, framealpha=0.9)

    plt.tight_layout(rect=[0, 0.03, 1, 0.95])
    out_filename = f"case_{c_idx}_{p_short}_{inj_d_str}_prewindow_only.png"
    out_filepath = os.path.join("trend_analysis", out_filename)
    plt.savefig(out_filepath, dpi=200)
    plt.close()

    # Also copy to artifact dir
    shutil.copy(out_filepath, os.path.join(art_dir, out_filename))
    print(f"  -> Generated & Saved: {out_filepath}")

print("Done.")
