import os
import json
import pandas as pd
import numpy as np

# Load tables once at module import time
_MASTER_DF = pd.read_csv("master_table.csv")
_MASTER_DF["date"] = pd.to_datetime(_MASTER_DF["date"])

_INJURY_DF = pd.read_csv("injury_table.csv")
_INJURY_DF["date"] = pd.to_datetime(_INJURY_DF["date"])

_ALL_PLAYERS = sorted(_MASTER_DF["player_id"].unique().tolist())

def _resolve_player_id(player: str) -> str:
    """Resolve a full or prefix player ID to the full unique player ID."""
    if player in _ALL_PLAYERS:
        return player
    matches = [p for p in _ALL_PLAYERS if p.startswith(player)]
    if len(matches) == 1:
        return matches[0]
    elif len(matches) > 1:
        return matches[0]
    matches = [p for p in _ALL_PLAYERS if player.lower() in p.lower()]
    if matches:
        return matches[0]
    raise ValueError(f"Player '{player}' not found among the 27 squad players.")

def squad_snapshot(date) -> pd.DataFrame:
    """
    Returns a DataFrame with one row per player (all 27) and columns:
    readiness, soreness, fatigue, sleep, daily_load, acwr.
    """
    dt = pd.to_datetime(date)
    sub = _MASTER_DF[_MASTER_DF["date"] == dt].copy()
    
    # Reindex to all 27 players so no player is dropped
    sub = sub.set_index("player_id").reindex(_ALL_PLAYERS)
    sub.index.name = "player_id"
    
    if "sleep_quality" in sub.columns and "sleep" not in sub.columns:
        sub["sleep"] = sub["sleep_quality"]
        
    cols = ["readiness", "soreness", "fatigue", "sleep", "daily_load", "acwr"]
    return sub[cols]

def load_reliability(player: str, date, thresh: int = 14) -> dict:
    """
    Computes reliability flag based on days with daily_load > 0 in the
    28 days before the date (excluding the date: [date - 28d, date - 1d]).
    Also returns zero_load_days_last_7: count of days with daily_load == 0
    in the 7 days before the date (excluding the date: [date - 7d, date - 1d]).
    Blank days are not counted as zero.
    """
    p_id = _resolve_player_id(player)
    dt = pd.to_datetime(date)
    
    start_dt = dt - pd.Timedelta(days=28)
    end_dt = dt - pd.Timedelta(days=1)
    
    player_data = _MASTER_DF[_MASTER_DF["player_id"] == p_id]
    window_data = player_data[(player_data["date"] >= start_dt) & (player_data["date"] <= end_dt)]
    
    nonzero_days = int((window_data["daily_load"] > 0).sum())
    reliable = bool(nonzero_days >= thresh)
    
    # 7-day pre-window [date - 7d, date - 1d]
    start_7 = dt - pd.Timedelta(days=7)
    window_7 = player_data[(player_data["date"] >= start_7) & (player_data["date"] <= end_dt)]
    zero_load_days_last_7 = int((window_7["daily_load"].notna() & (window_7["daily_load"] == 0)).sum())
    
    return {
        "player": p_id,
        "date": dt.strftime("%Y-%m-%d"),
        "nonzero_days": nonzero_days,
        "window_days": 28,
        "reliable": reliable,
        "zero_load_days_last_7": zero_load_days_last_7
    }

