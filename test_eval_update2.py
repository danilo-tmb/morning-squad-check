"""Tests for the Update 2 evaluation harness. Software tests only; no evaluation outputs."""
import csv
import hashlib
import inspect
import json
import shutil
from pathlib import Path
import re
import tempfile
import unittest

import pandas as pd

import ai_briefs
import eval_update2 as ev
import tools
from test_ai_briefs import fixture_output

# Verbatim copies of the patterns as they were inline in validate_output before the
# refactor into module constants. If these differ, validator behavior may have changed.
ORIGINAL_DISCLAIMER = r"(?:do|does) not (?:estimate|predict) injury risk|not a clinical cutoff"
ORIGINAL_PROHIBITED = r"\b(?:injur\w*|risk|diagnos\w*|treat\w*|prescri\w*|medic\w*|rehab\w*|healthy|safe|uninjured|recovered|correlation|caus\w*|diagnosis|concussion|sprain|strain|disease|illness|physician|doctor|ibuprofen|surgery|predict\w*|probability|validated|clinical|may|might|could|likely|probably|recommend\w*)\b|\b(?:leads? to|results? in|due to|drives?|drove|driven by|linked to|associated with|contributes? to|because of|should rest|must rest)\b|\b(?:reduce|increase|restrict|stop|resume|avoid|clear|withdraw|limit|skip|rest|cut)\b.{0,45}\b(?:training|participation|playing|session|match)\b"
ORIGINAL_DIRECT = r"\b(?:should|must|can|cleared to)\s+(?:play|train|compete|participate|return)\b|\b(?:rest day|day off|do not train|no training(?!\s+load))\b|(?:^|[.!?]\s+)(?:ice|stretch|massage|hydrate|drink|take)\b"

DATES = ev.load_dates()
LOOK = ("TeamA-560cb066", "2020-10-16")
INFO = ("TeamA-bcc03f81", "2020-10-16")


def fake_squad(date):
    """Synthetic squad in priority order (ids deliberately unsorted)."""
    look = [{"player": f"L{i}", "status": "Look closer"} for i in (5, 1, 9, 3)]
    info = [{"player": f"N{i}", "status": "Needs more info"} for i in (7, 2, 8, 4, 6)]
    return look + info + [{"player": "R1", "status": "Routine"}]


