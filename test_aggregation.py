import pandas as pd
import numpy as np

from test_controls import df_sorted, first_act, df_inj
from test_episodes import df_ep_info

metrics_cols = ["readiness", "soreness", "fatigue", "sleep_quality", "daily_load", "acwr"]

# Function to extract t-7 to t-1 trajectory for a given (player, event_date)
def get_trajectory(player_id, event_date):
    dates = pd.date_range(event_date - pd.Timedelta(days=7), event_date - pd.Timedelta(days=1))
    sub = df_sorted[(df_sorted["player_id"] == player_id) & (df_sorted["date"].isin(dates))].sort_values("date")
    if len(sub) != 7:
        # reindex to ensure 7 days
        sub = sub.set_index("date").reindex(dates)
    else:
        sub = sub.set_index("date")
    # relative days -7 to -1
    sub["rel_day"] = range(-7, 0)
    return sub[["rel_day"] + metrics_cols]

print("get_trajectory defined.")
