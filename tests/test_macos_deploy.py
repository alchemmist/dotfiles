import importlib.util
import io
import json
import os
import plistlib
import shutil
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('deploy_macos', ROOT / 'scripts/deploy-macos.py')
MACOS = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MACOS)


class MacosDeployTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which('dotter'), 'Dotter is required for the first-deploy integration test')
    def test_dotter_first_deploy_generates_private_settings_before_rendering(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = '.dotter/templates/antex-settings.json.hbs'
            (root / source).parent.mkdir(parents=True)
            shutil.copy2(ROOT / source, root / source)
            (root / 'global.toml').write_text(
                '[test.files]\n"' + source + '" = {target="' + str(root / 'settings.json') + '", type="template"}\n'
            )
            (root / 'local.toml').write_text('packages=["test"]\n')
            (root / 'generate.py').write_text(
                'from pathlib import Path\n'
                'path = Path(".private/agent-settings/antex/settings.json")\n'
                'path.parent.mkdir(parents=True)\n'
                'path.write_text(\'{"literal":"{{not-a-template}}"}\\n\')\n'
            )
            (root / 'pre.sh').write_text('#!/bin/sh\nset -eu\npython3 generate.py\n')
            (root / 'pre.sh').chmod(0o700)
            self.assertFalse((root / '.private').exists())
            result = subprocess.run([
                shutil.which('dotter'), '--global-config', 'global.toml', '--local-config', 'local.toml',
                '--cache-file', str(root / 'cache.toml'), '--cache-directory', str(root / 'cache'),
                '--pre-deploy', 'pre.sh', '--post-deploy', str(root / 'absent-hook'), 'deploy',
            ], cwd=root, capture_output=True, text=True, check=False)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual((root / 'settings.json').read_text().strip(), '{"literal":"{{not-a-template}}"}')

    def test_render_uses_destination_home_and_preserves_public_templates(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for source, _ in MACOS.LAUNCH_AGENTS:
                destination = root / source
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(ROOT / source, destination)
            home = root / 'different user'
            MACOS.render(root, home)
            outputs = root / '.private/macos/launchagents'
            arc = plistlib.loads((outputs / 'org.alchemmist.arcadia-mount.plist').read_bytes())
            self.assertEqual(arc['WorkingDirectory'], str(home))
            self.assertEqual(arc['ProgramArguments'][-1], str(home / 'scripts/mount-arcadia-at-login.zsh'))
            self.assertEqual(arc['KeepAlive'], {'SuccessfulExit': False})
            self.assertEqual((root / MACOS.LAUNCH_AGENTS[0][0]).read_bytes(), (ROOT / MACOS.LAUNCH_AGENTS[0][0]).read_bytes())
            before = {p.name: p.stat().st_mtime_ns for p in outputs.iterdir()}
            MACOS.render(root, home)
            self.assertEqual(before, {p.name: p.stat().st_mtime_ns for p in outputs.iterdir()})

    def test_desktop_setup_does_not_restart_existing_mount_or_services(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            agents = home / 'Library/LaunchAgents'
            agents.mkdir(parents=True)
            for _, label in MACOS.LAUNCH_AGENTS:
                (agents / (label + '.plist')).write_bytes(plistlib.dumps({'Label': label}))
            calls = []

            def run(command, **kwargs):
                calls.append(command)
                return subprocess.CompletedProcess(command, 0)

            with (patch.object(MACOS, 'HOME_DIR', home), patch.object(MACOS.subprocess, 'run', side_effect=run),
                  redirect_stderr(io.StringIO()) as err, redirect_stdout(io.StringIO())):
                MACOS.configure_desktop()
            self.assertIn('loaded version unknown', err.getvalue())
            self.assertTrue(any(command[:3] == ['/usr/bin/defaults', 'write', 'com.apple.finder'] for command in calls))
            self.assertFalse(any('bootstrap' in command or 'bootout' in command or 'kill' in command for command in calls))
            self.assertEqual((home / '.local/state/arcadia-mount/stderr.log').stat().st_mode & 0o777, 0o600)

    def test_cursor_attribution_overlay_preserves_existing_cli_config(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            home = root / 'home'
            (root / 'cursor').mkdir()
            (root / 'cursor/cli-config.json').write_text(
                '{"attribution": {"attributeCommitsToAgent": false, "attributePRsToAgent": false}}\n'
            )
            config = home / '.cursor/cli-config.json'
            config.parent.mkdir(parents=True)
            config.write_text('{"authInfo": {"email": "kept@example.com"}, "attribution": {"attributeCommitsToAgent": true}}\n')
            MACOS.apply_cursor_attribution(root, home)
            stored = json.loads(config.read_text())
            self.assertEqual(stored['authInfo']['email'], 'kept@example.com')
            self.assertFalse(stored['attribution']['attributeCommitsToAgent'])
            self.assertFalse(stored['attribution']['attributePRsToAgent'])
            before = config.read_text()
            MACOS.apply_cursor_attribution(root, home)
            self.assertEqual(config.read_text(), before)


class MacosProfileTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.home = Path(temporary.name) / 'new user'
        self.home.mkdir()
        self.enterContext(patch.object(MACOS, 'HOME_DIR', self.home))
        self.enterContext(patch.dict(os.environ, {'ARCADIA_ROOT': str(self.home / 'arcadia'), 'IDP_MCP_TOKEN': ''}))
        self.enterContext(patch.object(MACOS.sys, 'platform', 'darwin'))
        self.out = self.enterContext(redirect_stdout(io.StringIO()))
        self.err = self.enterContext(redirect_stderr(io.StringIO()))
        self.run = self.enterContext(patch.object(MACOS.subprocess, 'run'))
        self.run.return_value = subprocess.CompletedProcess([], 0, stdout='1')
        self.agents = self.home / 'Library/LaunchAgents'
        self.token = self.home / '.mcp/token'

    def invoke(self, *args):
        with patch.object(MACOS.sys, 'argv', ['deploy-macos.py', *args]):
            return MACOS.main()

    def write_plist(self, label, args):
        self.agents.mkdir(parents=True, exist_ok=True)
        path = self.agents / (label + '.plist')
        path.write_bytes(plistlib.dumps({'Label': label, 'ProgramArguments': args}))

    def test_personal_ignores_stale_work_plist_and_needs_no_corporate_checkout(self):
        for _, label in MACOS.LAUNCH_AGENTS:
            self.write_plist(label, ['/bin/true'])
        with patch.object(MACOS, 'configure_agents') as configure:
            self.assertEqual(self.invoke('apply', '--profile', 'personal'), 0, self.err.getvalue())
            configure.assert_not_called()
        self.assertNotIn(MACOS.ARC_LABEL, str(self.run.call_args_list))
        self.assertNotIn('write', str(self.run.call_args_list))
        self.assertFalse((self.home / '.local/state/arcadia-mount').exists())
        self.assertTrue((self.home / '.cursor/cli-config.json').exists())
        self.assertIn('Completed: Cursor', self.out.getvalue())

    def test_work_preflight_rejects_missing_checkout_then_blank_token_before_changes(self):
        self.assertEqual(self.invoke('apply', '--profile', 'work'), 1)
        self.assertIn('Arcadia', self.err.getvalue())
        catalog = self.home / 'arcadia/zootopia/analytics/ml/stefania/agent-core/references/skills-catalog.md'
        catalog.parent.mkdir(parents=True)
        catalog.touch()
        (self.home / 'arcadia/ya').touch(mode=0o700)
        os.environ['IDP_MCP_TOKEN'] = '   \t'
        self.assertEqual(self.invoke('apply', '--profile', 'work'), 1)
        self.assertIn('IDP_MCP_TOKEN', self.err.getvalue())
        self.run.assert_not_called()
        self.assertFalse(self.token.parent.exists())
        self.assertFalse((self.home / '.cursor').exists())
        os.environ['IDP_MCP_TOKEN'] = 'private-test-value'
        self.assertEqual(self.invoke('preflight', '--profile', 'work'), 0)
        self.assertFalse(self.token.parent.exists())
        self.assertNotIn('private-test-value', self.out.getvalue() + self.err.getvalue())

    def test_token_repairs_permissions_and_skips_valid_private_file(self):
        self.token.parent.mkdir()
        self.token.write_text('   \n')
        self.token.chmod(0o644)
        with self.assertRaises(RuntimeError):
            MACOS.ensure_token()
        os.environ['IDP_MCP_TOKEN'] = '  private-test-value  '
        MACOS.ensure_token()
        self.assertEqual(self.token.read_text(), 'private-test-value\n')
        self.assertEqual(self.token.stat().st_mode & 0o777, 0o600)
        self.token.chmod(0o644)
        os.environ['IDP_MCP_TOKEN'] = ''
        MACOS.ensure_token()
        self.assertEqual(self.token.stat().st_mode & 0o777, 0o600)
        before = self.token.stat().st_ino
        MACOS.ensure_token()
        self.assertEqual(self.token.stat().st_ino, before)

    def test_token_does_not_follow_links_or_truncate_on_failure(self):
        self.token.parent.mkdir()
        outside = self.home / 'other'
        outside.write_text('unchanged')
        self.token.symlink_to(outside)
        with self.assertRaises(RuntimeError):
            MACOS.ensure_token()
        self.assertEqual(outside.read_text(), 'unchanged')
        self.token.unlink()
        self.token.write_text(' \t')
        os.environ['IDP_MCP_TOKEN'] = 'private-test-value'
        with patch.object(MACOS.os, 'replace', side_effect=OSError('injected write failure')), self.assertRaises(OSError):
            MACOS.ensure_token()
        self.assertEqual(self.token.read_text(), ' \t')
        self.assertEqual(list(self.token.parent.iterdir()), [self.token])

    def test_changed_plist_warns_until_explicit_reload_of_one_label(self):
        label = 'org.alchemmist.hammerspoon'
        self.write_plist(label, ['/bin/true'])
        self.run.return_value = subprocess.CompletedProcess([], 1)
        MACOS.register('personal', label)
        self.run.reset_mock()
        self.run.return_value = subprocess.CompletedProcess([], 0)
        MACOS.register('personal', label)
        self.assertEqual(self.err.getvalue(), '')
        self.write_plist(label, ['/bin/false'])
        MACOS.register('personal', label)
        self.assertIn('plist changed', self.err.getvalue())
        self.assertIn(f'reload --profile personal --label {label}', self.err.getvalue())
        self.assertEqual([call.args[0][1] for call in self.run.call_args_list], ['print', 'print'])
        self.run.reset_mock()
        self.assertEqual(self.invoke('reload', '--profile', 'personal', '--label', label), 0)
        self.assertEqual([call.args[0][1] for call in self.run.call_args_list], ['print', 'bootout', 'bootstrap'])
        with self.assertRaises(SystemExit):
            self.invoke('reload', '--profile', 'personal', '--label', MACOS.ARC_LABEL)


if __name__ == '__main__':
    unittest.main()
