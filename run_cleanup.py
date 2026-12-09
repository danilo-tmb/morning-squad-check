import os
os.environ["MPLCONFIGDIR"] = "/tmp/matplotlib_cache"
import argparse
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import shutil

# Load data
df_m = pd.read_csv("master_table.csv")
df_m["date"] = pd.to_datetime(df_m["date"])
df_inj = pd.read_csv("injury_table.csv")
df_inj["date"] = pd.to_datetime(df_inj["date"])

# First activity
first_act = {}
for p, g in df_m.groupby("player_id"):
    act = g[(g["daily_load"] > 0) | (g["readiness"].notna())]
    if len(act) > 0:
        first_act[p] = act["date"].min()

all_injs_by_player = df_inj.groupby("player_id")["date"].apply(set).to_dict()
all_injured_players = set(df_inj["player_id"].unique())
all_27_players = set(df_m["player_id"].unique())

# Prepare sorted master table with reliable flags
df_sorted = df_m.sort_values(["player_id", "date"]).reset_index(drop=True)
df_sorted["first_act"] = df_sorted["player_id"].map(first_act)
df_sorted["days_since_act"] = (df_sorted["date"] - df_sorted["first_act"]).dt.days

df_sorted["load_gt0"] = (df_sorted["daily_load"] > 0).astype(int)
df_sorted["nonzero_28d_t1"] = df_sorted.groupby("player_id")["load_gt0"].transform(
    lambda s: s.shift(1).rolling(28, min_periods=28).sum()
)

def dist_to_inj(row):
    p = row["player_id"]
    d = row["date"]
    injs = all_injs_by_player.get(p, set())
    if not injs:
        return 999
    return min([abs((d - i_d).days) for i_d in injs])

df_sorted["dist_to_inj"] = df_sorted.apply(dist_to_inj, axis=1)

# Extract 29 episodes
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

df_ep = pd.DataFrame(episodes_player)
df_ep["act_start"] = df_ep["player_id"].map(first_act)
df_ep["days_since_start"] = (df_ep["onset"] - df_ep["act_start"]).dt.days
df_ep["excluded_28d"] = df_ep["days_since_start"] < 28

rem_ep = df_ep[~df_ep["excluded_28d"]].sort_values(["onset", "player_id"]).reset_index(drop=True)

# Annotate episodes
ep_rows = []
for idx, row in rem_ep.iterrows():
    p = row["player_id"]
    onset = row["onset"]
    
    # [onset - 28d, onset - 1d]
    w28 = pd.date_range(onset - pd.Timedelta(days=28), onset - pd.Timedelta(days=1))
    sub28 = df_m[(df_m["player_id"] == p) & (df_m["date"].isin(w28))]
    nonzero_28 = (sub28["daily_load"] > 0).sum()
    
    # [onset - 7d, onset - 1d]
    w7 = pd.date_range(onset - pd.Timedelta(days=7), onset - pd.Timedelta(days=1))
    sub7 = df_m[(df_m["player_id"] == p) & (df_m["date"].isin(w7))]
    load_7 = sub7["daily_load"].sum()
    already_out = (load_7 == 0)
    
    ep_rows.append({
        "ep_idx": idx + 1,
        "player_id": p,
        "onset": onset,
        "days_since_start": row["days_since_start"],
        "nonzero_28": nonzero_28,
        "pass_14": nonzero_28 >= 14,
        "pass_10": nonzero_28 >= 10,
        "already_out": already_out,
        "load_7": load_7
    })
df_episodes = pd.DataFrame(ep_rows)

print(f"Loaded {len(df_episodes)} episodes.")
print(f"Pass >= 14: {df_episodes['pass_14'].sum()}, Pass >= 10: {df_episodes['pass_10'].sum()}")


metrics_cols = ["readiness", "soreness", "fatigue", "sleep_quality", "daily_load", "acwr"]
metric_display_names = {
    "readiness": "Readiness Score (1–10)",
    "soreness": "Muscle Soreness (1–5)",
    "fatigue": "Fatigue Level (1–5)",
    "sleep_quality": "Sleep Quality (1–5)",
    "daily_load": "Daily Training Load (AU)",
    "acwr": "Acute:Chronic Workload Ratio (ACWR)"
}

def extract_window(player_id, event_date):
    # Extracts days -7 to -1 (7 rows)
    dates = pd.date_range(event_date - pd.Timedelta(days=7), event_date - pd.Timedelta(days=1))
    sub = df_sorted[(df_sorted["player_id"] == player_id) & (df_sorted["date"].isin(dates))].sort_values("date")
    if len(sub) != 7:
        sub = sub.set_index("date").reindex(dates).reset_index()
        sub["player_id"] = player_id
    sub["rel_day"] = range(-7, 0)
    return sub[["rel_day", "player_id"] + metrics_cols]

