import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class LinkedHelpers(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve() / 'clean home'
        self.home.mkdir()
        self.env = {'HOME': str(self.home), 'PATH': os.environ['PATH']}

    def check(self, status):
        result = subprocess.run([sys.executable, ROOT / 'tools/check-links.py'], env=self.env,
                                capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, status, result.stdout + result.stderr)
        return result.stdout

    def test_detect_new_missing_helpers_without_mutating_local_files(self):
        self.assertIn('Linked configs: 0', self.check(0))
        (self.home / '.tmux.conf').symlink_to(ROOT / 'tmux/.tmux.conf')
        scripts = self.home / 'scripts'
        scripts.mkdir()
        (scripts / 'tmux-reopen.py').symlink_to(ROOT / 'scripts/tmux-reopen.py')
        lazy = scripts / 'tmux-lazy.sh'
        fork = scripts / 'tmux-agent-fork.py'
        fork.write_text('personal customization')
        self.assertIn('missing or not a file: ~/scripts/tmux-lazy.sh', self.check(1))
        self.assertFalse(lazy.exists())
        lazy.symlink_to(scripts / 'removed')
        self.assertIn('broken symlink', self.check(1))
        lazy.unlink()
        lazy.write_text('exit 1')
        self.assertIn('not executable', self.check(1))
        lazy.chmod(0o700)
        self.assertIn('Custom override', self.check(0))
        self.assertEqual(fork.read_text(), 'personal customization')

    def test_check_hammerspoon_and_battery_siblings(self):
        config = self.home / '.hammerspoon/init.lua'
        config.parent.mkdir()
        config.symlink_to(ROOT / 'hammerspoon/init.lua')
        scripts = self.home / 'scripts'
        scripts.mkdir()
        (scripts / 'battery-check.sh').symlink_to(ROOT / 'scripts/battery-check.sh')
        self.assertNotIn('battery.sh', self.check(1))
        unit = self.home / '.config/systemd/user/battery-monitor.service'
        unit.parent.mkdir(parents=True)
        unit.symlink_to(ROOT / 'systemd/battery-monitor.service')
        report = self.check(1)
        for helper in ('macoslike-screenshot.sh', 'alacritty-theme-toggle.sh', 'battery.sh'):
            self.assertIn('~/scripts/' + helper, report)
        self.assertNotIn('screenshot-render.sh', report)

    @unittest.skipUnless(shutil.which('dotter'), 'Dotter required')
    def test_tmux_standalone_and_combined_deployment(self):
        repo = self.home.parent / 'repo'
        for name in ('tmux/.tmux.conf', 'lazy-tmux/lazy-tmux.toml', '.dotter/global.toml',
                     'scripts/tmux-lazy.sh', 'scripts/tmux-agent-fork.py', 'scripts/tmux-reopen.py', 'scripts/doctor.py'):
            (repo / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / name, repo / name)
        for packages in ('"tmux"', '"tmux", "scripts"', '"tmux"'):
            (repo / '.dotter/local.toml').write_text(f'packages=[{packages}]\n')
            subprocess.run(['dotter', '--noconfirm', 'deploy'], env=self.env, cwd=repo,
                           stdin=subprocess.DEVNULL, capture_output=True, timeout=15, check=True)
            for name in ('tmux-lazy.sh', 'tmux-agent-fork.py', 'tmux-reopen.py'):
                self.assertTrue((self.home / 'scripts' / name).samefile(repo / 'scripts' / name))
            self.assertEqual((self.home / 'scripts/doctor.py').exists(), '"scripts"' in packages)
