"""Update 1 status, direction, adequacy and priority regressions."""
import copy
import unittest
from unittest.mock import patch

import tools
import triage


class StatusRulesTests(unittest.TestCase):
    def setUp(self):
        self.baseline = {
            metric: {"status": "ok", "value": 3.0, "average": 3.0,
                     "diff": 0.0, "std": 1.0, "n_days": 20}
            for metric in ["readiness", "soreness", "fatigue", "sleep", "daily_load"]
        }
        self.reliability = {"player": "athlete", "date": "2020-10-16",
                            "reliable": True, "nonzero_days": 20,
                            "window_days": 28, "zero_load_days_last_7": 0}
        self.trend = {"daily_load": [100.0] * 7}

    def result(self):
        with patch.object(tools, "baseline_compare", return_value=self.baseline), \
             patch.object(tools, "load_reliability", return_value=self.reliability), \
             patch.object(tools, "trend_7d", return_value=self.trend):
            return triage.triage("athlete", "2020-10-16")

    def test_adequate_no_trigger_is_routine(self):
        self.assertEqual(self.result()["status"], "Routine")

    def test_missing_or_insufficient_wellness_requires_info(self):
        for status in ["missing", "insufficient data"]:
            with self.subTest(status=status):
                self.baseline["readiness"]["status"] = status
                result = self.result()
                self.assertEqual(result["status"], "Needs more info")
                self.assertFalse(result["interpretations"]["readiness"]["adequate"])

    def test_adverse_direction_threshold_for_each_supported_metric(self):
        for metric in triage.METRICS_FOR_SCORE:
            with self.subTest(metric=metric):
                self.baseline[metric]["diff"] = -1.5
                result = self.result()
                self.assertEqual(result["status"], "Look closer")
                self.assertIn(f"{metric.upper()}_DEVIATION", result["reasons"])
                self.baseline[metric]["diff"] = 0.0

    def test_favorable_deviations_do_not_trigger(self):
        for metric in triage.METRICS_FOR_SCORE:
            self.baseline[metric]["diff"] = 5.0
        self.assertEqual(self.result()["status"], "Routine")
        self.assertEqual(self.result()["score"], 0.0)

    def test_load_and_unresolved_soreness_do_not_trigger(self):
        self.baseline["daily_load"]["diff"] = 10.0
        self.baseline["soreness"]["diff"] = -10.0
        self.assertEqual(self.result()["status"], "Routine")
        self.baseline["daily_load"]["diff"] = -10.0
        self.assertEqual(self.result()["status"], "Routine")

    def test_sparse_load_does_not_suppress_wellness(self):
        self.reliability.update(reliable=False, nonzero_days=9)
        self.baseline["fatigue"]["diff"] = -2.0
        result = self.result()
        self.assertEqual(result["status"], "Look closer")
        self.assertTrue(result["interpretations"]["fatigue"]["adequate"])
        self.assertFalse(result["interpretations"]["daily_load"]["adequate"])
        self.assertIn("LOAD_HISTORY_INSUFFICIENT", result["reasons"])
        self.assertTrue(result["warnings"])

    def test_sparse_load_alone_requires_info(self):
        self.reliability.update(reliable=False, nonzero_days=9)
        self.assertEqual(self.result()["status"], "Needs more info")

    def test_missing_load_alone_requires_info(self):
        self.trend["daily_load"][-1] = None
        self.assertEqual(self.result()["status"], "Needs more info")
        self.assertIn("LOAD_MISSING", self.result()["reasons"])

    def test_seven_zeros_alone_requires_context(self):
        self.reliability["zero_load_days_last_7"] = 7
        self.assertEqual(self.result()["status"], "Needs more info")
        self.assertIn("ZERO_LOAD_7D", self.result()["reasons"])

    def test_zero_context_does_not_suppress_wellness(self):
        self.reliability["zero_load_days_last_7"] = 7
        self.baseline["sleep"]["diff"] = -2.0
        result = self.result()
        self.assertEqual(result["status"], "Look closer")
        self.assertIn("ZERO_LOAD_7D", result["reasons"])
        self.assertIn("confirm participation/training context", result["warnings"][0])

    def test_missing_readiness_does_not_suppress_supported_sleep(self):
        self.baseline["readiness"]["status"] = "missing"
        self.baseline["sleep"]["diff"] = -2.0
        result = self.result()
        self.assertEqual(result["status"], "Look closer")
        self.assertIn("READINESS_MISSING", result["reasons"])

    def test_zero_variability_cannot_invent_a_z_score(self):
        self.baseline["readiness"]["std"] = 0.0
        self.assertEqual(self.result()["status"], "Routine")
        self.baseline["readiness"]["diff"] = -1.0
        result = self.result()
        self.assertEqual(result["status"], "Needs more info")
        self.assertIsNone(result["interpretations"]["readiness"]["signed_z"])

    def test_priority_budget_keeps_all_eight_statuses(self):
        players = [f"athlete-{index}" for index in range(8)]
        template = self.result()
        def mock_triage(player, date):
            result = copy.deepcopy(template)
            result.update(player=player, status="Look closer", score=float(player[-1]) + 2)
            return result
        with patch.object(tools, "_ALL_PLAYERS", players), \
             patch.object(triage, "triage", side_effect=mock_triage):
            squad = triage.squad_triage("2020-10-16")
        self.assertEqual(sum(p["flagged"] for p in squad), 5)
        self.assertEqual(sum(p["status"] == "Look closer" for p in squad), 8)
        self.assertEqual(squad[0]["player"], "athlete-7")


class DemoRegressionTests(unittest.TestCase):
    def test_planned_primary_and_backup(self):
        cases = [("TeamA-560cb066", "2020-10-16", "Look closer"),
                 ("TeamA-bcc03f81", "2020-10-16", "Needs more info"),
                 ("TeamA-b58af410", "2020-10-16", "Routine"),
                 ("TeamA-4051bba7", "2020-06-22", "Look closer"),
                 ("TeamA-74afe68c", "2020-03-21", "Needs more info")]
        for player, date, status in cases:
            with self.subTest(player=player, date=date):
                self.assertEqual(triage.triage(player, date)["status"], status)
        self.assertTrue(triage.squad_triage("2020-10-16")[0]["player"].startswith("TeamA-560cb066"))

    def test_five_demo_dates_expose_only_three_statuses(self):
        for date in ["2020-05-19", "2020-06-22", "2020-10-16", "2021-03-25", "2021-05-14"]:
            squad = triage.squad_triage(date)
            self.assertEqual(len(squad), 27)
            self.assertTrue({p["status"] for p in squad} <= {"Look closer", "Needs more info", "Routine"})
            self.assertLessEqual(sum(p["flagged"] for p in squad), 5)


if __name__ == "__main__":
    unittest.main()
