from streamlit.testing.v1 import AppTest
import datetime
import json
import pyarrow as pa
import triage

def test_app_loads_and_renders():
    at = AppTest.from_file("app.py", default_timeout=30)
    at.run()
    
    # Check that there are no exceptions
    assert not at.exception, f"App raised exception: {at.exception}"
    
    # Check title
    assert len(at.title) >= 1
    assert "Morning Squad Check" in at.title[0].value
    
    # Check date input exists
    assert len(at.date_input) >= 1
    
    # Check metrics displayed (KPIs)
    assert len(at.metric) >= 5  # at least the 5 top KPIs + 5 trend cards
    
    # Check dataframes rendered
    assert len(at.dataframe) >= 2  # squad overview + baseline compare
    
    # Check squad dataframe has 27 rows
    squad_df = at.dataframe[0].value
    assert len(squad_df) == 27, f"Expected 27 players, got {len(squad_df)}"
    
    # Check columns
    assert "Flag" in squad_df.columns
    assert "Short ID" in squad_df.columns
    assert "Status" in squad_df.columns
    assert "Trigger deviation" in squad_df.columns
    assert "Top Reason" in squad_df.columns
    
    # Check baseline comparison dataframe has 5 rows (one per metric)
    bcomp_df = at.dataframe[1].value
    assert len(bcomp_df) == 5, f"Expected 5 baseline metrics, got {len(bcomp_df)}"
    
    # Test selecting a different player
    second_option = at.selectbox[0].options[1]
    at.selectbox[0].select(second_option).run()
    assert not at.exception
    assert at.session_state["selected_player"] == at.selectbox[0].value
    
    # Test changing date to 2021-03-25
    import datetime
    at.date_input[0].set_value(datetime.date(2021, 3, 25)).run()
    assert not at.exception
    squad_df_new = at.dataframe[0].value
    assert len(squad_df_new) == 27
    
    print("Stage 2 AppTest: ALL CHECKS PASSED (initial load, player selection, date change)!")

def test_update1_demo_and_chart_gaps():
    at = AppTest.from_file("app.py", default_timeout=30).run()
    at.date_input[0].set_value(datetime.date(2020, 10, 16)).run()
    assert not at.exception
    # Select through the actual widget so date changes cannot leave an old athlete.
    option = next(o for o in at.selectbox[0].options if "560cb066" in o)
    at.selectbox[0].select(option).run()
    assert not at.exception
    squad = at.dataframe[0].value
    assert set(squad["Status"]) == {"Look closer", "Needs more info", "Routine"}
    assert squad.set_index("Short ID").loc["560cb066", "Status"] == "Look closer"
    primary = squad.set_index("Short ID").loc["560cb066"]
    assert primary["Top Reason"] == "Sleep quality"
    assert primary["Trigger deviation"] == "5.05σ"
    assert "Sleep quality (5.0σ)" in option
    # Every review row pairs its displayed maximum with the actual trigger,
    # regardless of reason ordering or which athlete is selected.
    labels = {"readiness": "Readiness", "fatigue": "More tired than usual", "sleep": "Sleep quality"}
    for result in triage.squad_triage("2020-10-16"):
        if result["status"] == "Look closer":
            supported = [(m, i["signed_z"]) for m, i in result["interpretations"].items()
                         if i.get("adequate") and i.get("triggered")]
            metric, signed_z = min(supported, key=lambda item: item[1])
            row = squad.set_index("Short ID").loc[result["player"][6:14]]
            assert row["Top Reason"] == labels[metric]
            assert row["Trigger deviation"] == f"{-signed_z:.2f}σ"
    assert squad.set_index("Short ID").loc["bcc03f81", "Status"] == "Needs more info"
    assert squad.set_index("Short ID").loc["b58af410", "Status"] == "Routine"
    copy = " ".join(n.value for n in at.markdown) + " " + " ".join(n.value for n in at.caption)
    assert "Fatigue / freshness score (1-5)" in copy
    assert copy.count("Higher is better") >= 3
    assert "Lower is better" in copy
    assert "Context only; no better/worse direction" in copy
    assert "Soreness (1-5)" in copy and "Sleep Quality (1-5)" in copy
    assert "Soreness (1-10)" not in copy
    assert "S1" not in copy and "Placeholder" not in copy
    assert triage.ROUTINE_DESCRIPTION in copy
    charts = at.get("vega_lite_chart")
    assert len(charts) == 5
    for chart in charts[:4]:
        spec = json.loads(chart.proto.spec)
        point_layer = next(layer for layer in spec["layer"] if layer["mark"].get("type") == "point")
        assert point_layer["encoding"]["color"]["field"] == "Comparison"
        assert point_layer["encoding"]["color"]["scale"]["range"] == ["#16a34a", "#dc2626", "#94a3b8"]
        for layer in spec["layer"][:2]:
            assert layer["encoding"]["detail"]["field"] == "Segment"
            assert "10-12" in layer["encoding"]["x"]["scale"]["domain"]
        # The actual frontend dataset retains the blank date and splits the
        # observations on either side into separate line/area groups.
        data_name = spec.get("data", spec["layer"][0].get("data", {}))["name"]
        dataset = next(d for d in chart.proto.datasets if d.name == data_name)
        frame = pa.ipc.open_stream(dataset.data.data).read_all().to_pandas()
        assert len(frame) == 7
        frame = frame.set_index("Date")
        assert frame.loc["10-12", "Value"] != frame.loc["10-12", "Value"]  # NaN
        assert frame.loc["10-11", "Segment"] != frame.loc["10-13", "Segment"]
    option = next(o for o in at.selectbox[0].options if "bcc03f81" in o)
    at.selectbox[0].select(option).run()
    assert not at.exception
    assert any("missing" in warning.value.lower() for warning in at.warning)
    baseline = at.dataframe[1].value.set_index("Metric")
    for metric in ["Readiness", "Soreness", "Fatigue / freshness (lower = more tired)", "Sleep Quality"]:
        assert baseline.loc[metric, "Status"] == "missing"
        assert baseline.loc[metric, "Valid Days"] == "—"
    assert baseline.loc["Daily Load", "Valid Days"] == "28"
    at.button(key="btn_filter_routine").click().run()
    assert not at.exception
    assert set(at.dataframe[0].value["Status"]) == {"Routine"}
    print("Update 1 AppTest: demo statuses, labels, warnings, filters and chart gaps passed!")


def test_priority_overflow_display():
    at = AppTest.from_file("app.py", default_timeout=30).run()
    # March 25 naturally has seven supported review cases under the new rules.
    at.date_input[0].set_value(datetime.date(2021, 3, 25)).run()
    assert not at.exception
    squad = at.dataframe[0].value
    assert sum(squad["Status"] == "Look closer") == 7
    assert sum(squad["Flag"] == "🚩") == 5
    assert any("5 priority cases shown · 2 additional Look closer cases require review" in n.value for n in at.caption)
    at.button(key="btn_filter_flagged").click().run()
    assert len(at.dataframe[0].value) == 5
    at.button(key="btn_filter_look_closer").click().run()
    assert len(at.dataframe[0].value) == 7
    assert set(at.dataframe[0].value["Status"]) == {"Look closer"}
    print("Update 1 AppTest: priority overflow retains all seven review statuses!")


if __name__ == "__main__":
    test_app_loads_and_renders()
    test_update1_demo_and_chart_gaps()
    test_priority_overflow_display()