def baseline_compare(player: str, date) -> dict:
    """
    Compares the date's metrics to the player's 28-day historical baseline
    ([date - 28d, date - 1d], skipping blanks).
    For each metric returns a plain dict with:
    status ("ok", "insufficient data" or "missing"), value, average, diff, n_days.
    Numbers are None when status is not "ok".
    """
    p_id = _resolve_player_id(player)
    dt = pd.to_datetime(date)
    
    start_dt = dt - pd.Timedelta(days=28)
    end_dt = dt - pd.Timedelta(days=1)
    
    player_data = _MASTER_DF[_MASTER_DF["player_id"] == p_id]
    window_data = player_data[(player_data["date"] >= start_dt) & (player_data["date"] <= end_dt)]
    
    day_data = player_data[player_data["date"] == dt]
    
    metrics_map = {
        "readiness": "readiness",
        "soreness": "soreness",
        "fatigue": "fatigue",
        "sleep": "sleep_quality",
        "daily_load": "daily_load"
    }
    
    out = {}
    for m_out, m_col in metrics_map.items():
        if len(day_data) > 0 and pd.notna(day_data[m_col].iloc[0]):
            curr_val = float(day_data[m_col].iloc[0])
        else:
            curr_val = None
            
        valid_vals = window_data[m_col].dropna()
        n_days = int(len(valid_vals))
        
        if n_days < 10:
            out[m_out] = {
                "status": "insufficient data",
                "value": None,
                "average": None,
                "diff": None,
                "std": None,
                "n_days": None
            }
        elif curr_val is None:
            out[m_out] = {
                "status": "missing",
                "value": None,
                "average": None,
                "diff": None,
                "std": None,
                "n_days": None
            }
        else:
            avg_val = float(valid_vals.mean())
            diff_val = float(curr_val - avg_val)
            std_val = float(valid_vals.std()) if pd.notna(valid_vals.std()) else 0.0
            out[m_out] = {
                "status": "ok",
                "value": curr_val,
                "average": avg_val,
                "diff": diff_val,
                "std": std_val,
                "n_days": n_days
            }
            
    return out

def trend_7d(player: str, date) -> dict:
    """
    Returns the last 7 days ending on the date (inclusive: [date - 6d, date]),
    oldest first, with blanks kept as None.
    """
    p_id = _resolve_player_id(player)
    dt = pd.to_datetime(date)
    
    date_range = pd.date_range(dt - pd.Timedelta(days=6), dt)
    date_strs = [d.strftime("%Y-%m-%d") for d in date_range]
    
    player_data = _MASTER_DF[_MASTER_DF["player_id"] == p_id]
    sub = player_data[player_data["date"].isin(date_range)].set_index("date").reindex(date_range)
    
    metrics_map = {
        "readiness": "readiness",
        "soreness": "soreness",
        "fatigue": "fatigue",
        "sleep": "sleep_quality",
        "daily_load": "daily_load",
        "acwr": "acwr"
    }
    
    out = {"dates": date_strs}
    for m_out, m_col in metrics_map.items():
        vals = []
        for v in sub[m_col]:
            if pd.isna(v):
                vals.append(None)
            else:
                vals.append(float(v))
        out[m_out] = vals
        
    return out

def search_sources(query: str, k: int = 3) -> list:
    """
    Searches the source library (sources/library.json) using simple keyword matching
    over citation and summary. Returns a list of dicts:
    [{"id": ..., "citation": ..., "summary": ...}]
    up to k entries, or an empty list if nothing matches or the query is empty.
    """
    if not query or not isinstance(query, str) or not query.strip():
        return []
    
    base_dir = os.path.dirname(os.path.abspath(__file__))
    library_path = os.path.join(base_dir, "sources", "library.json")
    if not os.path.exists(library_path):
        library_path = os.path.join("sources", "library.json")
        if not os.path.exists(library_path):
            return []
            
    try:
        with open(library_path, "r", encoding="utf-8") as f:
            sources = json.load(f)
    except Exception:
        return []
        
    query_terms = [t.lower() for t in query.strip().split() if t.strip()]
    if not query_terms:
        return []
        
    scored_matches = []
    for entry in sources:
        # Only explicitly approved, traceable entries enter the active workflow.
        if (entry.get("approved") is not True or entry.get("id") == "S1"
                or not entry.get("url", "").startswith("https://")
                or "placeholder" in str(entry).lower()):
            continue
        citation = entry.get("citation", "")
        summary = entry.get("summary", "")
        text = f"{citation} {summary}".lower()
        
        match_count = sum(1 for term in query_terms if term in text)
        if match_count > 0:
            scored_matches.append((
                match_count,
                dict(entry)
            ))
            
    scored_matches.sort(key=lambda x: x[0], reverse=True)
    return [item[1] for item in scored_matches[:k]]
