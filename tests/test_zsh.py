import shutil
import socket
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ZSH = shutil.which('zsh')


@unittest.skipUnless(ZSH, 'zsh required')
class ZshTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name) / 'fake home'
        self.home.mkdir()
        self.write('.zshenv', (ROOT / 'macos/.zshenv').read_text())
        self.write('.zshrc.local', (ROOT / 'zsh/.zshrc.local').read_text())
        # Redirect absolute tool paths too: never initialize a real plugin, VM or agent.
        rc = (ROOT / 'zsh/.zshrc').read_text()
        for prefix in ('/usr/local/', '/usr/lib/jvm/', '/opt/'):
            rc = rc.replace(prefix, '$HOME/fixture' + prefix)
        self.write('.zshrc', rc)
        self.write('bin/ssh-agent', '#!/bin/sh\necho unexpected-agent >&2\n').chmod(0o755)

    def write(self, name, text):
        target = self.home / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)
        return target

    def shell(self, script, *, interactive=True, **extra):
        # No inherited environment or startup files. Source only the test copies.
        env = {'HOME': self.home, 'ZDOTDIR': self.home, 'PATH': self.home / 'bin', **extra}
        result = subprocess.run(
            [ZSH, '-dfic' if interactive else '-dfc', script],
            env=env, cwd=self.home, stdin=subprocess.DEVNULL,
            capture_output=True, text=True, timeout=5, check=True,
        )
        self.assertEqual(result.stderr, '')
        return result.stdout.splitlines()

    def test_customize_order_and_noninteractive_overrides(self):
        self.write('.config/shell/secrets.zsh', 'TRACE+=s; VALUE=secret\n')
        self.write('.stefania/customize.env', 'TRACE+=c; VALUE=team\n')
        self.write('.config/shell/secrets-after-customize.zsh', 'TRACE+=o; VALUE=local\n')
        self.assertEqual(self.shell('OSTYPE=darwin; source ./.zshenv; source ./.zshrc; print $TRACE $VALUE'),
                         ['sco local'])
        self.assertEqual(self.shell('source ./.zshenv; print $TRACE $VALUE', interactive=False), ['o local'])
        (self.home / '.zshrc.local').unlink()
        self.assertEqual(self.shell('source ./.zshrc; print $TRACE $VALUE'), ['c team'])

    def test_provider_export_is_scoped_even_on_failure(self):
        for code in (0, 1):
            self.write('code/dotfiles/.private/antex-providers.env', f'FAKE_PROVIDER=demo\nreturn {code}\n')
            for setting in ('on', 'off'):
                with self.subTest(code=code, setting=setting):
                    result = self.shell(f'''
                        {'setopt' if setting == 'on' else 'unsetopt'} allexport
                        source ./.zshrc
                        print $options[allexport] $FAKE_PROVIDER $parameters[FAKE_PROVIDER]
                    ''')
                    self.assertEqual(result, [f'{setting} demo scalar-export'])

    def test_session_agent_only(self):
        script = 'source ./.zshenv; source ./.zshrc; print -r -- ${SSH_AUTH_SOCK:-none}'
        self.assertEqual(self.shell(script), ['none'])
        with socket.socket(socket.AF_UNIX) as agent:
            inherited = self.home.parent / 'sock'
            agent.bind(str(inherited))
            runtime = self.home / 'ssh-agent.socket'
            runtime.symlink_to(inherited)
            self.assertEqual(self.shell(script, XDG_RUNTIME_DIR=self.home), [str(runtime)])
            skotty = self.home / '.skotty/sock/default.sock'
            skotty.parent.mkdir(parents=True)
            skotty.symlink_to(inherited)
            self.assertEqual(self.shell(script, SSH_AUTH_SOCK='missing'), [str(skotty)])
            self.assertEqual(self.shell(script, SSH_AUTH_SOCK=inherited), [str(inherited)])

    def test_widget_inserts_one_literal_word(self):
        name = './file name; print $HOME'
        words = self.shell('''
            source ./.zshrc
            zle() { :; }
            find() { :; }
            fzf() { print -r -- "$SELECTION"; }
            LBUFFER='open '
            fzf-widget
            words=( ${(z)LBUFFER} )
            print -rl -- "${(@Q)words}"
        ''', SELECTION=name)
        self.assertEqual(words, ['open', name])

    def test_linux_paths_without_optional_tools(self):
        for directory in ('.cargo/bin', '.npm-global/bin', '.python3.9/bin', '.python3.14/bin', 'jdk/bin'):
            (self.home / directory).mkdir(parents=True)
        result = self.shell('OSTYPE=linux-gnu; source ./.zshrc; print -rl -- "$PYTHONPATH" "${path[@]}"',
                            JAVA_HOME=self.home / 'jdk', PYTHONPATH='existing')
        self.assertEqual(result[0], 'existing')
        paths = result[1:]
        self.assertEqual(len(paths), len(set(paths)))
        self.assertEqual(paths[0], str(self.home / 'jdk/bin'))
        for directory in ('.cargo/bin', '.npm-global/bin', '.python3.14/bin'):
            self.assertIn(str(self.home / directory), paths)
        self.assertNotIn(str(self.home / '.python3.9/bin'), paths)
        self.assertNotIn('site-packages', ':'.join(paths))


if __name__ == '__main__':
    unittest.main()
