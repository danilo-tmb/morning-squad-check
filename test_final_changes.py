"""Tests for the final-milestone changes: recent_context, decision log, run-3 preparation.

Written as unittest.TestCase classes (temporary directories instead of pytest's tmp_path)
so they run with either `python -m unittest` or `python -m pytest`.
"""
import copy
import csv
import datetime
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

import ai_briefs
import decision_log
import eval_update2 as ev

DATE = "2020-10-16"
LOOK = "TeamA-560cb066"
INFO = "TeamA-bcc03f81"


class RecentContextTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.look = ai_briefs.build_packet(LOOK, DATE)
        cls.info = ai_briefs.build_packet(INFO, DATE)

    def test_format_version_and_present_on_every_packet(self):
        self.assertEqual(ai_briefs.FORMAT_VERSION, 2)
        for packet in (self.look, self.info, ai_briefs.build_packet("TeamA-b58af410", DATE)):
            self.assertEqual(packet["format_version"], 2)
            self.assertIn("recent_context", packet["evidence"])

    def test_known_look_closer_counts(self):
        ctx = self.look["evidence"]["recent_context"]
        self.assertEqual(self.look["status"], "Look closer")
        self.assertEqual(ctx["window_days"], 7)
        self.assertEqual(ctx["wellness_days_reported"], 6)
        self.assertEqual(ctx["wellness_days_missing"], 1)
        self.assertTrue(ctx["today_wellness_reported"])
        self.assertEqual(ctx["days_since_last_wellness_report"], 0)
        self.assertEqual(ctx["load_total_recorded_days"], 3480.0)
        self.assertEqual(ctx["typical_7_day_load"], 2370.0)
        self.assertNotIn("last_reported_values", ctx)  # only when today is missing
        # Total equals the 7-day load trend shown to staff (missing days are not zeros).
        self.assertEqual(ctx["load_total_recorded_days"],
                         sum(v for v in self.look["evidence"]["load_context"]["trend_7d"] if v is not None))

    def test_needs_more_info_with_today_missing(self):
        ctx = self.info["evidence"]["recent_context"]
        self.assertEqual(self.info["status"], "Needs more info")
        self.assertFalse(ctx["today_wellness_reported"])
        self.assertEqual(ctx["days_since_last_wellness_report"], 1)
        self.assertEqual(set(ctx["last_reported_values"]), {"readiness", "fatigue_freshness", "sleep_quality"})
        self.assertTrue(all(v is not None for v in ctx["last_reported_values"].values()))

    def test_missing_is_not_zero(self):
        trends = {"dates": [f"d{i}" for i in range(7)],
                  "readiness": [None] * 7, "fatigue": [None] * 7, "sleep": [None] * 7,
                  "daily_load": [None, 0.0, None, 100.0, None, None, None]}
        ctx = ai_briefs.recent_context(trends, {"status": "missing"})
        self.assertEqual(ctx["wellness_days_reported"], 0)
        self.assertIsNone(ctx["days_since_last_wellness_report"])
        self.assertNotIn("last_reported_values", ctx)
        self.assertEqual((ctx["load_days_recorded"], ctx["load_days_missing"], ctx["load_active_days"]), (2, 5, 1))
        self.assertEqual(ctx["load_total_recorded_days"], 100.0)
        self.assertIsNone(ctx["typical_7_day_load"])
        ctx = ai_briefs.recent_context(dict(trends, daily_load=[None] * 7), {"status": "missing"})
        self.assertIsNone(ctx["load_total_recorded_days"])


