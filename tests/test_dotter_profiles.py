import json
import os
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOTTER = ROOT / '.dotter'
CONFIG = tomllib.loads((DOTTER / 'global.toml').read_text())


class Sandbox(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.home = self.root / 'empty home'
        self.home.mkdir()
        self.env = {'HOME': str(self.home), 'PATH': str(self.root) + os.pathsep + os.environ['PATH']}
        (self.root / '.dotter').mkdir()


@unittest.skipUnless(shutil.which('dotter'), 'Dotter required')
class ProfileTests(Sandbox):
    def preview(self, *packages):
        config = self.root / '.dotter/local.toml'
        config.write_text('packages = ' + json.dumps(packages))
        proc = subprocess.run(['dotter', '--dry-run', 'deploy'], cwd=self.root, env=self.env,
                              capture_output=True, text=True, check=True)
        self.assertEqual(list(self.home.iterdir()), [])
        return proc.stdout + proc.stderr

    def test_empty_home_file_selection(self):
        shutil.copy2(DOTTER / 'global.toml', self.root / '.dotter')
        for package in CONFIG.values():
            for name in package.get('files', {}):
                path = self.root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                if not path.exists():
                    if (ROOT / name).is_dir():
                        path.mkdir()
                        path = path / 'dummy'
                    path.touch()
        for name, present, absent in (
            ('karabiner', ['.config/karabiner/karabiner.json'],
             ['.gitconfig', '.ssh/', '.zshrc', '.pi/', '.hammerspoon/', 'LaunchAgents/']),
            ('waybar', ['.config/waybar'], ['.gitconfig', '.ssh/', '.zshrc', '.pi/', '.config/hypr/', '.config/systemd/']),
            ('base', ['.zshrc', '.gitconfig', '.ssh/config', '.tmux.conf'], ['.hammerspoon/', '.pi/', '.antex/', '.config/waybar']),
            ('linux', ['.zshrc', '.config/waybar', '.config/zathura'], ['.local/bin/oneplus', '.hammerspoon/', '.pi/', '.antex/', 'LaunchAgents/']),
            ('macos-personal', ['.local/bin/oneplus', '.zshrc', '.hammerspoon/', 'syncthing.plist', '.config/karabiner/karabiner.json'],
             ['.pi/', '.antex/', '.config/waybar', 'nightnode', 'arcadia-mount.plist', '.local/bin/arc']),
            ('macos', ['.local/bin/oneplus', '.hammerspoon/', 'arcadia-mount.plist', 'nightnode', '.antex/', 'github-mcp-server-antex',
                       '/code/.pi/', '/code/homelab/', '.pi/agent/mcp.json'], ['.config/waybar']),
            ('agents', ['.pi/', '.antex/', 'github-mcp-server-antex'], ['.hammerspoon/', '/code/', 'arcadia-mcp']),
            ('work', ['/code/.pi/', 'github-mcp-server-antex', 'arcadia-mcp'], ['.hammerspoon/', '/code/homelab/']),
        ):
            with self.subTest(name=name):
                preset = DOTTER / (name + '.toml')
                packages = tomllib.loads(preset.read_text())['packages'] if preset.is_file() else [name]
                output = self.preview(*packages)
                for path in present:
                    self.assertIn(path, output)
                for path in absent:
                    self.assertNotIn(path, output)
        lab = self.preview('agents', 'homelab')
        self.assertIn('/code/homelab/', lab)
        self.assertIn('github-mcp-server-antex', lab)
        self.assertNotIn('/code/.pi/', lab)

    @unittest.skipUnless(Path('/bin/zsh').exists() and Path('/usr/bin/python3').exists(), 'macOS hook interpreters')
    def test_hooks_use_resolved_packages_not_old_plist_or_local_toml(self):
        # Exercise only template expansion and hooks: no file mappings, all commands stubbed.
        dotter = self.root / '.dotter'
        for name in ('pre_deploy.sh', 'post_deploy.sh'):
            shutil.copy2(DOTTER / name, dotter)
        (dotter / 'global.toml').write_text(''.join(
            f'[{name}]\ndepends = {json.dumps(package.get("depends", []))}\n'
            for name, package in CONFIG.items() if name not in ('settings', 'helpers')
        ))
        (dotter / 'local.toml').write_text('packages = ["macos"]')
        for name in ('scripts/bootstrap-macos.zsh', 'scripts/trust-rtk.sh', 'macos/nightnode/install-macos.zsh'):
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('echo "$0 $*" >>calls\n')
        for name in ('.dotter/skills.py', 'scripts/sync-agent-settings.py', 'scripts/deploy-macos.py'):
            (self.root / name).write_text('import sys\nwith open("calls", "a") as f: print(*sys.argv, file=f)\n')
        (self.root / 'uname').write_text('#!/bin/sh\necho Darwin\n')
        (self.root / 'uname').chmod(0o700)
        stale = self.home / 'Library/LaunchAgents/org.alchemmist.arcadia-mount.plist'
        stale.parent.mkdir(parents=True)
        stale.touch()
        for package in ('base', 'linux', 'agents', 'desktop-macos', 'macos'):
            with self.subTest(package=package):
                calls = self.root / 'calls'
                calls.write_text('')
                (self.root / 'selected.toml').write_text(f'packages=["{package}"]')
                subprocess.run(['dotter', '-l', 'selected.toml', 'deploy'], cwd=self.root, env=self.env,
                               capture_output=True, text=True, check=True)
                text = calls.read_text()
                self.assertEqual('skills.py' in text, package in ('agents', 'macos'))
                self.assertEqual('sync-agent-settings.py' in text, package in ('agents', 'macos'))
                self.assertEqual('nightnode' in text, package == 'macos')
                self.assertEqual('trust-rtk' in text, package == 'macos')
                if package in ('macos', 'desktop-macos'):
                    profile = 'work' if package == 'macos' else 'personal'
                    self.assertIn(f'{profile} preflight', text)
                    self.assertIn(f'{profile} apply', text)
                    self.assertIn(f'render --profile {profile}', text)
                else:
                    self.assertNotIn('macos', text)


class SkillTests(Sandbox):
    def setUp(self):
        super().setUp()
        self.directory = self.home / '.agents/skills'
        self.directory.mkdir(parents=True)
        self.script = self.root / '.dotter/skills.py'
        shutil.copy2(DOTTER / 'skills.py', self.script)
        for name in ('arc-worktrees', 'grill-me', 'grilling', 'impeccable', 'performance-profiler', 'rebase'):
            source = self.root / 'codex/skills' / name
            source.mkdir(parents=True)
            (source / 'SKILL.md').touch()

    def install(self, *args, ok=True):
        proc = subprocess.run([sys.executable, self.script, *args], env=self.env, capture_output=True, text=True,
                              check=False)
        self.assertEqual(proc.returncode == 0, ok, proc.stderr)

    def test_last_conflict_or_missing_source_does_not_change_any_target(self):
        last = self.directory / 'rebase'
        last.mkdir()
        self.install('--work', ok=False)
        self.assertEqual(list(self.directory.iterdir()), [last])
        last.rmdir()
        last.symlink_to(self.root / 'unrelated')
        self.install('--work', ok=False)
        self.assertEqual(list(self.directory.iterdir()), [last])
        self.assertEqual(last.readlink(), self.root / 'unrelated')
        last.unlink()
        (self.root / 'codex/skills/rebase/SKILL.md').unlink()
        self.install('--work', ok=False)
        self.assertEqual(list(self.directory.iterdir()), [])

    def test_check_repeat_move_and_foreign_replacement(self):
        self.install('--check')
        self.assertEqual(list(self.directory.iterdir()), [])
        self.install()
        self.assertFalse((self.directory / 'arc-worktrees').exists())
        self.install('--work')
        before = {p.name: p.lstat().st_ino for p in self.directory.iterdir()}
        self.install('--work')
        self.assertEqual(before, {p.name: p.lstat().st_ino for p in self.directory.iterdir()})
        moved = self.root / 'new checkout'
        moved.mkdir()
        (self.root / 'codex').rename(moved / 'codex')
        self.script.parent.rename(moved / '.dotter')
        self.script = moved / '.dotter/skills.py'
        self.install('--work')
        for link in self.directory.iterdir():
            self.assertEqual(link.readlink(), moved / 'codex/skills' / link.name)
        link.unlink()
        link.symlink_to(self.home)
        self.install('--work', ok=False)
        self.assertEqual(link.readlink(), self.home)
