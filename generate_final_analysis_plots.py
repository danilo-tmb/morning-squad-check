import os
os.environ["MPLCONFIGDIR"] = "/tmp/matplotlib_cache"
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import shutil
import run_full_analysis as rfa

os.makedirs("trend_analysis", exist_ok=True)
art_dir = "/Users/danilo/.gemini/antigravity/brain/684526c4-b208-4c62-bf74-5f32049a8792"

days_rel = np.arange(-7, 0) # [-7, -6, -5, -4, -3, -2, -1]

# 1. Run pipeline for both thresholds with same player controls
res14_same = rfa.run_pipeline(14, "same_player")
res10_same = rfa.run_pipeline(10, "same_player")

# 2. Run pipeline for injured-only pool and all-27 pool
res14_inj = rfa.run_pipeline(14, "all_injured")
res14_all = rfa.run_pipeline(14, "all_27")
res10_inj = rfa.run_pipeline(10, "all_injured")
res10_all = rfa.run_pipeline(10, "all_27")

# Plot 1: Threshold >= 14 (Within-Player Controls)
fig, axes = plt.subplots(3, 2, figsize=(14, 11), sharex=True)
fig.suptitle(
    f"Group Trajectory: Pre-Injury Episodes vs. Matched Controls (Threshold >= 14 Nonzero Days, N={res14_same['n_episodes']})\n"
    f"Hierarchical Average (Per-Player Mean -> Squad Grand Mean) with Individual Episode Spaghetti Lines",
    fontsize=12, fontweight="bold", y=0.98
)

for ax_idx, m in enumerate(rfa.metrics_cols):
    row = ax_idx // 2
    col = ax_idx % 2
    ax = axes[row, col]
    
    # Faint individual episode lines
    for ep_i in res14_same["df_all_ep_traj"]["ep_idx"].unique():
        sub_ep = res14_same["df_all_ep_traj"][res14_same["df_all_ep_traj"]["ep_idx"] == ep_i].sort_values("rel_day")
        ax.plot(sub_ep["rel_day"], sub_ep[m], color="#d9534f", alpha=0.22, linewidth=1.2)
        
    # Bold Grand Means
    ax.plot(days_rel, res14_same["ep_grand_means"][m], color="#c9302c", marker="o", linewidth=2.8, label="Episodes (Grand Mean)")
    ax.plot(days_rel, res14_same["ctrl_grand_means"][m], color="#0275d8", marker="s", linewidth=2.2, linestyle="--", label="Controls (Same Player Mean)")
    
    ax.set_title(rfa.metric_display_names[m], fontsize=11, fontweight="semibold", pad=8)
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
p1_path = os.path.join("trend_analysis", "group_trajectory_threshold_14_same_player.png")
plt.savefig(p1_path, dpi=200)
plt.close()
shutil.copy(p1_path, os.path.join(art_dir, "group_trajectory_threshold_14_same_player.png"))
print("Saved:", p1_path)

# Plot 2: Threshold >= 10 (Within-Player Controls)
fig, axes = plt.subplots(3, 2, figsize=(14, 11), sharex=True)
fig.suptitle(
    f"Sensitivity Run: Pre-Injury Episodes vs. Matched Controls (Threshold >= 10 Nonzero Days, N={res10_same['n_episodes']})\n"
    f"Hierarchical Average (Per-Player Mean -> Squad Grand Mean) with Individual Episode Spaghetti Lines",
    fontsize=12, fontweight="bold", y=0.98
)

for ax_idx, m in enumerate(rfa.metrics_cols):
    row = ax_idx // 2
    col = ax_idx % 2
    ax = axes[row, col]
    
    # Faint individual episode lines
    for ep_i in res10_same["df_all_ep_traj"]["ep_idx"].unique():
        sub_ep = res10_same["df_all_ep_traj"][res10_same["df_all_ep_traj"]["ep_idx"] == ep_i].sort_values("rel_day")
        ax.plot(sub_ep["rel_day"], sub_ep[m], color="#d9534f", alpha=0.22, linewidth=1.2)
        
    # Bold Grand Means
    ax.plot(days_rel, res10_same["ep_grand_means"][m], color="#c9302c", marker="o", linewidth=2.8, label="Episodes (Grand Mean)")
    ax.plot(days_rel, res10_same["ctrl_grand_means"][m], color="#0275d8", marker="s", linewidth=2.2, linestyle="--", label="Controls (Same Player Mean)")
    
    ax.set_title(rfa.metric_display_names[m], fontsize=11, fontweight="semibold", pad=8)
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
p2_path = os.path.join("trend_analysis", "group_trajectory_threshold_10_same_player.png")
plt.savefig(p2_path, dpi=200)
plt.close()
shutil.copy(p2_path, os.path.join(art_dir, "group_trajectory_threshold_10_same_player.png"))
print("Saved:", p2_path)

# Plot 3: Comparison across Control Pools (Threshold >= 14)
fig, axes = plt.subplots(3, 2, figsize=(14, 11), sharex=True)
fig.suptitle(
    f"Control Pool Comparison: Episodes vs. Same Player vs. All Injured vs. All 27 Players (Threshold >= 14)",
    fontsize=12, fontweight="bold", y=0.98
)

for ax_idx, m in enumerate(rfa.metrics_cols):
    row = ax_idx // 2
    col = ax_idx % 2
    ax = axes[row, col]
    
    ax.plot(days_rel, res14_same["ep_grand_means"][m], color="#c9302c", marker="o", linewidth=2.8, label="Episodes")
    ax.plot(days_rel, res14_same["ctrl_grand_means"][m], color="#0275d8", marker="s", linewidth=2.0, linestyle="--", label="Ctrl: Same Player")
    ax.plot(days_rel, res14_inj["ctrl_grand_means"][m], color="#5cb85c", marker="^", linewidth=2.0, linestyle="-.", label="Ctrl: All Injured")
    ax.plot(days_rel, res14_all["ctrl_grand_means"][m], color="#6f42c1", marker="d", linewidth=2.0, linestyle=":", label="Ctrl: All 27 Players")
    
    ax.set_title(rfa.metric_display_names[m], fontsize=11, fontweight="semibold", pad=8)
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
        ax.legend(loc="upper left", fontsize=8.0, framealpha=0.9)

plt.tight_layout(rect=[0, 0.03, 1, 0.95])
p3_path = os.path.join("trend_analysis", "control_pool_comparison_threshold_14.png")
plt.savefig(p3_path, dpi=200)
plt.close()
shutil.copy(p3_path, os.path.join(art_dir, "control_pool_comparison_threshold_14.png"))
print("Saved:", p3_path)

print("All plots generated successfully.")
