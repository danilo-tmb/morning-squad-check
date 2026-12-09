import tools

def run_tests():
    print("=" * 60)
    print("RUNNING SQUAD MORNING CHECK TOOLS TESTS")
    print("=" * 60)

    # Test a: squad_snapshot on 2020-05-19 returns 27 rows.
    try:
        df_snap = tools.squad_snapshot("2020-05-19")
        expected_cols = ["readiness", "soreness", "fatigue", "sleep", "daily_load", "acwr"]
        has_27_rows = len(df_snap) == 27
        has_cols = all(c in df_snap.columns for c in expected_cols)
        if has_27_rows and has_cols:
            status_a = "PASS"
            detail_a = f"Returned {len(df_snap)} rows with all required columns."
        else:
            status_a = "FAIL"
            detail_a = f"Rows={len(df_snap)}, Cols={list(df_snap.columns)}"
    except Exception as e:
        status_a = "FAIL"
        detail_a = f"Exception: {e}"
    print(f"a. squad_snapshot on 2020-05-19 returns 27 rows: {status_a} ({detail_a})")

    # Test b: load_reliability for a player on day 1 or 2 of the data returns reliable = False.
    try:
        res_b = tools.load_reliability("TeamA-74afe68c", "2020-03-21")
        if res_b["reliable"] is False and res_b["nonzero_days"] < 14:
            status_b = "PASS"
            detail_b = f"reliable=False, nonzero_days={res_b['nonzero_days']}/28 (thresh=14)."
        else:
            status_b = "FAIL"
            detail_b = f"reliable={res_b['reliable']}, nonzero_days={res_b['nonzero_days']}."
    except Exception as e:
        status_b = "FAIL"
        detail_b = f"Exception: {e}"
    print(f"b. load_reliability for player on day 1 or 2 returns reliable = False: {status_b} ({detail_b})")

    # Test c: load_reliability for TeamA-3e5f6e2b on 2020-06-22 returns reliable = True and zero_load_days_last_7 = 7.
    try:
        res_c = tools.load_reliability("TeamA-3e5f6e2b", "2020-06-22")
        is_reliable = (res_c["reliable"] is True)
        zero_7 = res_c.get("zero_load_days_last_7")
        if is_reliable and zero_7 == 7:
            status_c = "PASS"
            detail_c = f"reliable=True (nonzero_days={res_c['nonzero_days']}), zero_load_days_last_7={zero_7}."
        else:
            status_c = "FAIL"
            detail_c = f"reliable={res_c['reliable']}, zero_load_days_last_7={zero_7}."
    except Exception as e:
        status_c = "FAIL"
        detail_c = f"Exception: {e}"
    print(f"c. load_reliability for TeamA-3e5f6e2b on 2020-06-22 returns reliable = True and zero_load_days_last_7 = 7: {status_c} ({detail_c})")

    # Test d: baseline_compare returns 'insufficient data' early, and 'missing' for blank readiness.
    try:
        res_d_early = tools.baseline_compare("TeamA-74afe68c", "2020-03-21")
        res_d_blank = tools.baseline_compare("TeamA-0362cdd5", "2021-07-30")
        res_d_ok = tools.baseline_compare("TeamA-0362cdd5", "2021-07-29")
        
        early_r = res_d_early["readiness"]
        blank_r = res_d_blank["readiness"]
        ok_r = res_d_ok["readiness"]
        
        is_early_insufficient = (early_r["status"] == "insufficient data" and early_r["value"] is None and early_r["std"] is None)
        is_blank_missing = (blank_r["status"] == "missing" and blank_r["value"] is None and blank_r["std"] is None)
        is_ok_has_std = (ok_r["status"] == "ok" and ok_r["std"] is not None and isinstance(ok_r["std"], float))
        
        if is_early_insufficient and is_blank_missing and is_ok_has_std:
            status_d = "PASS"
            detail_d = f"Early status='{early_r['status']}', blank status='{blank_r['status']}', ok status='{ok_r['status']}' with std={ok_r['std']:.2f}."
        else:
            status_d = "FAIL"
            detail_d = f"early={early_r}, blank={blank_r}, ok={ok_r}."
    except Exception as e:
        status_d = "FAIL"
        detail_d = f"Exception: {e}"
    print(f"d. baseline_compare returns 'insufficient data' early, 'missing' for blank day, and 'std' for ok day: {status_d} ({detail_d})")

    # Test e: trend_7d always returns exactly 7 entries per metric.
    try:
        res_e = tools.trend_7d("TeamA-74afe68c", "2020-03-21")
        expected_metrics = ["readiness", "soreness", "fatigue", "sleep", "daily_load", "acwr"]
        lengths = {m: len(res_e[m]) for m in expected_metrics}
        if all(l == 7 for l in lengths.values()) and len(res_e.get("dates", [])) == 7:
            status_e = "PASS"
            detail_e = "All 6 metrics returned lists of exactly 7 entries."
        else:
            status_e = "FAIL"
            detail_e = f"Metric lengths: {lengths}."
    except Exception as e:
        status_e = "FAIL"
        detail_e = f"Exception: {e}"
    print(f"e. trend_7d always returns exactly 7 entries per metric: {status_e} ({detail_e})")

    # Test f: search_sources keyword matching and nonsense fallback
    try:
        res_f_match = tools.search_sources("training load")
        res_f_none = tools.search_sources("nonsense_query_9999")
        if len(res_f_match) >= 1 and res_f_match[0]["id"] == "S2" and res_f_none == []:
            status_f = "PASS"
            detail_f = f"Matching query returned {len(res_f_match)} entry ('{res_f_match[0]['id']}'), nonsense query returned []."
        else:
            status_f = "FAIL"
            detail_f = f"match={res_f_match}, none={res_f_none}"
    except Exception as e:
        status_f = "FAIL"
        detail_f = f"Exception: {e}"
    print(f"f. search_sources returns matching entry and empty list on nonsense: {status_f} ({detail_f})")

    print("=" * 60)
    return {
        "a": status_a,
        "b": status_b,
        "c": status_c,
        "d": status_d,
        "e": status_e,
        "f": status_f
    }

if __name__ == "__main__":
    run_tests()