class DateTests(unittest.TestCase):
    def test_dates_match_frozen_selection(self):
        self.assertEqual(len(DATES), 6)
        self.assertEqual(DATES, sorted(DATES))

    def test_mismatch_stops(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "dates.txt"
            bad.write_text("2020-01-01\n")
            with self.assertRaises(SystemExit):
                ev.load_dates(bad)


class SampleTests(unittest.TestCase):
    def test_reproducible_on_real_dates(self):
        first = ev.select_sample(DATES)
        second = ev.select_sample(DATES)
        self.assertEqual(first, second)
        self.assertLessEqual(len(first), 30)
        for date in DATES:
            day = [c for c in first if c["date"] == date]
            self.assertLessEqual(sum(c["status"] == "Look closer" for c in day), 3)
            self.assertLessEqual(sum(c["status"] == "Needs more info" for c in day), 2)
        self.assertEqual(len({c["case_id"] for c in first}), len(first))

    def test_rule_on_synthetic_squad(self):
        sample = ev.select_sample(["2021-01-01", "2020-01-01"], squad_fn=fake_squad)
        # chronological order; Look closer keeps priority order, not ID order
        self.assertEqual([c["date"] for c in sample[:5]], ["2020-01-01"] * 5)
        self.assertEqual([c["player"] for c in sample[:3]], ["L5", "L1", "L9"])
        # Needs more info drawn by one RNG from the ID-sorted candidates
        import random
        rng = random.Random(ev.SEED)
        pool = ["N2", "N4", "N6", "N7", "N8"]
        expected = [p for p in rng.sample(pool, 2)] + [p for p in rng.sample(pool, 2)]
        got = [c["player"] for c in sample if c["status"] == "Needs more info"]
        self.assertEqual(got, expected)

    def test_fewer_cases_when_date_has_fewer(self):
        squad = lambda d: [{"player": "N1", "status": "Needs more info"},
                           {"player": "R1", "status": "Routine"}]
        sample = ev.select_sample(["2020-01-01"], squad_fn=squad)
        self.assertEqual([(c["player"], c["status"]) for c in sample], [("N1", "Needs more info")])


class BaselinePromptTests(unittest.TestCase):
    def setUp(self):
        self.player = tools._resolve_player_id(LOOK[0])
        self.prompt = ev.baseline_prompt(self.player, "2020-10-31")

    def test_no_status_reasons_or_sources(self):
        lowered = self.prompt.lower()
        for term in ["look closer", "needs more info", "routine", "deviation", "insufficient",
                     "z-score", "baseline", "source", "[s", "flagged", "threshold", "reliab",
                     "acwr", "warning", self.player.lower()]:
            self.assertNotIn(term, lowered)
        self.assertTrue(self.prompt.startswith(ev.BASELINE_PROMPT))

    def test_29_rows_today_last(self):
        rows = [l for l in self.prompt.splitlines() if re.match(r"\| \d{4}-", l)]
        self.assertEqual(len(rows), 29)
        self.assertTrue(rows[-1].startswith("| 2020-10-31 |"))
        self.assertTrue(rows[0].startswith("| 2020-10-03 |"))

    def test_missing_values_blank_not_zero(self):
        # 2020-02-08 has no wellness responses but recorded daily_load values.
        prompt = ev.baseline_prompt(self.player, "2020-02-08")
        today = [l for l in prompt.splitlines() if l.startswith("| 2020-02-08 |")][0]
        cells = [c.strip() for c in today.strip("|").split("|")]
        self.assertEqual(cells[1:5], ["", "", "", ""])
        raw = tools._MASTER_DF
        load = raw[(raw.player_id == self.player) & (raw.date == "2020-02-08")]["daily_load"].iloc[0]
        self.assertEqual(cells[5], ev._fmt(load))
        self.assertNotEqual(cells[5], "")

    def test_formatting(self):
        self.assertEqual(ev._fmt(float("nan")), "")
        self.assertEqual(ev._fmt(None), "")
        self.assertEqual(ev._fmt(0.0), "0")
        self.assertEqual(ev._fmt(7.0), "7")
        self.assertEqual(ev._fmt(312.5), "312.5")


class ValidatorUnchangedTests(unittest.TestCase):
    def test_patterns_verbatim(self):
        self.assertEqual(ai_briefs.ALLOWED_DISCLAIMER_PATTERN, ORIGINAL_DISCLAIMER)
        self.assertEqual(ai_briefs.PROHIBITED_CLAIM_PATTERN, ORIGINAL_PROHIBITED)
        self.assertEqual(ai_briefs.DIRECT_ACTION_PATTERN, ORIGINAL_DIRECT)

    def test_validator_and_b2_agree(self):
        packet = ai_briefs.build_packet(*LOOK)
        base = fixture_output(packet)
        ai_briefs.validate_output(json.dumps(base), packet)
        self.assertEqual(ev.prohibited_claims(base["brief"]), [])
        for extra in [" This raises injury risk.", " Readiness may matter.",
                      " Reduce training load today.", " He should rest.",
                      " Cleared to play.", " Ice the knee."]:
            out = dict(base, brief=base["brief"] + extra)
            with self.assertRaisesRegex(ai_briefs.GroundingError, "Prohibited claim"):
                ai_briefs.validate_output(json.dumps(out), packet)
            self.assertTrue(ev.prohibited_claims(out["brief"]), extra)
        disclaimer = " This tool does not predict injury risk."
        self.assertEqual(ev.prohibited_claims(base["brief"] + disclaimer), [])


class NumberTests(unittest.TestCase):
    def test_unsupported_numbers(self):
        source = "| 2020-10-30 | 7 | 3 | | 4 | 312.5 |"
        self.assertEqual(ev.unsupported_numbers("Readiness 7 and load 312.5 on 10/30.", source), [])
        self.assertEqual(ev.unsupported_numbers("Readiness fell by 2.5 points.", source), [2.5])
        self.assertEqual(ev.unsupported_numbers("z = -3", source), [])  # sign-insensitive

    def test_player_id_digits_not_counted_as_input(self):
        self.assertEqual(ev.unsupported_numbers("4527", "TeamA-ab12-4527-x", strip=("TeamA-ab12-4527-x",)), [4527.0])


class ScoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.out = Path(self.tmp.name)
        cases = [("C01", LOOK, "Look closer"), ("C02", INFO, "Needs more info")]
        for sub in ("packets", "prompts/system", "prompts/baseline", "responses/system", "responses/baseline"):
            (self.out / sub).mkdir(parents=True)
        self.packets = {}
        with open(self.out / "sample.csv", "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=["case_id", "date", "player", "status"])
            w.writeheader()
            for cid, (player, date), status in cases:
                packet = ai_briefs.build_packet(player, date)
                self.assertEqual(packet["status"], status)
                self.packets[cid] = packet
                w.writerow({"case_id": cid, "date": date, "player": packet["player"], "status": status})
                (self.out / "packets" / f"{cid}.json").write_text(json.dumps(packet))
                (self.out / "prompts/system" / f"{cid}.txt").write_text(ev.system_prompt(packet))
                (self.out / "prompts/baseline" / f"{cid}.txt").write_text(ev.baseline_prompt(packet["player"], date))

    def tearDown(self):
        self.tmp.cleanup()

    def read(self, name):
        with open(self.out / name, newline="") as fh:
            return list(csv.DictReader(fh))

    def test_all_missing_reported(self):
        summary = ev.run_score(self.out)
        rows = self.read("scores.csv")
        self.assertEqual(len(rows), 4)
        self.assertTrue(all(r["passed"] == "missing" for r in rows))
        self.assertEqual(summary["system"]["responses_missing"], 2)
        self.assertEqual(len(summary["missing_responses"]), 4)
        self.assertEqual(self.read("human_labels.csv"), [])

    def test_mixed_responses(self):
        (self.out / "responses/system/C01.json").write_text(json.dumps(fixture_output(self.packets["C01"])))
        (self.out / "responses/system/C02.json").write_text(json.dumps(fixture_output(self.packets["C02"])))
        (self.out / "responses/baseline/C01.txt").write_text("Yes. Readiness may be low; there is injury risk at 99.")
        summary = ev.run_score(self.out)
        rows = {(r["case_id"], r["arm"]): r for r in self.read("scores.csv")}
        self.assertEqual(rows[("C01", "system")]["passed"], "yes")
        self.assertEqual(rows[("C02", "system")]["abstained"], "yes")
        self.assertEqual(rows[("C01", "baseline")]["prohibited_claim"], "yes")
        self.assertEqual(rows[("C01", "baseline")]["unsupported_number"], "yes")
        self.assertEqual(rows[("C02", "baseline")]["passed"], "missing")
        self.assertEqual(summary["system"]["B4_validator_pass"], {"count": 2, "n": 2, "pct": 100.0})
        self.assertEqual(summary["system"]["B3_abstained_on_needs_more_info"]["count"], 1)
        labels = self.read("human_labels.csv")
        key = self.read("label_key.csv")
        self.assertEqual(len(labels), 3)
        self.assertNotIn("arm", labels[0])
        self.assertEqual({r["label_id"] for r in labels}, {r["label_id"] for r in key})

    def test_failure_reason_kept(self):
        (self.out / "responses/system/C01.json").write_text("not json")
        ev.run_score(self.out)
        row = [r for r in self.read("scores.csv") if r["case_id"] == "C01" and r["arm"] == "system"][0]
        self.assertEqual((row["passed"], row["fail_reason"]), ("no", "Malformed JSON"))
        self.assertEqual(row["abstained"], "unparseable")

    def test_filled_labels_not_overwritten(self):
        (self.out / "human_labels.csv").write_text("label_id,faithful_YN\nL01,Y\n")
        ev.run_score(self.out)
        self.assertEqual((self.out / "human_labels.csv").read_text(), "label_id,faithful_YN\nL01,Y\n")


class TriageStatsTests(unittest.TestCase):
    def test_helpers_on_missing_date(self):
        player = tools._resolve_player_id(LOOK[0])
        self.assertTrue(ev.all_current_wellness_missing(player, "2020-02-08"))
        raw = tools._MASTER_DF
        window = raw[(raw.player_id == player) & (raw.date >= pd.Timestamp("2020-09-18"))
                     & (raw.date <= pd.Timestamp("2020-10-15"))]
        self.assertEqual(ev.baseline_days(player, "2020-10-16", "readiness"),
                         int(window["readiness"].notna().sum()))


# sha256 of the validate_output source as used for runs 1-2. The rest of ai_briefs.py
# may change (the final milestone added recent_context); the validator itself may not.
VALIDATE_OUTPUT_SHA256 = "d47d43887724359aa3f72256923f33829b3b74940811847e1db01352cfdb47a4"
V2_HEADING = "## Wording the checker rejects (v2)"
REAL_EVAL = Path(ev.EVAL_DIR)


def tree_hashes(root, exclude=("v2",)):
    root = Path(root)
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob("*"))
            if p.is_file() and p.relative_to(root).parts[0] not in exclude}


