"""Manual preparation/ingestion regression tests; test responses stay temporary."""
import json
from pathlib import Path
import tempfile
import unittest

import ai_briefs
import generate_briefs


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.packets = self.root / 'packets'
        self.raw = self.root / 'briefs_raw'
        self.briefs = self.root / 'briefs'
        self.raw.mkdir()
        generate_briefs.prepare(date='2020-10-16', player='TeamA-560cb066', packets_dir=self.packets)
        self.path = next(self.packets.glob('*.json'))
        self.packet = json.loads(self.path.read_text())
        self.output = {'status': 'Look closer',
                      'brief': "Today's readiness, fatigue/freshness and sleep-quality responses are below their personal baselines. These supported comparisons warrant staff review.",
                      'evidence_used': self.packet['trigger_evidence'], 'source_ids': [],
                      'abstained': False, 'abstention_reason': None}

    def tearDown(self):
        self.temp.cleanup()

    def ingest(self):
        return generate_briefs.ingest(self.raw, self.briefs, self.packets)

    def test_dates_and_repeatable_selection(self):
        self.assertEqual(len(generate_briefs.load_dates()), 5)
        a = generate_briefs.get_selected_players('2020-10-16')
        self.assertEqual(a, generate_briefs.get_selected_players('2020-10-16'))

    def test_prepare_skip_and_explicit_refresh(self):
        self.path.write_text('{"sentinel": true}')
        result = generate_briefs.prepare(date='2020-10-16', player='TeamA-560cb066', packets_dir=self.packets)
        self.assertEqual(result['skipped'], 1)
        self.assertIn('sentinel', self.path.read_text())
        generate_briefs.prepare(date='2020-10-16', player='TeamA-560cb066', packets_dir=self.packets, overwrite=True)
        self.assertEqual(json.loads(self.path.read_text()), self.packet)

    def test_valid_ingestion_and_revalidation(self):
        (self.raw / self.path.name).write_text(json.dumps(self.output))
        self.assertEqual(self.ingest()['saved'], 1)
        self.assertEqual(ai_briefs.load_saved(self.packet, self.briefs)['output'], self.output)

    def test_invalid_json_and_status_never_saved(self):
        for content in ['{bad json', json.dumps(dict(self.output, status='Needs more info'))]:
            (self.raw / self.path.name).write_text(content)
            self.assertEqual(self.ingest()['invalid'], 1)
            self.assertFalse((self.briefs / self.path.name).exists())

    def test_stale_packet_and_saved_brief_are_withheld(self):
        (self.raw / self.path.name).write_text(json.dumps(self.output))
        self.ingest()
        envelope = json.loads((self.briefs / self.path.name).read_text())
        envelope['output']['brief'] = 'This athlete will get injured.'
        (self.briefs / self.path.name).write_text(json.dumps(envelope))
        self.assertEqual(ai_briefs.load_saved(self.packet, self.briefs)['error'], ai_briefs.FAILED_GROUNDING)
        stale = dict(self.packet, status='Routine')
        self.path.write_text(json.dumps(stale))
        self.assertEqual(self.ingest()['invalid'], 1)

    def test_routine_response_is_skipped(self):
        generate_briefs.prepare(date='2020-10-16', player='TeamA-b58af410', packets_dir=self.packets)
        routine = next(p for p in self.packets.glob('*.json') if 'b58af410' in p.name)
        (self.raw / routine.name).write_text('{}')
        self.assertEqual(self.ingest()['skipped'], 1)
        self.assertFalse((self.briefs / routine.name).exists())


if __name__ == '__main__':
    unittest.main()
