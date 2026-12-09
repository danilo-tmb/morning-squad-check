import pandas as pd
import numpy as np

df_m = pd.read_csv("master_table.csv")
df_m["date"] = pd.to_datetime(df_m["date"])
df_inj = pd.read_csv("injury_table.csv")
df_inj["date"] = pd.to_datetime(df_inj["date"])

# 1. Player first activity
first_act = {}
for p, g in df_m.groupby("player_id"):
    act = g[(g["daily_load"] > 0) | (g["readiness"].notna())]
    if len(act) > 0:
        first_act[p] = act["date"].min()

# 2. Extract 29 episodes (merging within 7d per player)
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

# 3. For each episode, check:
# - nonzero load days in [onset - 28d, onset - 1d]
# - sum of load in [onset - 7d, onset - 1d] -> if == 0, "already out"
df_m_sorted = df_m.sort_values(["player_id", "date"]).set_index(["player_id", "date"])

ep_info = []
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
    
    ep_info.append({
        "ep_idx": idx + 1,
        "player_id": p,
        "onset": onset,
        "nonzero_28": nonzero_28,
        "pass_14": nonzero_28 >= 14,
        "pass_10": nonzero_28 >= 10,
        "already_out": already_out,
        "load_7": load_7
    })

df_ep_info = pd.DataFrame(ep_info)
print("=== EPISODES PASSING RULE (>=14 and >=10) ===")
print(f"Total episodes: {len(df_ep_info)}")
print(f"Pass >= 14: {df_ep_info['pass_14'].sum()}")
print(f"Pass >= 10: {df_ep_info['pass_10'].sum()}")
print(f"Already out count (load_7 == 0): {df_ep_info['already_out'].sum()}")
print(f"Already out among pass >= 14: {(df_ep_info['pass_14'] & df_ep_info['already_out']).sum()}")
print(f"Already out among pass >= 10: {(df_ep_info['pass_10'] & df_ep_info['already_out']).sum()}")
print()

print(df_ep_info[["ep_idx", "player_id", "onset", "nonzero_28", "pass_14", "pass_10", "already_out"]].to_string())

