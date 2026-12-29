import tempfile
import unittest
from pathlib import Path

from tools.check_docs import check, REQUIRED, START


class WikiTest(unittest.TestCase):
    def run_check(self, extra='', missing=None):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'docs').mkdir()
            files = (REQUIRED | {'src/a.py'}) - {missing}
            for page in files & REQUIRED:
                (root / page).write_text('# First step')
            (root / START).write_text('[a](entities.md#first-step) [b](symptoms.md) [c](maintenance.md)\n' + extra)
            return check(root, files)

    def test_links(self):
        self.assertEqual(self.run_check('[src](../src/) [x](https://example.org)\n```sh\n[x](bad)\n```'), [])

    def test_bad_refs(self):
        errors = self.run_check('[x](../missing) [y](entities.md#wrong)', 'AGENTS.md')
        self.assertEqual(len(errors), 3)

    def test_orphan_cycle(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / 'docs').mkdir()
            (Path(tmp) / START).touch()
            (Path(tmp) / 'docs/lost.md').write_text('[self](lost.md)')
            self.assertIn('unreachable: docs/lost.md', check(Path(tmp), {START, 'docs/lost.md'}))
