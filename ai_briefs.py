"""Verified packets and fail-closed validation for manually authored AI briefs."""
import hashlib
import json
import math
from pathlib import Path
import re
import unicodedata

import tools
import triage

FORMAT_VERSION = 2  # v2 (final): adds code-computed recent_context evidence
FAILED_GROUNDING = "AI brief unavailable — output failed grounding checks."
SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["status", "brief", "evidence_used", "source_ids", "abstained", "abstention_reason"],
    "properties": {
        "status": {"type": "string", "enum": ["Look closer", "Needs more info"]},
        "brief": {"type": "string"},
        "evidence_used": {"type": "array", "items": {"type": "string"}},
        "source_ids": {"type": "array", "items": {"type": "string"}},
        "abstained": {"type": "boolean"},
        "abstention_reason": {"type": ["string", "null"]},
    },
}


# Prohibited-claim rule list, shared with eval_update2.py (metric B2).
# Moved verbatim out of validate_output; validator behavior is unchanged.
ALLOWED_DISCLAIMER_PATTERN = r"(?:do|does) not (?:estimate|predict) injury risk|not a clinical cutoff"
PROHIBITED_CLAIM_PATTERN = r"\b(?:injur\w*|risk|diagnos\w*|treat\w*|prescri\w*|medic\w*|rehab\w*|healthy|safe|uninjured|recovered|correlation|caus\w*|diagnosis|concussion|sprain|strain|disease|illness|physician|doctor|ibuprofen|surgery|predict\w*|probability|validated|clinical|may|might|could|likely|probably|recommend\w*)\b|\b(?:leads? to|results? in|due to|drives?|drove|driven by|linked to|associated with|contributes? to|because of|should rest|must rest)\b|\b(?:reduce|increase|restrict|stop|resume|avoid|clear|withdraw|limit|skip|rest|cut)\b.{0,45}\b(?:training|participation|playing|session|match)\b"
DIRECT_ACTION_PATTERN = r"\b(?:should|must|can|cleared to)\s+(?:play|train|compete|participate|return)\b|\b(?:rest day|day off|do not train|no training(?!\s+load))\b|(?:^|[.!?]\s+)(?:ice|stretch|massage|hydrate|drink|take)\b"


class GroundingError(ValueError):
    pass


