import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOKEN = 'y1__' + 'x' * 24


class Sandbox(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix='hook checks ')
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.repo = self.home / 'repo'
        self.repo.mkdir()
        self.bin = self.home / 'bin'
        self.bin.mkdir()
        self.env = {
            'HOME': tmp.name,
            'GIT_CONFIG_NOSYSTEM': '1',
            'PATH': str(self.bin) + os.pathsep + os.environ['PATH'],
        }
        self.invoke('git', 'init', '-q', '--template=')
        self.copy_scripts(self.repo)

    def copy_scripts(self, repo):
        shutil.copy2(ROOT / 'Makefile', repo)
        (repo / 'scripts').mkdir()
        for name in ('backup-packages.sh', 'precommit-hook.sh', 'reject-yandex-oauth.sh'):
            shutil.copy2(ROOT / 'scripts' / name, repo / 'scripts')

    def stub(self, name, script):
        path = self.bin / name
        path.write_text('#!/bin/sh\n' + script + '\n')
        path.chmod(0o700)

    def invoke(self, *args, cwd=None, fail=False, **env):
        result = subprocess.run(args, cwd=cwd or self.repo, env=self.env | env,
                                capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode == 0, not fail, result)
        return result

    def index(self):
        return (self.repo / '.git/index').read_bytes()


class Snapshots(Sandbox):
    def setUp(self):
        super().setUp()
        self.stub('uname', 'echo Linux')
        self.stub('grep', 'exit 0')  # /etc/os-release matches Arch
        self.arch = self.repo / 'arch'
        self.arch.mkdir()
        for name in ('pacman.txt', 'yay.txt'):
            (self.arch / name).write_text('old ' + name)
        self.invoke('git', 'add', 'arch')
        self.before = self.index()

    def pacman(self):
        self.stub('pacman', '''
case "$1" in
    -Qqen) printf 'zlib\\nalsa\\n' ;;
    -Qqem) echo foreign ;;
    *) exit 2 ;;
esac
[ "$1" != "$FAIL" ]
''')

    def assert_snapshot(self, native='old pacman.txt', foreign='old yay.txt'):
        files = {path.name: path.read_text() for path in self.arch.iterdir()}
        self.assertEqual(files, {'pacman.txt': native, 'yay.txt': foreign})
        self.assertEqual(self.index(), self.before)

    def test_missing_pacman(self):
        result = self.invoke('./scripts/backup-packages.sh', PATH=str(self.bin), fail=True)
        self.assertIn('Missing command: pacman', result.stderr)
        self.assert_snapshot()

    def test_unsupported_system(self):
        self.pacman()
        self.stub('uname', 'echo Darwin')
        self.invoke('make', 'snapshot-arch', fail=True)
        self.assert_snapshot()

    def test_partial_output_then_failure(self):
        self.pacman()
        for flag in ('-Qqen', '-Qqem'):
            with self.subTest(flag=flag):
                self.invoke('make', 'snapshot-arch', FAIL=flag, fail=True)
                self.assert_snapshot()

    def test_failed_sort(self):
        self.pacman()
        self.stub('sort', 'echo partial; exit 1')
        self.invoke('make', 'snapshot-arch', fail=True)
        self.assert_snapshot()

    def test_failed_second_rename(self):
        self.pacman()
        self.stub('mv', '[ "$2" != yay.txt ] || exit 1\nexec /bin/mv "$@"')
        self.invoke('make', 'snapshot-arch', fail=True)
        self.assert_snapshot()

    def test_success_without_staging(self):
        self.pacman()
        self.invoke('make', 'snapshot-arch')
        self.assert_snapshot('alsa\nzlib\n', 'foreign\n')


class Hooks(Sandbox):
    def setUp(self):
        super().setUp()
        self.hook = self.repo / '.git/hooks/pre-commit'

    def test_hook_and_manual_check_scan_only_index_without_disclosing_text(self):
        self.invoke('make', 'install-precommit')
        self.invoke('make', 'install-precommit')
        target = self.repo / 'path:123'
        target.write_text('safe\n')
        self.invoke('git', 'add', target)
        target.write_text('safe\nprivate field: ' + TOKEN + ': another secret\n')
        before = self.index()
        self.invoke(self.hook)
        self.assertEqual(before, self.index())
        self.assertFalse((self.repo / 'arch').exists())
        self.invoke('git', 'add', target)
        target.write_text('safe\n')
        before = self.index()
        for command in ((self.hook,), ('make', 'precommit')):
            result = self.invoke(*command, fail=True)
            self.assertIn('path:123:2\n', result.stderr)
            for private in (TOKEN, 'private field', 'another secret'):
                self.assertNotIn(private, result.stdout + result.stderr)
            self.assertEqual(before, self.index())
        self.invoke('make', 'uninstall-precommit')
        self.assertFalse(self.hook.exists())

    def test_grep_error_fails_closed(self):
        self.stub('git', 'echo confidential >&2; exit 128')
        result = self.invoke('make', 'precommit', fail=True)
        self.assertIn('git grep exited 128', result.stderr)
        self.assertNotIn('confidential', result.stderr)

    def test_unmanaged_hook_is_preserved(self):
        self.hook.parent.mkdir(exist_ok=True)
        self.hook.write_text('user hook')
        for target in ('install-precommit', 'uninstall-precommit'):
            self.invoke('make', target, fail=True)
            self.assertEqual(self.hook.read_text(), 'user hook')

    def test_dangling_hook_symlink_is_preserved(self):
        self.hook.parent.mkdir(exist_ok=True)
        self.hook.symlink_to(self.home / 'missing')
        for target in ('install-precommit', 'uninstall-precommit'):
            self.invoke('make', target, fail=True)
            self.assertTrue(self.hook.is_symlink())
            self.assertFalse(self.hook.exists())

    def test_configured_hooks_path_is_not_modified_or_bypassed(self):
        hooks = self.home / 'shared hooks'
        self.invoke('git', 'config', 'core.hooksPath', hooks)
        for target in ('install-precommit', 'uninstall-precommit'):
            self.invoke('make', target, fail=True)
            self.assertFalse(self.hook.exists())
            self.assertFalse(hooks.exists())

    def test_linked_worktree_uses_shared_hook(self):
        linked = self.home / 'linked tree'
        self.invoke('git', 'worktree', 'add', '--orphan', '-b', 'linked', linked)
        self.copy_scripts(linked)
        self.invoke('make', 'install-precommit', cwd=linked)
        self.assertTrue(self.hook.is_file())
        self.invoke('make', 'uninstall-precommit')
        self.assertFalse(self.hook.exists())
