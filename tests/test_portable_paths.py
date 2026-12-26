import os
import re
import shutil
import subprocess
import tempfile
import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class PortablePaths(unittest.TestCase):
    def test_tracked_helpers_and_app_packages_do_not_embed_a_specific_home(self):
        folders = ('portable', 'scripts', 'kitty', 'alacritty', 'fastfetch', 'helix', 'vim',
                   'yazi', 'starship', 'waybar', 'zathura', 'tools', '.dotter/global.toml')
        names = subprocess.check_output(['git', 'ls-files', '-z', '--', *folders], cwd=ROOT)
        for name in os.fsdecode(names).split('\0'):
            if not name or name.endswith(('.md', '.png')):
                continue
            path = ROOT / name
            if path.is_symlink() or not path.is_file():
                continue
            source = path.read_text(errors='replace')
            if name == 'scripts/deploy-macos.py':
                # This literal is the input to a migration, never a deployment destination.
                source = source.replace("return value.replace('/Users/antonmoss', str(home))", '')
            with self.subTest(path=name):
                self.assertIsNone(re.search(r'/(?:Users|home)/[a-zA-Z0-9_.-]+', source))

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve() / 'home with spaces'
        self.home.mkdir()
        self.config = self.home / '.config/alacritty/alacritty.toml'
        (self.config.parent / 'themes').mkdir(parents=True)
        self.env = {'HOME': str(self.home), 'PATH': '/usr/bin:/bin', 'TMUX_BIN': '/usr/bin/false',
                    'NVIM_BIN': '/usr/bin/false', 'TMPDIR': str(self.home)}

    def toggle(self, theme):
        return subprocess.run([shutil.which('zsh'), '-f', ROOT / 'scripts/alacritty-theme-toggle.sh', theme],
                              cwd=self.home, env=self.env, capture_output=True, text=True, timeout=10, check=False)

    def test_layered_profile_is_not_rewritten(self):
        original = (ROOT / 'examples/local/alacritty.toml').read_bytes()
        self.config.write_bytes(original)
        result = self.toggle('light')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('No active Moss import', result.stderr)
        self.assertEqual(self.config.read_bytes(), original)
        self.assertFalse((self.home / '.local').exists())

    def test_theme_hook_uses_local_go_binary_and_preserves_input_settings(self):
        original = (ROOT / 'alacritty/alacritty.toml').read_text()
        self.config.write_text(original)
        binary = self.home / 'go/bin/lazy-tmux'
        binary.parent.mkdir(parents=True)
        binary.write_text('#!/bin/sh\necho "$@" > "$HOME/log"\n')
        binary.chmod(0o700)
        for theme in ('light', 'dark'):
            result = self.toggle(theme)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual((self.home / 'log').read_text().strip(), 'hook theme ' + theme)
            current = tomllib.loads(self.config.read_text())
            self.assertIn(f'~/.config/alacritty/themes/moss-{theme}.toml', current['general']['import'])
            for section in ('window', 'keyboard'):
                self.assertEqual(tomllib.loads(original)[section], current[section])