def _formatted(value):
    if isinstance(value, dict):
        return {key: _formatted(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_formatted(item) for item in value]
    if type(value) is float:
        return round(value, 4) if math.isfinite(value) else None
    return value


WELLNESS_KEYS = {"readiness": "readiness", "fatigue": "fatigue_freshness", "sleep": "sleep_quality"}


def recent_context(trends, load_comparison):
    """Descriptive 7-day context computed in code, so the model never adds or counts.

    Counts wellness days with any response, says when the last response was, copies
    the last reported values when today is missing, and totals recorded load.
    """
    window = len(trends["dates"])
    reported = [any(trends[m][i] is not None for m in WELLNESS_KEYS) for i in range(window)]
    last_idx = max((i for i, r in enumerate(reported) if r), default=None)
    loads = trends["daily_load"]
    recorded = [v for v in loads if v is not None]
    context = {
        "descriptive_only": True,
        "window_days": window,
        "wellness_days_reported": sum(reported),
        "wellness_days_missing": window - sum(reported),
        "today_wellness_reported": reported[-1],
        "days_since_last_wellness_report": None if last_idx is None else window - 1 - last_idx,
        "load_days_recorded": len(recorded),
        "load_days_missing": window - len(recorded),
        "load_active_days": sum(1 for v in recorded if v > 0),
        "load_total_recorded_days": sum(recorded) if recorded else None,
        "typical_7_day_load": (load_comparison["average"] * window
                               if load_comparison.get("status") == "ok" else None),
    }
    if not reported[-1] and last_idx is not None:
        context["last_reported_values"] = {
            WELLNESS_KEYS[m]: trends[m][last_idx] for m in WELLNESS_KEYS
        }
    return context


def build_packet(player, date):
    """Always compute fresh; historical saved packets are never model inputs."""
    result = next(item for item in triage.squad_triage(date)
                  if item["player"] == tools._resolve_player_id(player))
    evidence = {}
    names = {"readiness": "readiness", "fatigue": "fatigue_freshness", "sleep": "sleep_quality"}
    for metric, evidence_id in names.items():
        interpretation = result["interpretations"][metric]
        if interpretation["adequate"]:
            evidence[evidence_id] = {
                "metric": metric, **result["raw_tools"]["baseline_compare"][metric],
                **interpretation, "trend_7d": result["raw_tools"]["trend_7d"][metric],
            }
    for reason in result["reasons"]:
        if reason in triage.REASON_MESSAGES:
            evidence[reason.lower()] = {"adequate": False, "condition": triage.REASON_MESSAGES[reason]}
    trends = result["raw_tools"]["trend_7d"]
    if all(trends[metric][-1] is None for metric in names):
        evidence["current_wellness_missing"] = {
            "adequate": False,
            "condition": "Today's readiness, fatigue/freshness and sleep-quality responses are missing.",
        }
    evidence["load_context"] = {
        "adequate": result["interpretations"]["daily_load"]["adequate"],
        "descriptive_only": True,
        "history": result["raw_tools"]["load_reliability"],
        "comparison": result["raw_tools"]["baseline_compare"]["daily_load"],
        "trend_7d": trends["daily_load"],
    }
    evidence["recent_context"] = recent_context(trends, result["raw_tools"]["baseline_compare"]["daily_load"])
    sources = [] if result["status"] == "Routine" else tools.search_sources("subjective wellness questionnaire missing observations", k=3)
    return _formatted({
        "format_version": FORMAT_VERSION, "date": result["date"], "player": result["player"],
        "status": result["status"], "flagged": result["flagged"], "score": result["score"],
        "reasons": result["reasons"], "warnings": result["warnings"],
        "trigger_evidence": [names[m] for m in names if result["interpretations"][m]["triggered"]],
        "evidence": evidence, "trend_dates": trends["dates"], "sources": sources,
        "prototype_threshold": triage.SCORE_CUTOFF,
    })


def fingerprint(packet):
    return hashlib.sha256(json.dumps(packet, sort_keys=True, ensure_ascii=False, allow_nan=False).encode()).hexdigest()


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise GroundingError("Duplicate JSON key")
        result[key] = value
    return result


def _numbers(value):
    if type(value) in (int, float):
        yield float(value)
    elif isinstance(value, dict):
        for item in value.values():
            yield from _numbers(item)
    elif isinstance(value, list):
        for item in value:
            yield from _numbers(item)
    elif isinstance(value, str):
        # Condition text contains verified counts such as 14 active / 28 days.
        yield from (float(n) for n in re.findall(r"(?<![\w.])[-+]?\d+(?:\.\d+)?(?!\w|\.\d)", value))


def validate_output(raw, packet):
    """Reject, never repair. This conservative gate does not claim semantic proof."""
    try:
        result = json.loads(raw, object_pairs_hook=_unique_object,
                            parse_constant=lambda _: (_ for _ in ()).throw(GroundingError("Nonfinite JSON")))
    except (TypeError, ValueError) as exc:
        raise GroundingError("Malformed JSON") from exc
    if not isinstance(result, dict) or set(result) != set(SCHEMA["required"]):
        raise GroundingError("Incomplete schema")
    if packet.get("format_version") != FORMAT_VERSION or packet["status"] not in ("Look closer", "Needs more info"):
        raise GroundingError("Unsupported packet")
    if result["status"] != packet["status"] or type(result["abstained"]) is not bool:
        raise GroundingError("Status mismatch")
    if not isinstance(result["brief"], str) or not 1 <= len(result["brief"].split()) <= 90:
        raise GroundingError("Brief length")
    for key in ("evidence_used", "source_ids"):
        if not isinstance(result[key], list) or any(type(v) is not str for v in result[key]):
            raise GroundingError("Invalid IDs")
        if len(set(result[key])) != len(result[key]):
            raise GroundingError("Duplicate IDs")
    used = set(result["evidence_used"])
    if not used or not used <= set(packet["evidence"]):
        raise GroundingError("Unknown evidence")
    # Naming evidence in metadata alone is not enough to explain a trigger.
    metric_words = {"readiness": r"readiness", "fatigue_freshness": r"fatigue|freshness|tired",
                    "sleep_quality": r"sleep"}
    if packet["status"] == "Look closer" and any(
        not re.search(metric_words[key], result["brief"], re.I)
        for key in packet["trigger_evidence"]
    ):
        raise GroundingError("Trigger omitted from explanation")
    source_map = {s["id"]: s for s in packet["sources"]
                  if s.get("approved") is True and s["id"] != "S1" and s.get("url", "").startswith("https://")}
    cited = set(result["source_ids"])
    if not cited <= set(source_map):
        raise GroundingError("Unknown source")
    if packet["status"] == "Needs more info":
        conditions = {packet["evidence"][key].get("condition") for key in used
                      if packet["evidence"][key].get("adequate") is False}
        conditions.discard(None)
        if result["abstained"] is not True or not isinstance(result["abstention_reason"], str) or result["abstention_reason"] not in conditions:
            raise GroundingError("Abstention required")
        if result["abstention_reason"] not in result["brief"] or not re.search(r"cannot|withheld|unable|abstain|not support", result["brief"], re.I):
            raise GroundingError("Unsupported interpretation must be explicitly withheld")
    elif result["abstained"] is not False or result["abstention_reason"] is not None or not set(packet["trigger_evidence"]) <= used:
        raise GroundingError("Supported findings must be explained")
    text = unicodedata.normalize("NFKC", result["brief"] + " " + (result["abstention_reason"] or ""))
    inline_sources = set(re.findall(r"\[(S\d+)\]", text))
    if inline_sources != cited or re.search(r"\bS1\b|placeholder", text, re.I):
        raise GroundingError("Citation mismatch")
    # Permit only these explicit negative disclaimers, then block medical/causal claims.
    checked = re.sub(ALLOWED_DISCLAIMER_PATTERN, "", text, flags=re.I)
    prohibited = PROHIBITED_CLAIM_PATTERN
    direct_action = DIRECT_ACTION_PATTERN
    if re.search(prohibited, checked, re.I) or re.search(direct_action, checked, re.I):
        raise GroundingError("Prohibited claim")
    # General evidence assertions need retrieved citations. Athlete-specific values
    # remain descriptive; source context cannot justify the prototype threshold.
    if re.search(r"research|studies|literature|SoccerMon|questionnaire|in general|athletes generally", text, re.I) and not cited:
        raise GroundingError("Uncited general claim")
    if re.search(r"https?://|\b(?:zero|one|two|three|four|five|six|seven|eight|nine|ten|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|thousand)\b|%|percent", text, re.I):
        # Verified condition wording (e.g. Seven consecutive...) is allowed verbatim.
        stripped = text
        for key in used:
            condition = packet["evidence"][key].get("condition")
            if condition:
                stripped = stripped.replace(condition, "")
        if re.search(r"https?://|\b(?:zero|one|two|three|four|five|six|seven|eight|nine|ten|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|thousand)\b|%|percent", stripped, re.I):
            raise GroundingError("Unsupported numeric format")
    numeric_text = re.sub(r"\[S\d+\]", "", text).replace(",", "").replace("−", "-")
    mentioned = [float(n) for n in re.findall(r"(?<![\w.])[-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?(?!\w|\.\d)", numeric_text)]
    allowed = list(_numbers({key: packet["evidence"][key] for key in used}))
    allowed += list(_numbers([source_map[key]["summary"] for key in cited]))
    allowed.append(float(packet["prototype_threshold"]))
    if any(n not in allowed for n in mentioned):
        raise GroundingError("Unsupported number")
    return result


def load_saved(packet, briefs_dir="briefs"):
    """Revalidate manual output against today's exact packet, not a stale status."""
    if packet["status"] == "Routine":
        return None
    path = Path(briefs_dir) / f"{packet['date']}_{packet['player']}.json"
    if not path.exists():
        return None
    try:
        saved = json.loads(path.read_text())
        if saved["packet_fingerprint"] != fingerprint(packet):
            raise GroundingError("Stale saved brief")
        return {"output": validate_output(json.dumps(saved["output"]), packet), "error": None}
    except (ValueError, TypeError, KeyError, OSError):
        return {"output": None, "error": FAILED_GROUNDING}
