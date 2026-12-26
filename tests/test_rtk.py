import os
import platform
import shutil
import subprocess
import tempfile
import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(shutil.which('rtk'), 'RTK required')
class ArcadiaFilters(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.env = dict(os.environ, HOME=tmp.name, XDG_CONFIG_HOME=tmp.name + '/.config',
                        PATH=tmp.name + os.pathsep + os.environ['PATH'])
        system = 'macos' if platform.system() == 'Darwin' else 'linux'
        config = tomllib.loads((ROOT / '.dotter/global.toml').read_text())
        target = config['desktop-' + system]['files']['rtk/filters.toml']['target']
        path = self.home / target.removeprefix('~/')
        path.parent.mkdir(parents=True, mode=0o700)
        path.symlink_to(ROOT / 'rtk/filters.toml')
        for name in ('arc', 'ya'):
            stub = self.home / name
            stub.write_text('#!/bin/sh\nprintf "%s\\n" "$FIXTURE"\nexit "$RESULT"\n')
            stub.chmod(0o700)
        self.invoke('sh', str(ROOT / 'scripts/trust-rtk.sh'))

    def invoke(self, *args, fixture='', code=0):
        proc = subprocess.run(args, cwd=self.home, capture_output=True, text=True,
                              env=dict(self.env, FIXTURE=fixture, RESULT=str(code)))
        self.assertEqual(proc.returncode, code, proc.stderr)
        return proc.stdout.rstrip('\n')

    def test_examples(self):
        commands = {'arc-status': 'arc status', 'arc-log': 'arc log -n 2',
                    'arc-diff-stat': 'arc diff --stat', 'ya-make': 'ya make -tt',
                    'ya-go-test': 'ya tool go test ./...'}
        data = tomllib.loads((ROOT / 'rtk/filters.toml').read_text())
        self.assertEqual(commands.keys(), data['filters'].keys())
        for name, cmd in commands.items():
            with self.subTest(name=name):
                self.assertEqual(self.invoke('rtk', 'rewrite', '--', cmd, code=3), 'rtk ' + cmd)
                for case in data['tests'][name]:
                    out = self.invoke('rtk', *cmd.split(), fixture=case['input'])
                    self.assertEqual(out, case['expected'])
        out = self.invoke('rtk', 'ya', 'make', fixture='error: failed', code=7)
        self.assertIn('error: failed', out)

    def test_passthrough(self):
        for cmd in ('arc diff', 'arc status --short', 'arc log --json', 'ya make --help',
                    'ya tool go test -json ./...', 'ya tool cs query', 'ya tool grpcurl',
                    'ya tool go test -v', 'ya make --output-format=json'):
            with self.subTest(cmd=cmd):
                self.assertEqual(self.invoke('rtk', 'rewrite', '--', cmd, code=1), '')