def run_pipeline(thresh=14, control_pool_type="same_player", drop_already_out=False, dedupe_controls=False, min_inj_dist=14):
    # control_pool_type: "same_player", "all_injured", "all_27"
    col = f"pass_{thresh}"
    if drop_already_out:
        kept_episodes = df_episodes[df_episodes[col] & (~df_episodes["already_out"])].copy()
    else:
        kept_episodes = df_episodes[df_episodes[col]].copy()

    if dedupe_controls:
        kept_episodes = kept_episodes.sort_values(["onset", "player_id"]).reset_index(drop=True)
    
    # 1. Collect episode trajectories
    ep_trajectories = []
    for _, ep in kept_episodes.iterrows():
        p = ep["player_id"]
        onset = ep["onset"]
        ep_idx = ep["ep_idx"]
        traj = extract_window(p, onset)
        traj["ep_idx"] = ep_idx
        ep_trajectories.append(traj)
    df_all_ep_traj = pd.concat(ep_trajectories, ignore_index=True)
    
    # Missing readiness count per rel_day in kept episodes
    readiness_missing_per_day = {}
    for d in range(-7, 0):
        sub_d = df_all_ep_traj[df_all_ep_traj["rel_day"] == d]
        miss_cnt = sub_d["readiness"].isna().sum()
        readiness_missing_per_day[d] = int(miss_cnt)
        
    # 2. Select controls
    ctrl_trajectories = []
    ctrl_summary = []
    used_controls = set()
    
    for _, ep in kept_episodes.iterrows():
        p = ep["player_id"]
        onset = ep["onset"]
        ep_idx = ep["ep_idx"]
        
        if control_pool_type == "same_player":
            pool = df_sorted[df_sorted["player_id"] == p]
        elif control_pool_type == "all_injured":
            pool = df_sorted[df_sorted["player_id"].isin(all_injured_players)]
        elif control_pool_type == "all_27":
            pool = df_sorted[df_sorted["player_id"].isin(all_27_players)]
            
        cands = pool[
            (pool["days_since_act"] >= 28) &
            (pool["nonzero_28d_t1"] >= thresh) &
            (pool["dist_to_inj"] > min_inj_dist)
        ].copy()

        if dedupe_controls:
            cands = cands[~cands.apply(lambda r: (r["player_id"], r["date"]) in used_controls, axis=1)].copy()
        
        cands["cal_dist"] = (cands["date"] - onset).dt.days.abs()
        cands = cands.sort_values("cal_dist")
        
        top3 = cands.head(3)
        if dedupe_controls:
            for _, c_row in top3.iterrows():
                used_controls.add((c_row["player_id"], c_row["date"]))

        n_ctrls = len(top3)
        ctrl_summary.append({
            "ep_idx": ep_idx,
            "player_id": p,
            "onset": onset,
            "n_ctrls": n_ctrls,
            "dists": top3["cal_dist"].tolist(),
            "ctrl_dates": top3["date"].tolist(),
            "ctrl_players": top3["player_id"].tolist()
        })
        
        for _, c_row in top3.iterrows():
            c_p = c_row["player_id"]
            c_d = c_row["date"]
            c_traj = extract_window(c_p, c_d)
            c_traj["matched_ep_idx"] = ep_idx
            ctrl_trajectories.append(c_traj)
            
    df_all_ctrl_traj = pd.concat(ctrl_trajectories, ignore_index=True)
    
    # 3. Hierarchical Averaging:
    # "compute the average of each of the 6 metrics per player first, then across players, for episodes vs controls"
    
    # Episodes:
    # First: average per player at each rel_day
    ep_player_means = df_all_ep_traj.groupby(["player_id", "rel_day"])[metrics_cols].mean().reset_index()
    # Second: average across players at each rel_day
    ep_grand_means = ep_player_means.groupby("rel_day")[metrics_cols].mean().reset_index()
    
    # Controls:
    # First: average per player at each rel_day
    ctrl_player_means = df_all_ctrl_traj.groupby(["player_id", "rel_day"])[metrics_cols].mean().reset_index()
    # Second: average across players at each rel_day
    ctrl_grand_means = ctrl_player_means.groupby("rel_day")[metrics_cols].mean().reset_index()
    
    return {
        "thresh": thresh,
        "control_pool_type": control_pool_type,
        "drop_already_out": drop_already_out,
        "dedupe_controls": dedupe_controls,
        "min_inj_dist": min_inj_dist,
        "n_episodes": len(kept_episodes),
        "ctrl_summary": ctrl_summary,
        "readiness_missing_per_day": readiness_missing_per_day,
        "df_all_ep_traj": df_all_ep_traj,
        "df_all_ctrl_traj": df_all_ctrl_traj,
        "ep_grand_means": ep_grand_means,
        "ctrl_grand_means": ctrl_grand_means
    }

