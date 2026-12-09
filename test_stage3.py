"""Curated-source retrieval regressions; no placeholder evidence."""
import json
from pathlib import Path
import unittest
from unittest.mock import patch, mock_open

import tools


class SourceTests(unittest.TestCase):
    def test_real_traceable_library(self):
        library = json.loads(Path('sources/library.json').read_text())
        self.assertEqual(len(library), 1)
        source = library[0]
        self.assertEqual(source['id'], 'S2')
        self.assertTrue(source['approved'])
        self.assertEqual(source['doi'], '10.1038/s41597-024-03386-x')
        for key in ['title', 'authors', 'year', 'citation', 'url', 'local_file', 'locator', 'limitations']:
            self.assertTrue(source[key])
        self.assertTrue(Path(source['local_file']).exists())
        self.assertNotIn('placeholder', str(library).lower())

    def test_search_preserves_citation_metadata(self):
        match = tools.search_sources('subjective wellness')
        self.assertEqual(match[0]['id'], 'S2')
        self.assertTrue(match[0]['approved'])
        self.assertTrue(match[0]['url'].startswith('https://'))
        self.assertIn('does not validate', match[0]['limitations'].lower())

    def test_empty_no_match_and_limits(self):
        for query in ['', '   ', 'xyz_nonexistent_query_98765']:
            self.assertEqual(tools.search_sources(query), [])
        self.assertEqual(tools.search_sources('wellness', k=0), [])
        self.assertLessEqual(len(tools.search_sources('wellness', k=1)), 1)

    def test_placeholder_and_unapproved_entries_never_retrieved(self):
        entries = [{'id': 'S1', 'approved': True, 'url': 'https://example.com', 'summary': 'wellness'},
                   {'id': 'S9', 'approved': False, 'url': 'https://example.com', 'summary': 'wellness'}]
        with patch('builtins.open', mock_open(read_data=json.dumps(entries))):
            self.assertEqual(tools.search_sources('wellness'), [])


if __name__ == '__main__':
    unittest.main()
