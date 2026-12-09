import datetime
import pandas as pd
import streamlit as st
import altair as alt

import decision_log
import tools
import triage

st.set_page_config(
    page_title="Morning Squad Check",
    page_icon="⚽",
    layout="wide"
)

def get_short_id(player_id: str) -> str:
    """Returns the first 8 characters after 'TeamA-'."""
    if player_id.startswith("TeamA-"):
        return player_id[len("TeamA-"):len("TeamA-") + 8]
    return player_id[:8]

@st.cache_data
def get_squad_triage(date_str: str):
    return triage.squad_triage(date_str)

@st.cache_data
def get_trend_7d(player_id: str, date_str: str):
    return tools.trend_7d(player_id, date_str)

@st.cache_data
def get_baseline_compare(player_id: str, date_str: str):
    return tools.baseline_compare(player_id, date_str)

# Header
st.title("⚽ Morning Squad Check")
st.caption("Athletic trainer daily triage, monitoring & workload readiness")

# Sidebar Date Picker & Athlete Slicer
st.sidebar.header("Date Selection")
default_date = datetime.date(2020, 6, 22)
min_date = datetime.date(2020, 1, 1)
max_date = datetime.date(2021, 12, 31)

selected_date = st.sidebar.date_input(
    "Check date",
    value=default_date,
    min_value=min_date,
    max_value=max_date
)
date_str = selected_date.strftime("%Y-%m-%d")

# Fetch squad triage data
squad = get_squad_triage(date_str)

st.sidebar.markdown("---")

# Compact, intuitive labels for trigger reason codes
SHORT_REASONS = {
    "ZERO_LOAD_7D": "Zero-load context required",
    "READINESS_DEVIATION": "Readiness",
    "FATIGUE_DEVIATION": "More tired than usual",
    "SLEEP_DEVIATION": "Sleep",
    "LOAD_HISTORY_INSUFFICIENT": "Load history <14 active days",
    "LOAD_MISSING": "No load measurement",
    "READINESS_MISSING": "No survey",
    "READINESS_INSUFFICIENT_DATA": "Low survey hist",
    "NO_SIGNIFICANT_DEVIATION": "No review trigger"
}

def strongest_trigger_label(result: dict) -> str:
    """Label the largest supported trigger using its deterministic signed z."""
    supported = [
        (metric, info["signed_z"])
        for metric, info in result.get("interpretations", {}).items()
        if info.get("adequate") and info.get("triggered")
        and info.get("signed_z") is not None
    ]
    if not supported:
        return "Review"
    metric, _ = min(supported, key=lambda item: item[1])
    return {"readiness": "Readiness", "fatigue": "More tired than usual",
            "sleep": "Sleep quality"}.get(metric, metric)

# Move Player Slicer to Sidebar directly below Date Selection
st.sidebar.header("Athlete Slicer")
player_choices = [p["player"] for p in squad]

def format_player_option(pid: str) -> str:
    p_info = next(p for p in squad if p["player"] == pid)
    flag_prefix = "🚩 " if p_info.get("flagged", False) else ""
    short = get_short_id(pid)
    status = p_info["status"]
    score = p_info["score"]
    reasons = p_info.get("reasons", [])
    
    if status == "Needs more info":
        return f"{short} · Needs more info"
    elif status == "Routine":
        return f"{short} · Routine ({score:.1f}σ)"
    else:
        trigger = strongest_trigger_label(p_info)
        return f"{flag_prefix}{short} · Look closer: {trigger} ({score:.1f}σ)"

if "selected_player" not in st.session_state or st.session_state["selected_player"] not in player_choices:
    st.session_state["selected_player"] = squad[0]["player"]

selected_player_id = st.sidebar.selectbox(
    "Select athlete to inspect:",
    options=player_choices,
    index=player_choices.index(st.session_state["selected_player"]),
    format_func=format_player_option
)
if selected_player_id != st.session_state["selected_player"]:
    st.session_state["selected_player"] = selected_player_id
    st.rerun()

