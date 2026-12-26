import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import obsidian_rm_note as notes


class NoteRemovalTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name).resolve()
        self.vault = root / "test vault"
        self.vault.mkdir()
        self.state = root / "state"
        stack = contextlib.ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(
            patch.dict(os.environ, HOME=str(root), XDG_STATE_HOME=str(self.state))
        )
        stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
        self.first = self.write_note("a.md", 1)
        self.second = self.write_note("nested/b.md", 2)
        self.third = self.write_note("z.md", 3)

    def write_note(self, name, number):
        path = self.vault / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(
            (
                "\ufeff---\r\ntype: note\r\ntitle: 'x---y'\r\nmeta:\r\n  number: 9\r\n"
                f"number:  {number}   # keep this\r\n---\r\nnumber: 2\r\n---\r\nТекст"
            ).encode()
        )
        path.chmod(0o640)
        return path

    def snapshot(self):
        return {p: p.read_bytes() for p in self.vault.rglob("*") if p.is_file()}

    def cli(self, *args):
        output = io.StringIO()
        argv = ["obsidian_rm_note.py", "--vault", str(self.vault), *args]
        with patch.object(sys, "argv", argv), contextlib.redirect_stdout(output):
            notes.main()
        return output.getvalue()

    def test_preview_by_default_is_read_only(self):
        before = self.snapshot()
        output = self.cli("1")
        self.assertIn("+++ /dev/null", output)
        self.assertIn("+++ nested/b.md", output)
        self.assertIn("+number:  1   # keep this", output)
        self.assertEqual(self.snapshot(), before)
        self.assertFalse(self.state.exists())

    def test_apply_and_rollback_preserve_format_and_mode(self):
        other = self.vault / "other.md"
        other.write_text("---\ntype: book\nnumber: 2\n---\n")
        before = self.snapshot()
        self.cli("1", "--apply")
        self.assertFalse(self.first.exists())
        self.assertEqual(
            self.second.read_bytes(),
            before[self.second].replace(b"  2   #", b"  1   #"),
        )
        self.assertEqual(self.second.stat().st_mode & 0o777, 0o640)
        self.assertEqual(other.read_bytes(), before[other])
        (journal,) = self.state.rglob("journal.json")
        self.assertEqual(len(json.loads(journal.read_bytes())["files"]), 3)
        self.assertEqual(journal.stat().st_mode & 0o777, 0o600)
        self.cli("--rollback", str(journal.parent))
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(self.first.stat().st_mode & 0o777, 0o640)

    def test_duplicate_or_invalid_note_anywhere_aborts_before_writing(self):
        for number in (1, 3, "null", "[", "2\r\nnumber: 4", "&anchor 5"):
            with self.subTest(number=number):
                self.write_note("nested/bad.md", number)
                before = self.snapshot()
                with self.assertRaises(ValueError):
                    notes.build_plan(self.vault, 1)
                self.assertEqual(self.snapshot(), before)
                self.assertFalse(self.state.exists())

    def test_failure_during_second_note_replacement_rolls_back_first(self):
        before = self.snapshot()
        replace = os.replace
        writes = []

        def fail_second(src, dest):
            if dest.is_relative_to(self.vault):
                writes.append(dest)
                if len(writes) == 2:
                    raise OSError("simulated write failure")
            replace(src, dest)

        with (
            patch.object(os, "replace", side_effect=fail_second),
            self.assertRaisesRegex(OSError, "simulated"),
        ):
            notes.apply_plan(self.vault, notes.build_plan(self.vault, 1))
        self.assertEqual(writes, [self.third, self.second, self.third])
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(len(list(self.state.rglob("*.bak"))), 3)

    def test_stale_plan_is_aborted_and_other_notes_are_restored(self):
        changes = notes.build_plan(self.vault, 1)
        self.first.write_text("updated after preview")
        before = self.snapshot()
        with self.assertRaisesRegex(ValueError, "changed since preview"):
            notes.apply_plan(self.vault, changes)
        self.assertEqual(self.snapshot(), before)

    def test_rollback_does_not_replace_later_edits(self):
        folder = notes.apply_plan(self.vault, notes.build_plan(self.vault, 1))
        self.third.write_text("edited")
        with self.assertRaisesRegex(ValueError, "changed independently"):
            notes.rollback(self.vault, folder)
        self.assertEqual(self.third.read_text(), "edited")
        self.assertTrue(self.first.exists())
