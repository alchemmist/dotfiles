import os
import shlex
import shutil
import subprocess
import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path

CONFIG = Path(__file__).resolve().parents[1] / 'tmux/.tmux.conf'
LEGACY_TMUX = os.environ.get('TMUX_LEGACY_BINARY')


@contextmanager
def restored_layout(binary, split):
    with tempfile.TemporaryDirectory() as folder:
        def tm(*args):
            return subprocess.check_output(
                [binary, '-S', str(Path(folder) / 'socket'), *args],
                env={**os.environ, 'HOME': folder, 'SHELL': '/bin/sh'}, text=True,
            ).strip()

        tm('-f', '/dev/null', 'new-session', '-d', '-x', '160', '-y', '50', '/bin/cat')
        try:
            tm('set-option', '-g', 'status', 'off')
            tm('resize-window', '-x', '80', '-y', '24')
            if split:
                tm('split-window', '-h', '-l', '25', '/bin/cat')
            layout = tm('display-message', '-p', '#{window_layout}')
            tm('resize-window', '-x', '160', '-y', '50')
            tm('select-layout', layout)
            yield tm
        finally:
            tm('kill-server')


class TmuxResizeTest(unittest.TestCase):
    @unittest.skipUnless(LEGACY_TMUX, 'set TMUX_LEGACY_BINARY to reproduce the old select-layout bug')
    def test_legacy_single_pane_keeps_stale_height(self):
        with restored_layout(LEGACY_TMUX, False) as tm:
            self.assertEqual(tm('display-message', '-p', '#{window_height}'), '50')
            self.assertLess(int(tm('display-message', '-p', '#{pane_height}')), 50)

    @unittest.skipUnless(shutil.which('tmux'), 'tmux is not installed')
    def test_restored_layout_fills_window(self):
        binding = next(line for line in CONFIG.read_text().splitlines() if line.startswith('bind r '))
        commands = shlex.split(binding.split('\\;', 1)[1].replace('\\;', ';'))
        for split in (False, True):
            with self.subTest(split=split), restored_layout('tmux', split) as tm:
                self.assertEqual(tm('display-message', '-p', '#{window_width}'), '160')
                tm(*commands)
                width, height = map(int, tm('display-message', '-p', '#{window_width} #{window_height}').split())
                rows = tm('list-panes', '-F', '#{pane_left} #{pane_top} #{pane_width} #{pane_height}')
                panes = [tuple(map(int, row.split())) for row in rows.splitlines()]
                self.assertEqual(len(panes), 2 if split else 1)
                self.assertEqual(panes[0][0], 0)
                self.assertEqual(panes[-1][0] + panes[-1][2], width)
                self.assertTrue(all(top == 0 and h == height for _, top, _, h in panes))
                if split:
                    self.assertEqual(panes[0][2] + 1, panes[1][0])
                    self.assertGreater(panes[0][2], panes[1][2])


if __name__ == '__main__':
    unittest.main()
