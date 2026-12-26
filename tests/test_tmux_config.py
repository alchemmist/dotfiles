import fcntl
import os
import pty
import select
import shutil
import struct
import subprocess
import tempfile
import termios
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / 'tmux/.tmux.conf'
INSTALL = ROOT / 'scripts/install-tmux-plugins.sh'
LAZY = ROOT / 'scripts/tmux-lazy.sh'


def executable(path, commands):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('#!/bin/sh\nset -eu\n' + commands + '\n')
    path.chmod(0o700)


class Sandbox(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.home = self.root / 'test home'
        self.bin = self.home / 'bin'
        self.bin.mkdir(parents=True)
        self.plugins = self.home / '.tmux/plugins'
        self.env = {'HOME': str(self.home), 'PATH': f'{self.bin}:/usr/bin:/bin', 'SHELL': '/bin/sh'}

    def run_script(self, *args, **env):
        return subprocess.run(args, env={**self.env, **env}, capture_output=True, text=True, timeout=10, check=False)


class LazyTest(Sandbox):
    def test_missing_busy_and_failure_are_distinct(self):
        result = self.run_script(LAZY, 'daemon')
        self.assertEqual(result.returncode, 127)
        self.assertIn('executable not found', result.stderr)
        binary = self.home / 'applications/go/bin/lazy-tmux'
        executable(binary, 'echo "lazy-tmux: run daemon: permission denied" >&2; exit 1')
        state = self.home / 'custom state'
        result = self.run_script(LAZY, 'daemon', XDG_STATE_HOME=str(state))
        self.assertEqual(result.returncode, 1)
        self.assertIn('daemon failed', result.stderr)
        log, = (state / 'lazy-tmux').iterdir()
        self.assertIn(str(log), result.stderr)
        self.assertEqual(log.stat().st_mode & 0o777, 0o600)
        executable(binary, 'echo "lazy-tmux: run daemon: daemon already running" >&2; exit 1')
        result = self.run_script(LAZY, 'daemon', XDG_STATE_HOME=str(state))
        self.assertEqual(result.returncode, 0)
        self.assertIn('already running', result.stderr)
        self.assertIn('permission denied', log.read_text())

    def test_picker_and_save_follow_gopath(self):
        gopath = self.home / 'custom Go'
        executable(gopath / 'bin/lazy-tmux', 'printf "%s\\n" "$@"')
        for action in ('picker', 'save'):
            result = self.run_script(LAZY, action, '--flag', GOPATH=str(gopath))
            self.assertEqual(result.stdout.splitlines(), [action, '--flag'])


class PluginInstallTest(Sandbox):
    def test_fetch_is_pinned_and_failed_checkout_is_not_published(self):
        executable(self.bin / 'git', '''
if [ "$1" = init ]; then mkdir -p "$3/.git"; exit 0; fi
case "$3" in
    remote) exit 0 ;;
    fetch) echo "$*" >> "$HOME/fetches" ;;
    checkout) case "$2" in */tmux-copycat) exit 1;; esac ;;
    *) exit 2 ;;
esac''')
        result = self.run_script(INSTALL)
        self.assertNotEqual(result.returncode, 0)
        fetches = (self.home / 'fetches').read_text().splitlines()
        self.assertEqual(len(fetches), 2)
        for fetch in fetches:
            self.assertRegex(fetch, r' fetch --depth 1 origin [0-9a-f]{40}$')
        self.assertEqual(list(self.plugins.iterdir()), [])

    def test_unknown_revision_is_not_patched(self):
        (self.plugins / 'flash.tmux/.git').mkdir(parents=True)
        executable(self.bin / 'git', 'echo "$*" >> "$HOME/git.log"; echo wrong')
        result = self.run_script(INSTALL)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('move the existing directory aside', result.stderr)
        self.assertEqual((self.home / 'git.log').read_text().splitlines(), [f'-C {self.plugins}/flash.tmux rev-parse HEAD'])


@unittest.skipUnless(shutil.which('tmux'), 'tmux is not installed')
class ConfigTest(Sandbox):
    def tm(self, *args):
        return subprocess.check_output([*self.tmux, *args], cwd=self.root, env=self.env, text=True, timeout=10).strip()

    def setUp(self):
        super().setUp()
        (self.bin / 'tmux').symlink_to(shutil.which('tmux'))
        self.tmux = ['tmux', '-S', str(self.root / 's')]
        self.pane = self.home / "repo 'a'; $(touch BAD)"
        self.pane.mkdir()
        self.tm('-f', '/dev/null', 'new-session', '-d', '-c', str(self.pane), '/bin/cat')
        self.addCleanup(self.tm, 'kill-server')
        executable(self.home / 'scripts/tmux-lazy.sh', 'exit 0')

    def test_source_twice_offline_leaves_plugins_unchanged(self):
        forbidden = 'touch "$HOME/forbidden"; exit 1'
        for name in ('git', 'brew', 'uv', 'zig', 'curl', 'wget'):
            executable(self.bin / name, forbidden)
        executable(self.home / 'scripts/install-tmux-plugins.sh', forbidden)
        executable(self.plugins / 'flash.tmux/flash.tmux', forbidden)
        executable(self.plugins / 'tmux-copycat/copycat.tmux', 'tmux set -g @loaded copycat')
        before = {p: p.stat().st_mtime_ns for p in self.plugins.rglob('*')}
        for _ in range(2):
            self.assertEqual(self.tm('source-file', str(CONFIG)), '')
        self.assertEqual(self.tm('show-options', '-gqv', '@loaded'), 'copycat')
        self.assertFalse((self.home / 'forbidden').exists())
        self.assertEqual(before, {p: p.stat().st_mtime_ns for p in self.plugins.rglob('*')})

    def test_github_bindings_use_pane_directory_literally(self):
        executable(self.bin / 'gh', 'printf "%s:%s\\n" "$*" "$PWD" >> "$HOME/gh.log"')
        self.tm('source-file', str(CONFIG))
        master, slave = pty.openpty()
        self.addCleanup(os.close, master)
        self.addCleanup(os.close, slave)
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack('HHHH', 24, 80, 0, 0))
        client = subprocess.Popen(
            [*self.tmux, 'attach'], stdin=slave, stdout=slave, stderr=slave,
            cwd=self.root, env={**self.env, 'TERM': 'xterm-256color'},
        )
        self.addCleanup(client.wait, timeout=5)
        self.addCleanup(client.terminate)

        def wait_for(condition):
            deadline = time.monotonic() + 5
            while not condition():
                self.assertLess(time.monotonic(), deadline)
                if select.select([master], [], [], .05)[0]:
                    os.read(master, 65536)

        wait_for(lambda: self.tm('list-clients'))
        log = self.home / 'gh.log'
        for key, command in [(b'i', 'issue list'), (b'I', 'issue list'), (b'g', 'repo view --web')]:
            os.write(master, b'\x01' + key)
            wait_for(lambda: log.exists() and log.stat().st_size)
            self.assertEqual(log.read_text().strip(), f'{command}:{self.pane}')
            self.assertFalse(list(self.root.rglob('BAD')))
            log.unlink()