def main():
    parser = argparse.ArgumentParser(description="Run trajectory analysis with optional cleanup filters.")
    parser.add_argument("--drop-already-out", action="store_true", default=False, help="Drop episodes flagged as already out (0 load in 7d pre-window).")
    parser.add_argument("--dedupe-controls", action="store_true", default=False, help="Deduplicate reused control dates across episodes.")
    parser.add_argument("--min-inj-dist", type=int, default=14, help="Minimum distance (days) to any injury for control candidates.")
    parser.add_argument("--out-dir", type=str, default="cleanup_baseline", help="Directory where results are saved.")
    parser.add_argument("--threshold", type=int, default=14, help="Non-zero training load threshold in prior 28d.")
    parser.add_argument("--control-pool", type=str, default="same_player", choices=["same_player", "all_injured", "all_27"], help="Control pool selection.")
    args = parser.parse_args()

    os.makedirs(args.out_dir, exist_ok=True)
    res = run_pipeline(
        thresh=args.threshold,
        control_pool_type=args.control_pool,
        drop_already_out=args.drop_already_out,
        dedupe_controls=args.dedupe_controls,
        min_inj_dist=args.min_inj_dist
    )
    
    # Save CSV outputs
    res["ep_grand_means"].to_csv(os.path.join(args.out_dir, "ep_grand_means.csv"), index=False)
    res["ctrl_grand_means"].to_csv(os.path.join(args.out_dir, "ctrl_grand_means.csv"), index=False)
    pd.DataFrame(res["ctrl_summary"]).to_csv(os.path.join(args.out_dir, "ctrl_summary.csv"), index=False)
    
    # Generate and save plot
    days_rel = np.arange(-7, 0)
    fig, axes = plt.subplots(3, 2, figsize=(14, 11), sharex=True)
    fig.suptitle(
        f"Group Trajectory: Pre-Injury Episodes vs. Matched Controls (Threshold >= {args.threshold}, N={res['n_episodes']}, Drop Already Out={args.drop_already_out})\n"
        f"Hierarchical Average (Per-Player Mean -> Squad Grand Mean) with Individual Episode Spaghetti Lines",
        fontsize=12, fontweight="bold", y=0.98
    )

    for ax_idx, m in enumerate(metrics_cols):
        row = ax_idx // 2
        col = ax_idx % 2
        ax = axes[row, col]
        
        for ep_i in res["df_all_ep_traj"]["ep_idx"].unique():
            sub_ep = res["df_all_ep_traj"][res["df_all_ep_traj"]["ep_idx"] == ep_i].sort_values("rel_day")
            ax.plot(sub_ep["rel_day"], sub_ep[m], color="#d9534f", alpha=0.22, linewidth=1.2)
            
        ax.plot(days_rel, res["ep_grand_means"][m], color="#c9302c", marker="o", linewidth=2.8, label="Episodes (Grand Mean)")
        ax.plot(days_rel, res["ctrl_grand_means"][m], color="#0275d8", marker="s", linewidth=2.2, linestyle="--", label=f"Controls ({args.control_pool})")
        
        ax.set_title(metric_display_names[m], fontsize=11, fontweight="semibold", pad=8)
        ax.set_ylabel("Value", fontsize=9)
        ax.grid(True, linestyle=":", alpha=0.6)
        
        if m in ["soreness", "fatigue", "sleep_quality"]:
            ax.set_ylim(0.8, 5.2)
            ax.set_yticks([1, 2, 3, 4, 5])
        elif m == "readiness":
            ax.set_ylim(0.8, 10.2)
            ax.set_yticks([1, 3, 5, 7, 9, 10])
            
        if row == 2:
            ax.set_xlabel("Days Relative to Event (t-7 to t-1; Onset Excluded)", fontsize=9)
            ax.set_xticks(days_rel)
            ax.set_xticklabels([f"t{d}" for d in days_rel])
            
        if ax_idx == 0:
            ax.legend(loc="upper left", fontsize=8.5, framealpha=0.9)

    plt.tight_layout(rect=[0, 0.03, 1, 0.95])
    plot_path = os.path.join(args.out_dir, f"group_trajectory_threshold_{args.threshold}_{args.control_pool}.png")
    plt.savefig(plot_path, dpi=200)
    plt.close()

    print(f"Results successfully saved to {args.out_dir}/")
    print(f"Number of episodes: {res['n_episodes']}")
    ctrl_counts = [s['n_ctrls'] for s in res['ctrl_summary']]
    print(f"Controls per episode: min={min(ctrl_counts)}, max={max(ctrl_counts)}, avg={np.mean(ctrl_counts):.2f}")

if __name__ == "__main__":
    main()