# Filter state
if "status_filter" not in st.session_state:
    st.session_state["status_filter"] = "All"

# Summary KPIs with Clickable Filter Buttons
flagged_players = [p for p in squad if p.get("flagged", False)]
look_closer_count = sum(1 for p in squad if p["status"] == "Look closer")
needs_info_count = sum(1 for p in squad if p["status"] == "Needs more info")
routine_count = sum(1 for p in squad if p["status"] == "Routine")

col1, col2, col3, col4 = st.columns(4)
with col1:
    with st.container(border=True):
        st.metric("Priority Cases", str(len(flagged_players)))
        btn_label = "Showing Priority" if st.session_state["status_filter"] == "Flagged" else "Filter: Priority"
        if st.button(btn_label, key="btn_filter_flagged", width="stretch"):
            st.session_state["status_filter"] = "All" if st.session_state["status_filter"] == "Flagged" else "Flagged"
            st.rerun()
with col2:
    with st.container(border=True):
        st.metric("Look closer", str(look_closer_count))
        if st.button("Filter: Look closer", key="btn_filter_look_closer", width="stretch"):
            st.session_state["status_filter"] = "All" if st.session_state["status_filter"] == "Look closer" else "Look closer"
            st.rerun()
with col3:
    with st.container(border=True):
        st.metric("Needs more info", str(needs_info_count))
        if st.button("Filter: Needs more info", key="btn_filter_needs_info", width="stretch"):
            st.session_state["status_filter"] = "All" if st.session_state["status_filter"] == "Needs more info" else "Needs more info"
            st.rerun()
with col4:
    with st.container(border=True):
        st.metric("Routine", str(routine_count))
        if st.button("Filter: Routine", key="btn_filter_routine", width="stretch"):
            st.session_state["status_filter"] = "All" if st.session_state["status_filter"] == "Routine" else "Routine"
            st.rerun()

st.caption(
    f"{len(flagged_players)} priority cases shown · "
    f"{look_closer_count - len(flagged_players)} additional Look closer cases require review. "
    f"{needs_info_count} Needs more info cases require clarification. "
    "The priority limit does not change athlete statuses."
)
st.caption(f"Routine: {triage.ROUTINE_DESCRIPTION}")
st.caption("1.5σ is a transparent prototype review threshold, not a clinical cutoff.")

st.markdown("---")

# Apply Status Filter to Squad Table
active_filter = st.session_state.get("status_filter", "All")
if active_filter == "Flagged":
    filtered_squad = [p for p in squad if p.get("flagged", False)]
elif active_filter in ["Look closer", "Needs more info", "Routine"]:
    filtered_squad = [p for p in squad if p["status"] == active_filter]
else:
    filtered_squad = squad

# 1. Squad Overview Table (Full extended width)
header_cols = st.columns([3, 1])
with header_cols[0]:
    st.subheader(f"Squad Triage Overview ({date_str})")
    if active_filter != "All":
        st.caption(f"Filtered by status: **{active_filter}** ({len(filtered_squad)} of {len(squad)} athletes displayed). Click any row to inspect.")
    else:
        st.caption("Showing all 27 athletes. Click any row in the table below to inspect their 7-day metric trajectories.")
with header_cols[1]:
    if active_filter != "All":
        if st.button("✕ Reset Filter (Show All)", key="btn_reset_filter", width="stretch"):
            st.session_state["status_filter"] = "All"
            st.rerun()

if len(filtered_squad) == 0:
    st.info("ℹ️ No players to show for this status filter.")