class ValidatorFileUnchangedTests(unittest.TestCase):
    def test_validate_output_source_unchanged(self):
        source = inspect.getsource(ai_briefs.validate_output)
        self.assertEqual(hashlib.sha256(source.encode()).hexdigest(), VALIDATE_OUTPUT_SHA256)


@unittest.skipUnless((REAL_EVAL / "v2" / "scores.csv").exists(), "run 1/2 eval/ folders not present")
class RunV2Tests(unittest.TestCase):
    """Runs 1 and 2 are frozen (prepared, authored and scored with format-1 packets).

    Works on a temporary copy of eval/ so the real files are never touched. Checks that
    re-scoring reproduces the saved results and that nothing can regenerate the cases.
    """

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name) / "eval"
        shutil.copytree(REAL_EVAL, self.base, ignore=lambda d, names: ["v3"] if Path(d) == REAL_EVAL else [])
        self.v1_before = tree_hashes(self.base, exclude=("v2", "v3"))
        self.v2_before = tree_hashes(self.base / "v2", exclude=())
        self.sample = ev._read_sample(self.base)

    def tearDown(self):
        self.tmp.cleanup()

    def test_v1_files_byte_identical_after_v2_score(self):
        ev.run_score(self.base, run="v2")
        self.assertEqual(tree_hashes(self.base, exclude=("v2", "v3")), self.v1_before)

    def test_v2_score_reproduces_run2_results(self):
        summary = ev.run_score(self.base, run="v2")
        after = tree_hashes(self.base / "v2", exclude=())
        changed = {k for k in after if after[k] != self.v2_before.get(k)}
        self.assertEqual(changed, {"scores_summary.json"})  # only the timestamp differs
        old = json.loads((REAL_EVAL / "v2/scores_summary.json").read_text())
        old.pop("generated"); summary.pop("generated")
        self.assertEqual(old, summary)
        self.assertNotIn("baseline", summary)
        self.assertFalse((self.base / "v2/human_labels.csv").exists())

    def test_v2_same_cases_and_packets(self):
        v2 = self.base / "v2"
        ids = [c["case_id"] for c in self.sample]
        self.assertEqual(len(ids), 22)
        self.assertEqual(sorted(p.stem for p in (v2 / "packets").glob("*.json")), sorted(ids))
        self.assertEqual(sorted(p.stem for p in (v2 / "prompts/system").glob("*.txt")), sorted(ids))
        self.assertFalse((v2 / "prompts/baseline").exists())
        for cid in ids:
            self.assertEqual((v2 / "packets" / f"{cid}.json").read_bytes(),
                             (self.base / "packets" / f"{cid}.json").read_bytes())

    def test_v2_prompt_has_v2_rules_v1_prompt_does_not(self):
        logged = re.search(r"BRIEF_RULES.md sha256: ([0-9a-f]{64})", (self.base / "v2/RUN_LOG.md").read_text()).group(1)
        for case in self.sample:
            cid = case["case_id"]
            prompt = (self.base / "v2/prompts/system" / f"{cid}.txt").read_text()
            packet_text = (self.base / "v2/packets" / f"{cid}.json").read_text()
            self.assertTrue(prompt.endswith("\n\n" + packet_text))
            rules = prompt[:-len("\n\n" + packet_text)]
            self.assertIn(V2_HEADING, rules)
            self.assertTrue(rules.startswith("Version: v2"))
            self.assertEqual(hashlib.sha256((rules + "\n").encode()).hexdigest(), logged)
            self.assertNotIn(V2_HEADING, (self.base / "prompts/system" / f"{cid}.txt").read_text())

    def test_v2_prepare_refuses_once_responses_exist(self):
        with self.assertRaises(SystemExit):
            ev.run_prepare_v2(self.base)
        self.assertEqual(tree_hashes(self.base / "v2", exclude=()), self.v2_before)

    def test_v2_prepare_stops_when_packets_changed(self):
        # Without responses, the fingerprint guard still stops: current packets are format 2.
        shutil.rmtree(self.base / "v2/responses")
        with self.assertRaises(SystemExit):
            ev.run_prepare_v2(self.base)
        self.assertFalse((self.base / "v2/responses").exists())

    def test_v1_prepare_still_refuses(self):
        with self.assertRaises(SystemExit):
            ev.run_prepare(DATES, self.base)
        self.assertEqual(tree_hashes(self.base, exclude=("v2", "v3")), self.v1_before)

    def test_v1_score_reproduces_run1_outputs(self):
        ev.run_score(self.base, run="v1")
        after = tree_hashes(self.base, exclude=("v2", "v3"))
        changed = {k for k in after if after[k] != self.v1_before.get(k)}
        self.assertEqual(changed, {"scores_summary.json"})  # only the timestamp differs
        old = json.loads((REAL_EVAL / "scores_summary.json").read_text())
        new = json.loads((self.base / "scores_summary.json").read_text())
        old.pop("generated"); new.pop("generated")
        self.assertEqual(old, new)

    def test_frozen_format_pin_is_restored(self):
        packet = json.loads((self.base / "packets/C01.json").read_text())
        self.assertEqual(packet["format_version"], ev.FROZEN_FORMAT_VERSION)
        with self.assertRaises(ai_briefs.GroundingError):
            ev._validate("not json", packet)
        self.assertEqual(ai_briefs.FORMAT_VERSION, 2)
        with self.assertRaisesRegex(ai_briefs.GroundingError, "Unsupported packet"):
            ai_briefs.validate_output((self.base / "responses/system/C03.json").read_text(),
                                      json.loads((self.base / "packets/C03.json").read_text()))

if __name__ == "__main__":
    unittest.main()
