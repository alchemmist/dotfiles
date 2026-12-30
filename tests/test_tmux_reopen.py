import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(shutil.which('tmux'), 'tmux required')
class Reopen(unittest.TestCase):
    def test_live_stack(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        socket = str(Path(tmp.name) / 'sock')

        def tm(*args):
            return subprocess.check_output(['tmux', '-S', socket, *args],
                                           text=True, timeout=10).strip()

        tm('-f', '/dev/null', 'new-session', '-ds', 'work', '/bin/sh')
        self.addCleanup(tm, 'kill-server')
        tm('split-window', '-h', '-t', 'work', '/bin/sh')
        config = (ROOT / 'tmux/.tmux.conf').read_text()

        def press(key):
            line = next(line for line in config.splitlines() if line.startswith(f'bind {key} run-shell '))
            command = line.split("'", 2)[1].replace('$HOME/scripts', str(ROOT / 'scripts'))
            tm('run-shell', '-t', 'work:', command)

        def active():
            return tm('display-message', '-pt', 'work:', '#{pane_id} #{pane_pid}')

        right = active()
        press(']')
        left = active()
        self.assertNotEqual(left, right)
        press(']')
        self.assertNotEqual(active(), left)
        press('T')
        self.assertEqual(active(), left)
        press('T')
        self.assertEqual(active(), right)
        self.assertEqual(tm('list-sessions', '-F', '#S'), 'work')
        self.assertEqual(tm('display-message', '-pt', 'work:', '#{window_panes}'), '2')