else:
    day_decisions = decision_log.latest_by_player(date_str)
    table_rows = []
    for p in filtered_squad:
        flag_str = "🚩" if p.get("flagged", False) else "—"
        short_id = get_short_id(p["player"])
        reasons = p.get("reasons", [])
        if p["status"] == "Look closer":
            top_reason = strongest_trigger_label(p)
        elif reasons:
            top_reason = SHORT_REASONS.get(reasons[0], reasons[0].replace("_", " ").title())
        else:
            top_reason = "Stable"

        table_rows.append({
            "Flag": flag_str,
            "Short ID": short_id,
            "Status": p["status"],
            "Trigger deviation": f"{p['score']:.2f}σ",
            "Top Reason": top_reason,
            "Staff decision": day_decisions.get(p["player"], {}).get("decision", "—"),
            "Full ID": p["player"]
        })

    df_display = pd.DataFrame(table_rows)

    event = st.dataframe(
        df_display[["Flag", "Short ID", "Status", "Trigger deviation", "Top Reason", "Staff decision"]],
        hide_index=True,
        width="stretch",
        height=380,
        selection_mode="single-row",
        on_select="rerun",
        column_config={
            "Flag": st.column_config.TextColumn("Priority", width="small"),
            "Short ID": st.column_config.TextColumn("Athlete", width="small"),
            "Status": st.column_config.TextColumn("Status", width="medium"),
            "Trigger deviation": st.column_config.TextColumn(
                "Trigger deviation (σ)",
                help="Largest adverse deviation in standard-deviation units for the metric listed as Primary Trigger.",
                width="small"
            ),
            "Top Reason": st.column_config.TextColumn("Primary Trigger", width="medium"),
            "Staff decision": st.column_config.TextColumn("Staff decision", width="medium"),
        }
    )

    # Update selection if user clicked a row in the table
    if event and hasattr(event, "selection") and event.selection and event.selection.rows:
        clicked_idx = event.selection.rows[0]
        if clicked_idx < len(filtered_squad):
            clicked_player = filtered_squad[clicked_idx]["player"]
            if clicked_player != st.session_state.get("selected_player"):
                st.session_state["selected_player"] = clicked_player
                st.rerun()

st.markdown("---")

# 2. Athlete Deep-Dive Inspection Panel
selected_info = next(p for p in squad if p["player"] == st.session_state["selected_player"])
selected_short = get_short_id(selected_info["player"])
selected_pid = selected_info["player"]

# Athlete Header
with st.container(border=True):
    flag_badge = "🚩 PRIORITY" if selected_info.get("flagged", False) else "NOT PRIORITIZED"
    st.markdown(f"### Athlete: `{selected_short}` — {flag_badge}")
    st.caption(f"Full ID: `{selected_pid}`")

    info_cols = st.columns(3)
    info_cols[0].markdown(f"**Status:** `{selected_info['status']}`")
    info_cols[1].markdown(f"**Adverse wellness deviation:** `{selected_info['score']:.2f}σ` *(vs baseline)*")
    
    if selected_info.get("reasons"):
        translated_reasons = [SHORT_REASONS.get(r, r.replace("_", " ").title()) for r in selected_info["reasons"]]
        reasons_text = ", ".join(translated_reasons)
    else:
        reasons_text = "Stable"
    info_cols[2].markdown(f"**Triggers:** `{reasons_text}`")

for warning in selected_info.get("warnings", []):
    st.warning(warning)
if selected_info["status"] == "Routine":
    st.caption(triage.ROUTINE_DESCRIPTION)

# 3. 7-Day Metric Trends & 28-Day Baseline Reference
st.markdown("#### 7-Day Metric Trajectories (t-6 to t)")
bcomp = get_baseline_compare(selected_pid, date_str)
trend = get_trend_7d(selected_pid, date_str)

metric_configs = [
    ("readiness", "Readiness (1-10)", "higher", "Higher is better"),
    ("soreness", "Soreness (1-5)", "lower", "Lower is better"),
    ("fatigue", "Fatigue / freshness score (1-5)", "higher", "Higher is better"),
    ("sleep", "Sleep Quality (1-5)", "higher", "Higher is better"),
    ("daily_load", "Daily Load (AU)", None, "Context only; no better/worse direction")
]

