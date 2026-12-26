import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PORTABLE = ROOT / 'portable'


class TerminalModules(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve() / 'home with spaces'
        self.home.mkdir()
        self.env = {'HOME': str(self.home), 'PATH': f'{self.home}:/usr/bin:/bin', 'SHELL': '/bin/sh'}

    def stub(self, name, body):
        path = self.home / name
        path.write_text('#!/bin/sh\n' + body + '\n')
        path.chmod(0o700)

    def run_local(self, *args):
        result = subprocess.run(args, cwd=self.home, env=self.env, stdin=subprocess.DEVNULL,
                                capture_output=True, text=True, timeout=10, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, '')
        return result.stdout.strip()

    def test_tmux_modules_track_owner_without_shell_commands(self):
        owner = (ROOT / 'tmux/.tmux.conf').read_text().splitlines()
        for path in PORTABLE.glob('*.tmux'):
            for line in path.read_text().splitlines():
                if line and not line.startswith('#'):
                    self.assertIn(line, owner)
                    self.assertNotIn('#(', line)
                    self.assertNotIn('run-shell', line)

    @unittest.skipUnless(shutil.which('tmux'), 'tmux required')
    def test_tmux_preserves_prefix_and_user_status_on_reload(self):
        def tm(*args):
            return self.run_local(shutil.which('tmux'), '-S', str(self.home.parent / 's'), *args)

        tm('-f', '/dev/null', 'new-session', '-d', '/bin/cat')
        self.addCleanup(tm, 'kill-server')
        tm('set', '-g', 'prefix', 'C-z')
        tm('set', '-g', 'status-right', 'local')
        for _ in range(2):
            for name in ('style.tmux', 'keys.tmux'):
                self.assertEqual(tm('source-file', str(PORTABLE / name)), '')
        self.assertEqual(tm('show', '-gv', 'prefix'), 'C-z')
        self.assertEqual(tm('show', '-gv', 'status-right'), 'local')
        self.assertEqual(tm('show', '-gv', 'status-position'), 'top')
        self.assertIn('[13;2u', tm('list-keys', '-T', 'root', 'S-Enter'))
        self.assertNotIn('CODEX_HOME=', tm('show-environment', '-g'))

    @unittest.skipUnless(shutil.which('zsh'), 'Zsh required')
    def test_widgets_leave_bindings_and_pending_commands_alone(self):
        self.stub('fzf', 'cat >/dev/null; printf "./a file;exit\\000"')
        self.stub('yazi', 'printf "%s" "$HOME/a folder" > "${1#--cwd-file=}"')
        (self.home / 'a folder').mkdir()
        self.env['TMPDIR'] = str(self.home)
        out = self.run_local(shutil.which('zsh'), '-dfic', '''
            bindkey '^G' send-break
            source "$1"; source "$1"
            bindkey '^G'
            zle() { [[ $1 == reset-prompt ]] || exit 2; }
            LBUFFER='echo '
            _dotfiles_insert_path
            _dotfiles_yazi_cd
            print -r -- "$LBUFFER" "$PWD"
        ''', 'test', PORTABLE / 'widgets.zsh')
        self.assertIn('send-break', out)
        self.assertIn(r'echo ./a\ file\;exit ', out)
        self.assertTrue(out.endswith(str(self.home / 'a folder')))
        self.assertFalse(list(self.home.glob('dotfiles-yazi.*')))

    @unittest.skipUnless(shutil.which('dotter'), 'Dotter required')
    def test_terminal_only_links_three_fragments(self):
        checkout = self.home.parent / 'checkout'
        (checkout / '.dotter').mkdir(parents=True)
        shutil.copytree(PORTABLE, checkout / 'portable')
        for name in ('global.toml', 'pre_deploy.sh', 'post_deploy.sh'):
            shutil.copy2(ROOT / '.dotter' / name, checkout / '.dotter')
        (checkout / '.dotter/local.toml').write_text('packages=["terminal"]\n')
        subprocess.run([shutil.which('dotter'), '--noconfirm', 'deploy'], cwd=checkout, env=self.env,
                       stdin=subprocess.DEVNULL, capture_output=True, timeout=10, check=True)
        files = {p.relative_to(self.home).as_posix() for p in self.home.rglob('*') if not p.is_dir()}
        self.assertEqual(files, {'.config/dotfiles/' + name for name in ('keys.tmux', 'style.tmux', 'widgets.zsh')})