class V3BriefValidationTests(unittest.TestCase):
    """Hand-written v3-style briefs checked by the unchanged validator."""

    @classmethod
    def setUpClass(cls):
        cls.packet = ai_briefs.build_packet(LOOK, DATE)
        cls.output = {
            "status": "Look closer",
            "brief": ("Today's readiness, fatigue/freshness and sleep-quality responses are below "
                      "their personal baselines. These supported comparisons warrant staff review. "
                      "Load on recorded days this week was 3480.0 against a typical 7-day load of "
                      "2370.0, with 1 wellness day missing."),
            "evidence_used": ["readiness", "fatigue_freshness", "sleep_quality", "recent_context"],
            "source_ids": [], "abstained": False, "abstention_reason": None,
        }

    def test_brief_citing_recent_context_passes(self):
        raw = json.dumps(self.output)
        self.assertEqual(ai_briefs.validate_output(raw, self.packet), self.output)

    def test_number_not_in_packet_fails(self):
        bad = copy.deepcopy(self.output)
        bad["brief"] = bad["brief"].replace("3480.0", "3500")
        with self.assertRaisesRegex(ai_briefs.GroundingError, "Unsupported number"):
            ai_briefs.validate_output(json.dumps(bad), self.packet)

    def test_recent_context_numbers_need_the_evidence_item(self):
        bad = dict(self.output, evidence_used=["readiness", "fatigue_freshness", "sleep_quality"])
        with self.assertRaisesRegex(ai_briefs.GroundingError, "Unsupported number"):
            ai_briefs.validate_output(json.dumps(bad), self.packet)


class DecisionLogTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "decision_log.csv"

    def tearDown(self):
        self.tmp.cleanup()

    def save(self, player, decision, note="", minute=0):
        return decision_log.save_decision(DATE, player, "Look closer", True, "validated", decision, note,
                                          path=self.path, now=datetime.datetime(2026, 12, 1, 8, minute))

    def test_round_trip(self):
        row = self.save("P1", decision_log.DECISIONS[0], "  seen \n in person ")
        loaded = decision_log.load_decisions(DATE, path=self.path)
        self.assertEqual(len(loaded), 1)
        self.assertEqual(loaded[0]["decision"], decision_log.DECISIONS[0])
        self.assertEqual(loaded[0]["note"], "seen in person")
        self.assertEqual(loaded[0]["flagged"], "True")
        self.assertEqual(loaded[0]["saved_at"], "2026-12-01 08:00:00")
        self.assertEqual(row["note"], "seen in person")
        self.assertEqual(decision_log.load_decisions("2020-01-01", path=self.path), [])
        with open(self.path, newline="") as fh:
            self.assertEqual(next(csv.reader(fh)), decision_log.FIELDS)

    def test_override_needs_note(self):
        override = next(d for d in decision_log.DECISIONS if d.startswith("Override"))
        for note in ("", "   ", None):
            with self.assertRaisesRegex(ValueError, "override"):
                self.save("P1", override, note)
        self.assertFalse(self.path.exists())
        self.save("P1", override, "known travel day")
        self.assertEqual(len(decision_log.load_decisions(path=self.path)), 1)

    def test_unknown_or_no_decision_rejected(self):
        with self.assertRaisesRegex(ValueError, "Unknown decision"):
            self.save("P1", "Bench him")
        with self.assertRaisesRegex(ValueError, "Choose a decision"):
            self.save("P1", None)
        self.assertFalse(self.path.exists())

    def test_latest_by_player_returns_newest_row(self):
        self.save("P1", decision_log.DECISIONS[0], minute=0)
        self.save("P2", decision_log.DECISIONS[2], minute=1)
        self.save("P1", decision_log.DECISIONS[1], "changed my mind", minute=2)
        latest = decision_log.latest_by_player(DATE, path=self.path)
        self.assertEqual(latest["P1"]["decision"], decision_log.DECISIONS[1])
        self.assertEqual(latest["P2"]["decision"], decision_log.DECISIONS[2])
        self.assertEqual(len(decision_log.load_decisions(DATE, path=self.path)), 3)  # history kept

    def test_module_default_path_is_read_at_call_time(self):
        with patch.object(decision_log, "LOG_FILE", str(self.path)):
            decision_log.save_decision(DATE, "P1", "Routine", False, "none (Routine)", decision_log.DECISIONS[0])
            self.assertEqual(len(decision_log.load_decisions(DATE)), 1)


class AppDecisionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "decision_log.csv"
        self.patcher = patch.object(decision_log, "LOG_FILE", str(self.path))
        self.patcher.start()

    def tearDown(self):
        self.patcher.stop()
        self.tmp.cleanup()

    def app_for(self, prefix):
        at = AppTest.from_file("app.py", default_timeout=60).run()
        at.date_input[0].set_value(datetime.date(2020, 10, 16)).run()
        option = next(o for o in at.selectbox[0].options if prefix in o)
        at.selectbox[0].select(option).run()
        self.assertFalse(at.exception)
        return at

    def decision_radio(self, at):
        return next(r for r in at.radio if r.label == "Decision")

    def save_button(self, at):
        return next(b for b in at.button if b.label == "Save decision")

    def test_app_runs_without_exception(self):
        at = self.app_for("560cb066")
        self.assertIsNone(self.decision_radio(at).value)  # no preselected answer
        self.assertFalse(self.path.exists())

    def test_saving_a_decision_writes_a_row(self):
        at = self.app_for("560cb066")
        self.decision_radio(at).set_value(decision_log.DECISIONS[0])
        self.save_button(at).click().run()
        self.assertFalse(at.exception)
        rows = decision_log.load_decisions(DATE)
        self.assertEqual(len(rows), 1)
        self.assertTrue(rows[0]["player"].startswith(LOOK))
        self.assertEqual((rows[0]["system_status"], rows[0]["decision"]), ("Look closer", decision_log.DECISIONS[0]))
        self.assertTrue(any(s.value == "Decision saved." for s in at.success))

    def test_save_without_choice_writes_nothing(self):
        at = self.app_for("560cb066")
        self.save_button(at).click().run()
        self.assertFalse(at.exception)
        self.assertTrue(any("Choose a decision" in e.value for e in at.error))
        self.assertFalse(self.path.exists())


class V3PrepareTests(unittest.TestCase):
    def test_dates_exclude_every_used_date(self):
        result = ev.select_v3_dates()
        dates = result["selected_dates"]
        self.assertEqual(len(dates), 6)
        self.assertEqual(len(set(dates)), 6)
        self.assertEqual(dates, sorted(dates))
        self.assertEqual([d[:4] for d in dates], ["2020"] * 3 + ["2021"] * 3)
        used = set(ev._read_dates(ev.DATES_FILE)) | set(ev._read_dates(ev.TIMING_DATES_FILE))
        used |= set(ev._read_dates("dates.txt"))  # development/demo dates
        self.assertTrue(used <= set(result["excluded_dates"]))
        self.assertFalse(set(dates) & used)
        self.assertEqual(ev.select_v3_dates(), result)  # reproducible
        self.assertEqual(result["seed"], 20261205)

    def test_exclusion_list_is_honoured(self):
        first = ev.select_v3_dates()["selected_dates"]
        with tempfile.TemporaryDirectory() as tmp:
            extra = Path(tmp) / "more.txt"
            extra.write_text("\n".join(first) + "\n")
            again = ev.select_v3_dates(exclude_files=(ev.DATES_FILE, ev.TIMING_DATES_FILE, extra))
        self.assertFalse(set(again["selected_dates"]) & set(first))

    def test_prepare_v3_writes_both_arms(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            result = ev.run_prepare_v3(base)
            out = base / "v3"
            ids = [c["case_id"] for c in ev._read_sample(out)]
            self.assertEqual(len(ids), len(result["sample"]))
            self.assertLessEqual(len(ids), 30)
            self.assertEqual({c["date"] for c in result["sample"]} - set(result["dates"]), set())
            for cid in ids:
                packet = json.loads((out / "packets" / f"{cid}.json").read_text())
                self.assertEqual(packet["format_version"], 2)
                system = (out / "prompts/system" / f"{cid}.txt").read_text()
                self.assertIn("## Recent context (v3)", system)
                baseline = (out / "prompts/baseline" / f"{cid}.txt").read_text().lower()
                for term in ("look closer", "needs more info", "recent_context", "baseline"):
                    self.assertNotIn(term, baseline)
            for sub in ("responses/system", "responses/baseline"):
                self.assertEqual(list((out / sub).iterdir()), [])
            log = (out / "RUN_LOG.md").read_text()
            self.assertIn("v3 (final)", log)
            self.assertIn(f"`{out.as_posix()}/responses/system/<case_id>.json`", log)
            self.assertIn("Seed: 20261205", log)
            self.assertIn("BRIEF_RULES.md sha256", log)
            self.assertEqual(json.loads((out / "v3_dates.json").read_text())["selected_dates"], result["dates"])
            (out / "responses/system" / f"{ids[0]}.json").write_text("{}")
            with self.assertRaises(SystemExit):
                ev.run_prepare_v3(base)


if __name__ == "__main__":
    unittest.main()