trend_cols = st.columns(5)
dates_short = [d[5:] for d in trend["dates"]]

for i, (m_key, m_label, direction, guidance) in enumerate(metric_configs):
    with trend_cols[i]:
        with st.container(border=True):
            st.markdown(f"**{m_label}**")
            st.caption(guidance)
            vals = trend.get(m_key, [None] * 7)
            latest_val = vals[-1] if vals else None
            logged_count = sum(1 for v in vals if v is not None)
            
            # Baseline reference average
            m_info = bcomp.get(m_key, {})
            base_avg = m_info.get("average") if m_info.get("status") == "ok" else None
            
            if latest_val is not None:
                val_str = f"{latest_val:.1f}" if isinstance(latest_val, (int, float)) else str(latest_val)
                delta_str = f"{m_info.get('diff'):+.1f} vs avg" if m_info.get("diff") is not None else None
                delta_color = "off" if direction is None else ("inverse" if direction == "lower" else "normal")
                st.metric("Today", val_str, delta=delta_str, delta_color=delta_color)
            else:
                st.metric("Today", "—")
                
            chart_df = pd.DataFrame({
                "Date": dates_short,
                "Value": vals
            })
            if direction is not None and base_avg is not None:
                chart_df["Comparison"] = chart_df["Value"].map(
                    lambda value: (
                        "At average" if value == base_avg else
                        "Better than average" if (value > base_avg) == (direction == "higher") else
                        "Worse than average"
                    ) if pd.notna(value) else None
                )
            
            if logged_count == 0:
                st.caption("No logs in 7-day window")
            elif m_key == "daily_load":
                # Bar chart for Training Load
                bars = alt.Chart(chart_df).mark_bar(
                    cornerRadiusTopLeft=4,
                    cornerRadiusTopRight=4,
                    color="#38bdf8"
                ).encode(
                    x=alt.X("Date:O", title=None, axis=alt.Axis(labels=True, labelAngle=-45)),
                    y=alt.Y("Value:Q", title=None, scale=alt.Scale(zero=True), axis=alt.Axis(format="d")),
                    tooltip=["Date:O", "Value:Q"]
                )
                text = alt.Chart(chart_df).mark_text(
                    dy=-8, fontSize=10, color="#e2e8f0", fontWeight=600
                ).encode(
                    x=alt.X("Date:O"),
                    y=alt.Y("Value:Q"),
                    text=alt.Text("Value:Q", format=",.0f")
                )
                chart = bars + text
                if base_avg is not None:
                    rule = alt.Chart(pd.DataFrame({"avg": [base_avg]})).mark_rule(
                        strokeDash=[4, 4], color="#f59e0b", strokeWidth=1.5
                    ).encode(y="avg:Q")
                    chart = chart + rule
                chart = chart.properties(height=140)
                st.altair_chart(chart, width="stretch")
            else:
                # Dynamic scale for wellness to clearly emphasize day-to-day changes
                valid_vals = [v for v in vals if v is not None]
                min_v = min(valid_vals)
                max_v = max(valid_vals)
                if base_avg is not None:
                    min_v = min(min_v, base_avg)
                    max_v = max(max_v, base_avg)
                
                # Zoom domain with 0.8 padding
                pad = 0.8
                domain_min = max(0.5, min_v - pad)
                domain_max = min(10.5 if m_key == "readiness" else 5.5, max_v + pad)
                y_scale = alt.Scale(domain=[domain_min, domain_max])
                
                # Separate contiguous runs so neither lines nor areas bridge blanks.
                chart_df["Segment"] = chart_df["Value"].isna().cumsum()
                clean_df = chart_df.dropna(subset=["Value"])
                wellness_x = alt.X(
                    "Date:O", title=None, scale=alt.Scale(domain=dates_short),
                    axis=alt.Axis(labels=True, labelAngle=-45)
                )
                
                # Area fill + Line + Points + Labels
                area = alt.Chart(chart_df).mark_area(
                    opacity=0.15, color="#38bdf8"
                ).encode(
                    x=wellness_x,
                    detail="Segment:N",
                    y=alt.Y("Value:Q", scale=y_scale)
                )
                
                line = alt.Chart(chart_df).mark_line(
                    strokeWidth=2.5,
                    color="#38bdf8"
                ).encode(
                    x=wellness_x,
                    detail="Segment:N",
                    y=alt.Y("Value:Q", title=None, scale=y_scale, axis=alt.Axis(format=".1f")),
                    tooltip=["Date:O", "Value:Q"]
                )

                chart = area + line
                if "Comparison" in chart_df:
                    points = alt.Chart(clean_df).mark_point(filled=True, size=65).encode(
                        x=alt.X("Date:O"),
                        y=alt.Y("Value:Q", scale=y_scale),
                        color=alt.Color(
                            "Comparison:N",
                            scale=alt.Scale(
                                domain=["Better than average", "Worse than average", "At average"],
                                range=["#16a34a", "#dc2626", "#94a3b8"]
                            ),
                            legend=None
                        ),
                        tooltip=["Date:O", "Value:Q", "Comparison:N"]
                    )
                    chart = chart + points
                
                text = alt.Chart(clean_df).mark_text(
                    dy=-12, fontSize=11, fontWeight=600, color="#f8fafc"
                ).encode(
                    x=alt.X("Date:O"),
                    y=alt.Y("Value:Q", scale=y_scale),
                    text=alt.Text("Value:Q", format=".1f")
                )
                
                chart = chart + text
                
                if base_avg is not None:
                    rule = alt.Chart(pd.DataFrame({"avg": [base_avg]})).mark_rule(
                        strokeDash=[4, 4], color="#f59e0b", strokeWidth=1.5
                    ).encode(y="avg:Q")
                    chart = chart + rule
                    
                chart = chart.properties(height=140)
                st.altair_chart(chart, width="stretch")

            # Logging completeness caption
            if logged_count == 1:
                st.caption("⚠️ 1/7 days logged; other days are missing")
            elif logged_count < 7:
                st.caption(f"ℹ️ {logged_count}/7 days logged")
            else:
                st.caption("✅ 7/7 days logged")

