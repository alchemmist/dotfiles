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


class Contracts(unittest.TestCase):
    def test_public_bundle_contains_only_palettes(self):
        self.assertEqual(set(CONFIG['community']), {'files'})
        palette_files = {
            'alacritty/themes/moss-dark.toml', 'alacritty/themes/moss-light.toml',
            'kitty/gruvbox.conf', 'kitty/mocha.conf', 'helix/themes/nothing.toml',
        }
        self.assertEqual(CONFIG['community']['files'], {p: '~/.config/' + p for p in palette_files})
        for name in ('community', 'layered'):
            preset = tomllib.loads((DOTTER / f'{name}.toml').read_text())
            for package in preset['packages']:
                self.assertIn(package, ('community', 'alacritty', 'kitty'))
                self.assertNotIn('depends', CONFIG[package])

    def test_standalone_terminal_retains_padding_and_shift_enter(self):
        config = tomllib.loads((ROOT / 'alacritty/alacritty.toml').read_text())
        self.assertEqual(config['window']['padding'], {'x': 12, 'y': 8})
        bindings = config['keyboard']['bindings']
        self.assertIn({'key': 'Return', 'mods': 'Shift', 'chars': '\x1b[13;2u'}, bindings)
        local = tomllib.loads((ROOT / 'examples/local/alacritty.toml').read_text())
        self.assertNotIn('keyboard', local)
        self.assertEqual(local['general']['import'], ['~/.config/alacritty/upstream.toml'])


class Sandbox(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve() / 'test checkout'
        self.home = self.root.parent / 'empty home'
        self.home.mkdir()
        self.root.mkdir()
        self.env = {'HOME': str(self.home), 'PATH': os.environ['PATH'], 'GIT_CONFIG_NOSYSTEM': '1'}

    def command(self, *args):
        return subprocess.run(args, cwd=self.root, env=self.env, text=True, capture_output=True,
                              stdin=subprocess.DEVNULL, check=True, timeout=15).stdout


@unittest.skipUnless(shutil.which('dotter'), 'Dotter required')
class RealDeploy(Sandbox):
    def setUp(self):
        super().setUp()
        for folder in ('alacritty', 'kitty', 'helix'):
            shutil.copytree(ROOT / folder, self.root / folder)
        self.dotter = self.root / '.dotter'
        self.dotter.mkdir()
        for name in ('global.toml', 'pre_deploy.sh', 'post_deploy.sh'):
            shutil.copy2(DOTTER / name, self.dotter)
        self.config = self.home / '.config'

    def deploy(self, preset):
        shutil.copy2(DOTTER / f'{preset}.toml', self.dotter / 'local.toml')
        self.command('dotter', '--noconfirm', 'deploy')

    def test_community_does_not_replace_user_files(self):
        files = ['.gitconfig', '.ssh/config', '.zshrc', '.tmux.conf', '.config/kitty/kitty.conf',
                 '.config/alacritty/alacritty.toml', '.config/helix/config.toml']
        for name in files:
            path = self.home / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('mine')
        for _ in range(2):
            self.deploy('community')
            links = {str(p.relative_to(self.config)) for p in self.home.rglob('*') if p.is_symlink()}
            self.assertEqual(links, set(CONFIG['community']['files']))
        self.command('dotter', '--noconfirm', 'undeploy')
        for name in files:
            self.assertEqual((self.home / name).read_text(), 'mine')

    def test_local_files_survive_upstream_edit_redeploy_and_undeploy(self):
        for example in (ROOT / 'examples/local').iterdir():
            dest = self.config / example.stem / example.name
            dest.parent.mkdir(parents=True)
            shutil.copy2(example, dest)
        self.deploy('layered')
        for app, ext in (('alacritty', 'toml'), ('kitty', 'conf')):
            source = self.root / app / f'{app}.{ext}'
            source.write_text(source.read_text() + '\n# changed upstream\n')
            link = self.config / app / f'upstream.{ext}'
            self.assertTrue(link.samefile(source))
            self.assertIn('changed upstream', link.read_text())
        self.deploy('layered')
        self.command('dotter', '--noconfirm', 'undeploy')
        for example in (ROOT / 'examples/local').iterdir():
            local = self.config / example.stem / example.name
            self.assertFalse(local.is_symlink())
            self.assertEqual(local.read_bytes(), example.read_bytes())

    def test_mixed_setup_keeps_local_languages_and_inherits_the_rest(self):
        languages = self.config / 'helix/languages.toml'
        languages.parent.mkdir(parents=True)
        languages.write_text('# local servers')
        (self.dotter / 'local.toml').write_text(
            'packages = ["helix"]\n[files]\n"helix/languages.toml" = "~/.config/helix/languages.upstream.toml"\n'
        )
        for _ in range(2):
            self.command('dotter', '--noconfirm', 'deploy')
            self.assertEqual(languages.read_text(), '# local servers')
            self.assertTrue(languages.with_name('languages.upstream.toml').samefile(self.root / 'helix/languages.toml'))
            self.assertTrue(languages.with_name('config.toml').samefile(self.root / 'helix/config.toml'))

    def test_single_app_needs_no_owner_packages(self):
        (self.dotter / 'local.toml').write_text('packages = ["alacritty"]')
        self.command('dotter', '--noconfirm', 'deploy')
        self.assertEqual(list(self.home.iterdir()), [self.config])
        self.assertEqual(list(self.config.iterdir()), [self.config / 'alacritty'])
        self.assertTrue((self.config / 'alacritty/alacritty.toml').samefile(self.root / 'alacritty/alacritty.toml'))


class UpdateReview(Sandbox):
    def test_preview_identifies_live_paths_but_never_merges(self):
        def git(*args):
            return self.command('git', '-c', 'user.name=Test', '-c', 'user.email=test@example.org', *args)

        git('init', '-q', '-b', 'main')
        tool = self.root / 'tools/dotfiles-updates.py'
        tool.parent.mkdir()
        shutil.copy2(ROOT / 'tools/dotfiles-updates.py', tool)
        cache = self.root / '.dotter/cache.toml'
        cache.parent.mkdir()
        cache.write_text('[symlinks]\n"kitty/kitty.conf" = "private-destination"\n'
                         'scripts = "other-private-destination"\n[templates]\n"file.hbs" = "secret-target"\n')
        git('add', '.')
        git('commit', '-qm', 'base')
        git('switch', '-qc', 'incoming')
        for name in ('kitty/kitty.conf', 'scripts/new file', 'scripts2/not-live', 'file.hbs', '.dotter/post_deploy.sh'):
            path = self.root / name
            path.parent.mkdir(exist_ok=True)
            path.write_text('private-content')
        git('add', '.')
        git('commit', '-qm', 'update')
        git('switch', '-q', 'main')
        (self.root / 'my config').write_text('local edit')
        before = git('status', '--porcelain')
        head = git('rev-parse', 'HEAD')
        report = self.command(sys.executable, tool, 'incoming')
        self.assertIn('0 local, 1 incoming', report)
        self.assertIn('Local edits detected', report)
        self.assertIn('immediately) (2)', report)
        self.assertIn('Rendered template (1)', report)
        self.assertIn('Deployment rules or hooks (1)', report)
        self.assertIn('Other (1)', report)
        self.assertNotIn('private-', report)
        self.assertNotIn('secret-target', report)
        self.assertEqual(git('rev-parse', 'HEAD'), head)
        self.assertEqual(git('status', '--porcelain'), before)
