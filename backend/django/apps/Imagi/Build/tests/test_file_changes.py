"""
What a run changed in each file, kept for the reply's "what changed" list
(file_changes).
"""

import os
import tempfile
from types import SimpleNamespace

from django.test import SimpleTestCase

from apps.Imagi.Build.services import file_changes
from apps.Imagi.Build.services.base_agent import build_message_metadata


class FileChangesTests(SimpleTestCase):
    def setUp(self):
        self._dir = tempfile.TemporaryDirectory()
        self.root = self._dir.name
        self.context = SimpleNamespace(
            effective_project_path=self.root, project_path=self.root, file_baselines={},
        )

    def tearDown(self):
        self._dir.cleanup()

    def write(self, path, text):
        full = os.path.join(self.root, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, 'w', encoding='utf-8') as handle:
            handle.write(text)

    def remember(self, path):
        file_changes.remember_baseline(self.context, self.root, path)

    def test_an_updated_file_carries_its_diff_and_counts(self):
        self.write('src/views/HomeView.tsx', 'one\ntwo\nthree\n')
        self.remember('src/views/HomeView.tsx')
        self.write('src/views/HomeView.tsx', 'one\nTWO\nthree\nfour\n')
        # A second write keeps the first before-copy.
        self.remember('src/views/HomeView.tsx')

        [change] = file_changes.summarize(self.context)
        self.assertEqual(change['path'], 'src/views/HomeView.tsx')
        self.assertEqual(change['change'], 'updated')
        self.assertEqual((change['added'], change['removed']), (2, 1))
        self.assertIn('-two', change['diff'])
        self.assertIn('+TWO', change['diff'])
        self.assertNotIn('+++', change['diff'])
        self.assertFalse(change['truncated'])

    def test_added_and_removed_files(self):
        self.remember('src/new.ts')
        self.write('src/new.ts', 'hello\n')
        self.write('src/old.ts', 'bye\n')
        self.remember('src/old.ts')
        os.remove(os.path.join(self.root, 'src/old.ts'))

        changes = {c['path']: c for c in file_changes.summarize(self.context)}
        self.assertEqual(changes['src/new.ts']['change'], 'added')
        self.assertEqual(changes['src/new.ts']['added'], 1)
        self.assertEqual(changes['src/old.ts']['change'], 'removed')
        self.assertEqual(changes['src/old.ts']['removed'], 1)

    def test_a_file_put_back_as_it_was_is_left_out(self):
        self.write('a.txt', 'same\n')
        self.remember('a.txt')
        self.write('a.txt', 'changed\n')
        self.write('a.txt', 'same\n')
        self.assertEqual(file_changes.summarize(self.context), [])

    def test_a_long_diff_is_cut_short_but_still_listed(self):
        self.remember('big.txt')
        self.write('big.txt', ''.join(f'line {i}\n' for i in range(2000)))
        [change] = file_changes.summarize(self.context)
        self.assertTrue(change['truncated'])
        self.assertEqual(change['added'], 2000)
        self.assertLessEqual(len(change['diff'].splitlines()), file_changes.MAX_DIFF_LINES)

    def test_paths_outside_the_project_are_never_read(self):
        outside = tempfile.NamedTemporaryFile('w', delete=False)
        outside.write('secret\n')
        outside.close()
        try:
            self.remember(os.path.relpath(outside.name, self.root))
            self.assertEqual(self.context.file_baselines, {})
        finally:
            os.remove(outside.name)

    def test_a_migration_check_backend_wrote_counts_as_new(self):
        file_changes.remember_new(self.context, 'backend/django/app/migrations/0002_x.py')
        self.write('backend/django/app/migrations/0002_x.py', 'ops = []\n')
        [change] = file_changes.summarize(self.context)
        self.assertEqual(change['change'], 'added')

    def test_metadata_carries_the_changes(self):
        metadata = build_message_metadata(file_changes=[{'path': 'a', 'change': 'added'}])
        self.assertEqual(metadata, {'file_changes': [{'path': 'a', 'change': 'added'}]})
        self.assertIsNone(build_message_metadata(file_changes=[]))