st.caption("🟡 **Dashed line**: 28-day baseline average | **Green/red points**: favorable/unfavorable vs average | **Numbers**: Recorded daily values | Gaps: missing observations")
st.caption("Soreness and training load are descriptive only; directional review rules are not defined for Update 1.")
st.markdown("")

# 4. 28-Day Baseline Comparison Table (baseline_compare)
st.markdown("#### 28-Day Baseline Comparison")

bcomp_rows = []
metric_labels = {
    "readiness": "Readiness",
    "soreness": "Soreness",
    "fatigue": "Fatigue / freshness (lower = more tired)",
    "sleep": "Sleep Quality",
    "daily_load": "Daily Load"
}

for m_key in ["readiness", "soreness", "fatigue", "sleep", "daily_load"]:
    m_info = bcomp.get(m_key, {})
    stat = m_info.get("status", "missing")
    val = m_info.get("value")
    avg = m_info.get("average")
    diff = m_info.get("diff")
    std = m_info.get("std")
    n_days = m_info.get("n_days")
    
    bcomp_rows.append({
        "Metric": metric_labels.get(m_key, m_key),
        "Status": stat,
        "Today": f"{val:.2f}" if val is not None else "—",
        "28d Avg": f"{avg:.2f}" if avg is not None else "—",
        "Diff": f"{diff:+.2f}" if diff is not None else "—",
        "28d Std": f"{std:.2f}" if std is not None else "—",
        "Valid Days": str(n_days) if n_days is not None else "—"
    })

df_bcomp = pd.DataFrame(bcomp_rows)

