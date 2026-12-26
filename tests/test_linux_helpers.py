import shutil
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / 'scripts'


class LinuxHelpers(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve() / 'test home'
        self.home.mkdir()
        self.log = self.home / 'calls'
        self.env = {'HOME': str(self.home), 'PATH': f'{self.home}:/usr/bin:/bin'}
        for name in ('nvim', 'wl-copy', 'rofi', 'inkscape-figures', 'hyprctl', 'setsid', 'pgrep', 'pkill', 'waybar'):
            self.stub(name, 'echo unexpected-$0 >> "$HOME/calls"; exit 42')

    def stub(self, name, body):
        path = self.home / name
        path.write_text('#!/bin/sh\n' + body + '\n')
        path.chmod(0o700)

    def invoke(self, name, **options):
        return subprocess.run([SCRIPTS / name], cwd=self.home, env={**self.env, **options},
                              capture_output=True, timeout=5, text=True, check=True)

    def test_editor_directory(self):
        self.stub('nvim', 'pwd')
        for name, options in [('CU', {}), ('custom vault', {'KB_DIR': str(self.home / 'custom vault')})]:
            target = self.home / name
            target.mkdir()
            self.assertEqual(self.invoke('start_nvim_in_kb.sh', **options).stdout.strip(), str(target))

    def test_cancel_or_empty_figure_does_nothing(self):
        for code in (0, 1):
            self.stub('rofi', f'exit {code}')
            self.invoke('create_tex_figure.sh')
            self.assertFalse(self.log.exists())

    def test_figure_name_and_clipboard_are_literal(self):
        self.stub('rofi', 'echo "two words *"')
        self.stub('inkscape-figures', '''printf '%s\\n' "$@" > "$HOME/calls"; echo 'a * b'; echo 'second line' ''')
        self.stub('wl-copy', 'cat > "$HOME/clipboard"')
        self.stub('hyprctl', 'echo "$@" >> "$HOME/calls"')
        dest = str(self.home / 'figures here')
        self.invoke('create_tex_figure.sh', FIGURES_DIR=dest)
        self.assertEqual(self.log.read_text().splitlines(), ['create', 'two words *', dest, 'dispatch workspace 7'])
        self.assertEqual((self.home / 'clipboard').read_text(), 'a * b\nsecond line')

    def test_toggle_treats_config_path_as_data(self):
        self.stub('hyprctl', 'exit 0')
        self.stub('pgrep', 'exit 1')
        self.stub('setsid', '''printf '%s\\n' "$@" > "$HOME/out"; mv "$HOME/out" "$HOME/calls"''')
        config = self.home / 'custom; touch BAD'
        self.invoke('toggle-waybar.sh', XDG_CONFIG_HOME=str(config))
        for _ in range(100):
            if self.log.exists():
                break
            time.sleep(.01)
        self.assertEqual(self.log.read_text().splitlines(), [
            'waybar', '--config', str(config / 'waybar/hypr-config.json'), '--style', str(config / 'waybar/hypr-style.css'),
        ])
        self.assertFalse((self.home / 'BAD').exists())

    def test_autohide_never_stops_an_unrelated_bar(self):
        self.stub('pgrep', 'echo 123')
        script = (SCRIPTS / 'waybar-autohide.sh').read_text().split('while true; do')[0]
        # Even if the old PID file exists, never consult it or send a signal.
        (self.home / 'waybar-autohide.pid').write_text('123')
        subprocess.run([shutil.which('bash'), '-c', '''kill() { echo kill >> "$HOME/calls"; }
''' + script + '\nstart_waybar; stop_waybar'], cwd=self.home, env={**self.env, 'XDG_RUNTIME_DIR': str(self.home)},
                       capture_output=True, timeout=5, check=True)
        self.assertFalse(self.log.exists())

    def test_autohide_stops_its_child_on_shutdown(self):
        self.stub('pgrep', 'exit 1')
        self.stub('waybar', '''trap 'echo stopped > "$HOME/calls"; exit 0' TERM
sleep 1''')
        script = (SCRIPTS / 'waybar-autohide.sh').read_text().split('while true; do')[0]
        subprocess.run([shutil.which('bash'), '-c', script + '\nstart_waybar; kill -TERM "$$"'],
                       cwd=self.home, env=self.env, capture_output=True, timeout=5, check=True)
        for _ in range(100):
            if self.log.exists() and self.log.read_text().strip() == 'stopped':
                return
            time.sleep(.01)
        self.fail('Waybar did not receive TERM')
