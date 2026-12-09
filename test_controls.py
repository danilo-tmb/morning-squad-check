import pandas as pd
import numpy as np

df_m = pd.read_csv("master_table.csv")
df_m["date"] = pd.to_datetime(df_m["date"])
df_inj = pd.read_csv("injury_table.csv")
df_inj["date"] = pd.to_datetime(df_inj["date"])

first_act = {}
for p, g in df_m.groupby("player_id"):
    act = g[(g["daily_load"] > 0) | (g["readiness"].notna())]
    if len(act) > 0:
        first_act[p] = act["date"].min()

# All injury dates by player
all_injs_by_player = df_inj.groupby("player_id")["date"].apply(set).to_dict()

# Calculate for every player-day in df_m:
# 1. days_since_first_act
# 2. nonzero_load_28d_t1 (count of daily_load > 0 in [d-28d, d-1d])
# 3. is_clean_14d (no injury within 14 days either side)
df_sorted = df_m.sort_values(["player_id", "date"]).reset_index(drop=True)
df_sorted["first_act"] = df_sorted["player_id"].map(first_act)
df_sorted["days_since_act"] = (df_sorted["date"] - df_sorted["first_act"]).dt.days

# rolling 28d ending at d-1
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

print("Precomputation finished.")

from test_episodes import df_ep_info

for thresh in [14, 10]:
    col = f"pass_{thresh}"
    kept_episodes = df_ep_info[df_ep_info[col]].copy()
    
    print(f"\n=======================================================")
    print(f"CONTROL SEARCH FOR THRESHOLD >= {thresh} (Kept: {len(kept_episodes)})")
    print(f"=======================================================")
    
    ep_controls_summary = []
    
    for _, ep in kept_episodes.iterrows():
        p = ep["player_id"]
        onset = ep["onset"]
        ep_idx = ep["ep_idx"]
        p_short = p.split("-")[0] + "-" + p.split("-")[1][:8]
        
        # Candidates from SAME player:
        # 1. days_since_act >= 28
        # 2. nonzero_28d_t1 >= thresh
        # 3. dist_to_inj > 14
        cands = df_sorted[
            (df_sorted["player_id"] == p) &
            (df_sorted["days_since_act"] >= 28) &
            (df_sorted["nonzero_28d_t1"] >= thresh) &
            (df_sorted["dist_to_inj"] > 14)
        ].copy()
        
        cands["cal_dist"] = (cands["date"] - onset).dt.days.abs()
        cands = cands.sort_values("cal_dist")
        
        # Take up to 3 closest
        top3 = cands.head(3)
        n_ctrls = len(top3)
        dists = top3["cal_dist"].tolist()
        ctrl_dates = [d.strftime("%Y-%m-%d") for d in top3["date"].tolist()]
        
        ep_controls_summary.append({
            "ep_idx": ep_idx,
            "player": p_short,
            "onset": onset.strftime("%Y-%m-%d"),
            "n_ctrls": n_ctrls,
            "dists": dists,
            "ctrl_dates": ctrl_dates
        })
        
    df_cs = pd.DataFrame(ep_controls_summary)
    lt3 = (df_cs["n_ctrls"] < 3).sum()
    print(f"Episodes with < 3 controls: {lt3} (out of {len(df_cs)})")
    for _, r in df_cs.iterrows():
        print(f"Ep {r['ep_idx']:2d} | {r['player']} | Onset: {r['onset']} | Controls ({r['n_ctrls']}): {r['ctrl_dates']} | Dists: {r['dists']}")

