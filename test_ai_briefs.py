"""Grounding and manual-display tests. No real demo briefs are authored here."""
import copy
import datetime
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

import ai_briefs
import generate_briefs


def fixture_output(packet):
    """Synthetic test-only JSON; never written to repository demo folders."""
    if packet['status'] == 'Needs more info':
        key = 'current_wellness_missing'
        condition = packet['evidence'][key]['condition']
        return {'status': packet['status'],
                'brief': condition + ' A wellness interpretation cannot be supported for this date. Confirm the current responses before interpreting this pattern.',
                'evidence_used': [key], 'source_ids': [], 'abstained': True,
                'abstention_reason': condition}
    return {'status': packet['status'],
            'brief': "Today's readiness, fatigue/freshness and sleep-quality responses are below their personal baselines. These supported comparisons warrant staff review.",
            'evidence_used': packet['trigger_evidence'], 'source_ids': [],
            'abstained': False, 'abstention_reason': None}


class ValidationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.look = ai_briefs.build_packet('TeamA-560cb066', '2020-10-16')
        cls.info = ai_briefs.build_packet('TeamA-bcc03f81', '2020-10-16')
        cls.routine = ai_briefs.build_packet('TeamA-b58af410', '2020-10-16')

    def accepted(self, output, packet=None):
        return ai_briefs.validate_output(json.dumps(output), packet or self.look)

    def rejected(self, output, packet=None):
        with self.assertRaises(ai_briefs.GroundingError):
            self.accepted(output, packet)

    def test_valid_structured_look_closer(self):
        output = fixture_output(self.look)
        self.assertEqual(self.accepted(output), output)

    def test_needs_more_info_explicit_abstention(self):
        output = fixture_output(self.info)
        self.assertEqual(self.accepted(output, self.info), output)
        for replacement in [{'abstained': False}, {'abstention_reason': None},
                            {'abstention_reason': 'Something is missing.'},
                            {'brief': 'No review is needed.'}]:
            self.rejected(dict(output, **replacement), self.info)

    def test_mismatch_unknown_evidence_and_unknown_source(self):
        output = fixture_output(self.look)
        for replacement in [{'status': 'Needs more info'}, {'evidence_used': ['imaginary_metric']},
                            {'source_ids': ['S99']}, {'source_ids': ['S1']}]:
            self.rejected(dict(output, **replacement))

    def test_schema_malformed_duplicate_keys_and_nonfinite(self):
        output = fixture_output(self.look)
        for raw in ['{bad json', '[]', '```json\n{}\n```',
                    '{"status":"Look closer","status":"Routine"}',
                    '{"brief":NaN}']:
            with self.assertRaises(ai_briefs.GroundingError):
                ai_briefs.validate_output(raw, self.look)
        for key in output:
            missing = dict(output)
            del missing[key]
            self.rejected(missing)
        self.rejected(dict(output, extra='invented'))
        self.rejected(dict(output, abstained=0))
        self.rejected(dict(output, brief='word ' * 91))

    def test_prohibited_prediction_diagnosis_causality_and_decisions(self):
        output = fixture_output(self.look)
        claims = ['This athlete will get injured.', 'The athlete has a concussion.',
                  'Poor sleep caused fatigue.', 'Poor sleep drove lower readiness.',
                  'The athlete should rest.', 'Reduce training for this athlete.',
                  'The athlete should play tomorrow.', 'Take ibuprofen.',
                  'Ice the knee.', 'Give the athlete a rest day.',
                  'The athlete is healthy and safe.', 'This is a validated clinical threshold.']
        for claim in claims:
            with self.subTest(claim=claim):
                self.rejected(dict(output, brief=output['brief'] + ' ' + claim))

    def test_supported_numbers_only_from_used_evidence(self):
        output = fixture_output(self.look)
        self.accepted(dict(output, brief=output['brief'] + ' Readiness is 4 against a baseline of 6.75.'))
        for statement in [' Readiness is 99.1234.', ' Readiness dropped fifty percent.',
                          ' Readiness is 44%.']:
            self.rejected(dict(output, brief=output['brief'] + statement))

    def test_citations_match_retrieved_approved_evidence(self):
        output = fixture_output(self.look)
        statement = ' SoccerMon wellness responses are self-reported and intended for daily collection [S2].'
        self.accepted(dict(output, brief=output['brief'] + statement, source_ids=['S2']))
        self.rejected(dict(output, brief=output['brief'] + statement))
        self.rejected(dict(output, source_ids=['S2']))
        self.rejected(dict(output, brief=output['brief'] + ' Research establishes this pattern.'))

    def test_negative_disclaimer_is_not_prediction(self):
        output = fixture_output(self.look)
        self.accepted(dict(output, brief=output['brief'] + ' These signals do not estimate injury risk.'))

    def test_missing_triggers_or_false_abstention_rejected(self):
        output = fixture_output(self.look)
        self.rejected(dict(output, evidence_used=['readiness']))
        self.rejected(dict(output, abstained=True))
        self.rejected(dict(output, abstention_reason='Missing survey'))
        self.rejected(dict(output, brief='This case warrants staff review.'))

    def test_routine_never_authored_or_sent_to_network(self):
        with patch('urllib.request.urlopen') as network:
            self.assertIsNone(ai_briefs.load_saved(self.routine))
            self.rejected(dict(fixture_output(self.look), status='Routine'), self.routine)
            network.assert_not_called()
        self.assertEqual(self.routine['sources'], [])

    def test_active_demo_packets_are_current_without_placeholder(self):
        for date, prefix in [('2020-10-16', '560cb066'), ('2020-10-16', 'bcc03f81'),
                             ('2020-10-16', 'b58af410'), ('2020-06-22', '4051bba7')]:
            path = next(Path('packets').glob(f'{date}_TeamA-{prefix}*.json'))
            saved = json.loads(path.read_text())
            self.assertEqual(saved, ai_briefs.build_packet(saved['player'], date))
            self.assertNotIn('S1', json.dumps(saved))
            self.assertNotIn('placeholder', json.dumps(saved).lower())


class ManualDisplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.temp.name)
        cls.raw = cls.root / 'raw'
        cls.raw.mkdir()
        cls.packets = cls.root / 'packets'
        cls.briefs = cls.root / 'briefs'
        for prefix in ['560cb066', 'bcc03f81']:
            generate_briefs.prepare(date='2020-10-16', player='TeamA-' + prefix, packets_dir=cls.packets)
        for path in cls.packets.glob('*.json'):
            packet = json.loads(path.read_text())
            output = fixture_output(packet)
            if packet['status'] == 'Look closer':
                output['brief'] += ' SoccerMon wellness responses are self-reported and intended for daily collection [S2].'
                output['source_ids'] = ['S2']
            (cls.raw / path.name).write_text(json.dumps(output))
        result = generate_briefs.ingest(cls.raw, cls.briefs, cls.packets)
        assert result == {'saved': 2, 'invalid': 0, 'skipped': 0}
        cls.real_load = staticmethod(ai_briefs.load_saved)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def app_for(self, prefix):
        at = AppTest.from_file('app.py', default_timeout=30).run()
        at.date_input[0].set_value(datetime.date(2020, 10, 16)).run()
        option = next(option for option in at.selectbox[0].options if prefix in option)
        at.selectbox[0].select(option).run()
        self.assertFalse(at.exception)
        return at

    def test_validated_look_closer_and_abstention_display(self):
        with patch.object(ai_briefs, 'load_saved', side_effect=lambda packet: self.real_load(packet, self.briefs)):
            look = self.app_for('560cb066')
            self.assertTrue(any('below their personal baselines' in node.value for node in look.text))
            self.assertTrue(any('Authored with Claude from the verified packet only' in node.value for node in look.caption))
            self.assertTrue(any('External supporting evidence' in node.value for node in look.markdown))
            self.assertTrue(any('[S2]' in node.value and 'Midoglu' in node.value for node in look.markdown))
            info = self.app_for('bcc03f81')
            self.assertTrue(any('cannot be supported' in node.value for node in info.text))
            self.assertTrue(any('Explicit abstention: Yes' in node.value for node in info.caption))
            self.assertTrue(any('interpretation withheld' in node.value for node in info.markdown))

    def test_absent_and_invalid_output_never_displays(self):
        with patch.object(ai_briefs, 'load_saved', return_value=None):
            at = self.app_for('560cb066')
            self.assertTrue(any('No validated AI brief is available for this case.' == n.value for n in at.info))
            self.assertEqual(len(at.text), 0)
        with patch.object(ai_briefs, 'load_saved', return_value={'output': None, 'error': ai_briefs.FAILED_GROUNDING}):
            at = self.app_for('560cb066')
            self.assertTrue(any(ai_briefs.FAILED_GROUNDING == n.value for n in at.info))
            self.assertEqual(len(at.text), 0)

    def test_routine_detail_does_not_request_brief(self):
        at = self.app_for('b58af410')
        with patch.object(ai_briefs, 'load_saved') as loader:
            at.run()
            self.assertFalse(at.exception)
            loader.assert_not_called()
        self.assertFalse(any('AI-generated brief' in n.value for n in at.markdown))


if __name__ == '__main__':
    unittest.main()
