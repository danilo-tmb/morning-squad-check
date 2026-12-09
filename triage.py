import tools

SCORE_CUTOFF = 1.5  # Transparent prototype threshold, not a clinical cutoff.
ALERT_BUDGET = 5  # Prioritization only; never changes status.
RELIABLE_THRESH = 14

# SoccerMon PDF, Table 1 and Fig. 2: lower readiness, freshness and sleep
# quality are worse. Fig. 2 does not establish the soreness scale anchors;
# soreness and load remain descriptive until their review rules are defined.
METRICS_FOR_SCORE = ["readiness", "fatigue", "sleep"]
ROUTINE_DESCRIPTION = (
    "No additional review trigger was identified by Morning Squad Check "
    "from the available data."
)

REASON_MESSAGES = {
    "LOAD_HISTORY_INSUFFICIENT": "Training-load history is unreliable for load interpretation (fewer than 14 active days in the prior 28 days).",
    "LOAD_MISSING": "Today's training load is missing; load interpretation cannot be supported.",
    "ZERO_LOAD_7D": "Seven consecutive days of zero recorded training load; confirm participation/training context before interpreting the load pattern.",
}
for metric, label in [("readiness", "Readiness"), ("fatigue", "Fatigue / freshness score"), ("sleep", "Sleep quality")]:
    REASON_MESSAGES[f"{metric.upper()}_MISSING"] = f"Today's {label.lower()} is missing."
    REASON_MESSAGES[f"{metric.upper()}_INSUFFICIENT_DATA"] = f"{label} has fewer than 10 observations in the prior 28 days."
    REASON_MESSAGES[f"{metric.upper()}_COMPARISON_UNDEFINED"] = f"{label} comparison in standard deviations is undefined; confirm baseline variability before interpreting the change."


def triage(player: str, date) -> dict:
    """Review each interpretation independently, then aggregate one status.

    Supported adverse wellness trigger > inadequate data/context > Routine.
    Score is the largest supported adverse wellness deviation, never injury risk.
    """
    rel = tools.load_reliability(player, date, thresh=RELIABLE_THRESH)
    bcomp = tools.baseline_compare(player, date)
    trend = tools.trend_7d(player, date)
    triggers = []
    warnings = []
    interpretations = {}
    adverse_scores = []

    for metric in METRICS_FOR_SCORE:
        info = bcomp.get(metric, {})
        status = info.get("status", "missing")
        reason = None
        signed_z = None
        if status != "ok":
            suffix = "INSUFFICIENT_DATA" if status == "insufficient data" else "MISSING"
            reason = f"{metric.upper()}_{suffix}"
        elif info.get("diff") is None or info.get("std") is None:
            reason = f"{metric.upper()}_COMPARISON_UNDEFINED"
        elif info["std"] > 0:
            signed_z = info["diff"] / info["std"]
        elif info["std"] == 0 and info["diff"] == 0:
            # Constant history with an unchanged value needs no z-score.
            signed_z = 0.0
        else:
            reason = f"{metric.upper()}_COMPARISON_UNDEFINED"

        triggered = signed_z is not None and signed_z <= -SCORE_CUTOFF
        if reason:
            warnings.append(reason)
        if triggered:
            triggers.append(f"{metric.upper()}_DEVIATION")
        if signed_z is not None:
            adverse_scores.append(max(0.0, -signed_z))
        interpretations[metric] = {
            "adequate": reason is None,
            "signed_z": signed_z,
            "triggered": triggered,
            "reason": reason,
        }

    load_reasons = []
    if not rel.get("reliable", False):
        load_reasons.append("LOAD_HISTORY_INSUFFICIENT")
    if trend["daily_load"][-1] is None:
        load_reasons.append("LOAD_MISSING")
    if rel.get("zero_load_days_last_7", 0) == 7:
        load_reasons.append("ZERO_LOAD_7D")
    warnings.extend(load_reasons)
    interpretations["daily_load"] = {
        "adequate": not load_reasons,
        "triggered": False,  # No agreed directional load review rule.
        "reasons": load_reasons,
    }

    status = "Look closer" if triggers else ("Needs more info" if warnings else "Routine")
    return {
        "player": rel["player"],
        "date": rel["date"],
        "status": status,
        "score": round(max(adverse_scores, default=0.0), 4),
        "reasons": triggers + warnings or ["NO_SIGNIFICANT_DEVIATION"],
        "warnings": [REASON_MESSAGES[reason] for reason in warnings],
        "interpretations": interpretations,
        "raw_tools": {
            "load_reliability": rel,
            "baseline_compare": bcomp,
            "trend_7d": trend,
        },
    }


def squad_triage(date) -> list:
    """Rank supported findings by adverse deviation; prioritize at most five.

    Zero-load context does not receive independent ranking priority. Every
    athlete retains the status assigned by triage, including overflow cases.
    """
    results = [triage(player, date) for player in tools._ALL_PLAYERS]
    results.sort(
        key=lambda item: (item["status"] == "Look closer", item["score"], item["player"]),
        reverse=True,
    )
    prioritized = 0
    for result in results:
        result["flagged"] = result["status"] == "Look closer" and prioritized < ALERT_BUDGET
        if result["flagged"]:
            prioritized += 1
    return results