st.dataframe(
    df_bcomp,
    hide_index=True,
    width="stretch",
    column_config={
        "Metric": st.column_config.TextColumn("Metric", width="medium"),
        "Status": st.column_config.TextColumn("Status", width="small"),
        "Today": st.column_config.TextColumn("Today", width="small"),
        "28d Avg": st.column_config.TextColumn("28d Avg", width="small"),
        "Diff": st.column_config.TextColumn("Diff", width="small"),
        "28d Std": st.column_config.TextColumn("28d Std", width="small"),
        "Valid Days": st.column_config.TextColumn("Valid Days", width="small"),
    }
)

brief_shown = "none (Routine)"

# 5. Manually authored AI explanation, always revalidated before display.
# Routine stays entirely deterministic; no packet/brief authoring is requested.
if selected_info["status"] != "Routine":
    import ai_briefs
    packet = ai_briefs.build_packet(selected_pid, date_str)
    saved_brief = ai_briefs.load_saved(packet)
    with st.container(border=True):
        title = "AI-generated brief"
        if selected_info["status"] == "Needs more info":
            title += " — interpretation withheld"
        st.markdown(f"#### {title}")
        st.caption("Authored with Claude from the verified packet only; deterministic grounding checks are required before display.")
        if saved_brief is None:
            brief_shown = "unavailable"
            st.info("No validated AI brief is available for this case.")
        elif saved_brief["error"]:
            brief_shown = "failed checks"
            st.info(saved_brief["error"])
        else:
            brief_shown = "validated"
            output = saved_brief["output"]
            st.text(output["brief"])
            if output["abstained"]:
                st.caption("Explicit abstention: Yes")
                st.info(output["abstention_reason"])
            st.caption("Human staff decide what, if anything, to do.")
            if output["source_ids"]:
                st.markdown("##### External supporting evidence")
                for source in packet["sources"]:
                    if source["id"] in output["source_ids"]:
                        st.markdown(f"**[{source['id']}]** {source['citation']}")
                        st.caption(source["locator"])
            else:
                st.caption("No external sources cited; this explanation uses deterministic case data only.")

# 6. Human checkpoint: staff record their decision. The system never changes it.
st.markdown("#### Staff decision")
with st.container(border=True):
    st.caption(
        f"System status: **{selected_info['status']}**. The system suggests; staff decide. "
        "Each save adds a row to decision_log.csv (earlier rows are kept)."
    )
    # A message set before st.rerun() would be lost; show it on the next run instead.
    saved_message = st.session_state.pop("decision_saved_message", None)
    if saved_message:
        st.success(saved_message)
    previous = decision_log.latest_by_player(date_str).get(selected_pid)
    if previous:
        st.caption(f"Last saved: **{previous['decision']}** at {previous['saved_at']}"
                   + (f" - note: {previous['note']}" if previous["note"] else ""))
    with st.form(key=f"decision_{date_str}_{selected_pid}", clear_on_submit=True):
        # No preselected answer: staff must choose, so "Agree" is never recorded by default.
        decision = st.radio("Decision", decision_log.DECISIONS, index=None, horizontal=True)
        note = st.text_input("Note (required for an override)",
                             placeholder="e.g. player reported travel day; known context")
        if st.form_submit_button("Save decision"):
            try:
                decision_log.save_decision(
                    date_str, selected_pid, selected_info["status"],
                    selected_info.get("flagged", False), brief_shown, decision, note)
                st.session_state["decision_saved_message"] = "Decision saved."
                st.rerun()
            except ValueError as exc:
                st.error(str(exc))

with st.expander(f"Decision log for {date_str}"):
    rows = decision_log.load_decisions(date_str)
    if rows:
        log_df = pd.DataFrame(rows)
        log_df["player"] = log_df["player"].map(get_short_id)
        st.dataframe(log_df, hide_index=True, width="stretch")
        st.download_button("Download full log (CSV)",
                           pd.DataFrame(decision_log.load_decisions()).to_csv(index=False),
                           file_name="decision_log.csv", mime="text/csv")
    else:
        st.caption("No decisions saved for this date yet.")
