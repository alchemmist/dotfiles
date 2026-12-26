import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(shutil.which('dotter'), 'Dotter required')
class PreviewTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve() / 'test checkout'
        self.home = self.root.parent / 'real home'
        self.home.mkdir()
        self.env = {'HOME': str(self.home), 'PATH': os.environ['PATH'], 'GIT_CONFIG_NOSYSTEM': '1'}
        (self.root / 'tools').mkdir(parents=True)
        shutil.copy2(ROOT / 'tools/preview.py', self.root / 'tools')
        dotter = self.root / '.dotter'
        dotter.mkdir()
        for name in ('global', 'layered', 'community', 'macos', 'macos-personal', 'linux'):
            shutil.copy2(ROOT / f'.dotter/{name}.toml', dotter)
        for app in ('kitty', 'alacritty', 'helix'):
            shutil.copytree(ROOT / app, self.root / app)
        for name in ('pre_deploy.sh', 'post_deploy.sh'):
            hook = dotter / name
            hook.write_text('#!/bin/sh\nexit 41\n')
            hook.chmod(0o700)
        (dotter / 'local.toml').write_text('not a valid local configuration')
        (dotter / 'cache.toml').write_text('not a valid cache')
        self.git('init', '-q')
        self.git('add', '.')

    def git(self, *args):
        subprocess.run(['git', *args], env=self.env, cwd=self.root, check=True)

    def preview(self, *args, expected=0):
        result = subprocess.run([sys.executable, self.root / 'tools/preview.py', *args], env=self.env,
                                cwd=self.home, text=True, capture_output=True, timeout=15, check=False)
        self.assertEqual(result.returncode, expected, result.stderr)
        self.assertEqual(list(self.home.iterdir()), [])
        self.assertEqual((self.root / '.dotter/cache.toml').read_text(), 'not a valid cache')
        return result.stdout + result.stderr

    def test_compare_layered(self):
        output = self.preview('alacritty', 'kitty', '--compare', 'layered')
        self.assertIn('Shared mappings: 4', output)
        self.assertIn('Only in alacritty + kitty: 2', output)
        self.assertIn('Only in layered: 2', output)
        self.assertIn('~/.config/alacritty/upstream.toml', output)
        self.assertIn('~/.config/kitty/kitty.conf', output)

    def test_defaults_and_invalid_names(self):
        self.assertIn('community: 5', self.preview())
        self.assertIn('Unknown package', self.preview('../local', expected=2))
        self.assertIn('Unknown package', self.preview('layered', 'zsh', expected=2))

    def test_no_template_or_untracked_content(self):
        path = self.root / 'alacritty/untracked.toml'
        path.write_text('local only')
        template = self.root / '.dotter/templates/private.hbs'
        template.parent.mkdir()
        template.write_text('{{command_output "exit 42"}}')
        with (self.root / '.dotter/global.toml').open('a') as stream:
            stream.write('\n[test.files]\n".dotter/templates/private.hbs" = { target = "~/out", type = "template" }\n')
        self.git('add', '.dotter')
        output = self.preview('test', 'alacritty')
        self.assertIn('template ".dotter/templates/private.hbs" -> "~/out"', output)
        self.assertNotIn('untracked.toml', output)
