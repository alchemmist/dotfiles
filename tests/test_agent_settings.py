import json
import runpy
import shutil
import stat
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/sync-agent-settings.py"


class AgentSettingsTest(unittest.TestCase):
    def test_capture_and_render_preserve_private_settings(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            repo = base / "repo"
            home = base / "home"
            repo.mkdir()
            expected = {}
            for agent in ("antex", "codex", "claude"):
                source = home / ("." + agent) / "settings.json"
                source.parent.mkdir(parents=True)
                settings = {
                    "theme": "dark",
                    "hooks": {"Stop": []},
                    "env": {"ANTHROPIC_AUTH_TOKEN": "private-test-value", "DISABLE_TELEMETRY": "1"},
                }
                source.write_text(json.dumps(settings))
                expected[agent] = settings
            for mode in ("capture", "render"):
                result = subprocess.run(
                    [sys.executable, str(SCRIPT), mode, "--root", str(repo), "--home", str(home)],
                    capture_output=True,
                    text=True,
                    check=True,
                )
                self.assertNotIn("private-test-value", result.stdout + result.stderr)
            for agent, settings in expected.items():
                public = repo / agent / "settings.public.json"
                runtime = repo / ".private/agent-settings" / agent / "settings.json"
                self.assertNotIn("private-test-value", public.read_text())
                self.assertNotIn("ANTHROPIC_AUTH_TOKEN", public.read_text())
                self.assertEqual(json.loads(runtime.read_text()), settings)
                self.assertEqual(stat.S_IMODE(runtime.stat().st_mode), 0o600)
            self.assertEqual(stat.S_IMODE((repo / ".private").stat().st_mode), 0o700)

    @unittest.skipUnless(shutil.which("dotter"), "Dotter is not installed")
    def test_hook_directory_survives_redeployment(self):
        config = tomllib.loads((ROOT / ".dotter/global.toml").read_text())
        mapping = config["agents"]["files"]["antex/hooks"]
        self.assertFalse(mapping["recurse"])
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory).resolve()
            source = base / "source"
            source.mkdir()
            guard = source / "guard.py"
            guard.write_text("pass\n")
            target = base / "hooks"
            target.symlink_to(source, target_is_directory=True)
            global_config = base / "global.toml"
            global_config.write_text(
                "[check.files]\n" + json.dumps(str(source))
                + " = { target = " + json.dumps(str(target))
                + ', type = "symbolic", recurse = false }\n'
            )
            local_config = base / "local.toml"
            local_config.write_text('packages = ["check"]\n')
            command = [
                "dotter", "--global-config", str(global_config),
                "--local-config", str(local_config),
                "--cache-file", str(base / "cache.toml"),
                "--cache-directory", str(base / "cache"),
                "--pre-deploy", str(base / "no-pre"),
                "--post-deploy", str(base / "no-post"), "deploy",
            ]
            for existing in (True, False):
                if not existing:
                    target.unlink()
                subprocess.run(command, capture_output=True, text=True, check=True)
                self.assertTrue(target.is_symlink())
                self.assertFalse(guard.is_symlink())
                self.assertEqual(guard.read_text(), "pass\n")

    def test_render_rejects_secret_in_public_config(self):
        with tempfile.TemporaryDirectory() as directory:
            repo = Path(directory)
            public = repo / "claude/settings.public.json"
            public.parent.mkdir()
            public.write_text(json.dumps({"env": {"ANTHROPIC_AUTH_TOKEN": "private-test-value"}}))
            result = subprocess.run(
                [sys.executable, str(SCRIPT), "render", "--root", str(repo), "--home", str(repo / "home")],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertNotIn("private-test-value", result.stdout + result.stderr)
            self.assertFalse((repo / ".private/agent-settings/claude/settings.json").exists())


class AgentSettingsSafetyTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.repo = Path(temporary.name) / "repo"
        self.home = Path(temporary.name) / "test home"
        self.source = self.home / ".claude/settings.json"
        self.source.parent.mkdir(parents=True)
        self.public = self.repo / "claude/settings.public.json"
        self.public.parent.mkdir(parents=True)
        self.private = self.repo / ".private/agent-settings/claude/secrets.json"
        self.runtime = self.private.with_name("settings.json")

    def sync(self, *args, success=True):
        result = subprocess.run(
            [sys.executable, str(SCRIPT), *args, "--root", str(self.repo), "--home", str(self.home)],
            capture_output=True, text=True, check=False,
        )
        self.assertNotIn("fake-secret", result.stdout + result.stderr)
        self.assertEqual(result.returncode == 0, success, result.stderr)
        return result.stderr

    def test_unknown_or_unreviewed_settings_abort_entire_capture(self):
        first = self.home / ".antex/settings.json"
        first.parent.mkdir()
        first.write_text('{"theme": "dark"}')
        self.public.write_text('{"theme": "light"}')
        command = {"type": "command", "command": "echo fake-secret"}
        for settings in (
            {"CREDENTIAL": "fake-secret"},
            {"mcpServers": {"api": {"headers": {"Authorization": "Bearer fake-secret"}}}},
            {"hooks": {"Stop": [{"hooks": [command]}]}},
            {"statusLine": command},
            {"theme": "fake-secret"},
            {"env": {"DISABLE_TELEMETRY": "fake-secret"}},
            {"env": {"ANTHROPIC_BASE_URL": "https://example.test/?token=fake-secret"}},
            {"env": {"nested": {"Authorization": "fake-secret"}}},
        ):
            with self.subTest(settings=settings):
                self.source.write_text(json.dumps(settings))
                self.sync("capture", success=False)
                self.assertEqual(self.public.read_text(), '{"theme": "light"}')
                self.assertFalse((self.repo / "antex").exists())
                self.assertFalse((self.repo / ".private").exists())

    def test_reviewed_settings_round_trip_but_changed_commands_need_review(self):
        settings = json.loads((ROOT / "claude/settings.public.json").read_text())
        self.public.write_text(json.dumps(settings))
        self.sync("render")
        self.assertEqual(json.loads(self.runtime.read_text()), settings)
        self.source.write_bytes(self.runtime.read_bytes())
        self.sync("capture")
        settings["statusLine"]["command"] = "echo fake-secret"
        self.source.write_text(json.dumps(settings))
        self.sync("capture", success=False)
        self.assertNotIn("fake-secret", self.public.read_text())

    def test_private_by_default_and_removal_requires_confirmation_and_backup(self):
        settings = {"env": {"CREDENTIAL": "fake-secret", "OTHER": "another-fake-secret"}}
        self.source.write_text(json.dumps(settings))
        self.sync("capture")
        self.assertEqual(json.loads(self.public.read_text()), {"env": {}})
        self.assertEqual(json.loads(self.private.read_text()), settings)
        self.source.write_text('{"theme": "dark", "env": {}}')
        error = self.sync("capture", success=False)
        for name in ("CREDENTIAL", "OTHER", "--allow-secret-removal"):
            self.assertIn(name, error)
        self.assertEqual(json.loads(self.public.read_text()), {"env": {}})
        self.assertEqual(json.loads(self.private.read_text()), settings)
        self.sync("capture", "--allow-secret-removal")
        backup, = self.private.parent.glob("secrets.json.bak.*")
        self.assertEqual(json.loads(backup.read_text()), settings)
        self.assertEqual(stat.S_IMODE(backup.stat().st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(backup.parent.stat().st_mode), 0o700)
        self.assertEqual(json.loads(self.private.read_text()), {"env": {}})

    def test_render_distinguishes_new_from_existing_or_damaged_profiles(self):
        self.public.write_text('{"theme": "dark"}')
        self.source.write_text('{"env": {"CREDENTIAL": "fake-secret"}}')
        self.sync("render", success=False)
        self.assertFalse(self.runtime.exists())
        self.source.unlink()
        self.sync("render")
        self.assertEqual(json.loads(self.private.read_text()), {"env": {}})
        self.private.unlink()
        self.runtime.write_text("untouched")
        error = self.sync("render", success=False)
        self.assertIn("secrets.json", error)
        self.assertEqual(self.runtime.read_text(), "untouched")

    def test_failed_first_private_write_does_not_block_render_retry(self):
        write_json = runpy.run_path(str(SCRIPT))["write_json"]
        with patch("os.replace", side_effect=OSError("injected failure")), self.assertRaises(OSError):
            write_json(self.private, {"env": {}}, private=True)
        self.public.write_text('{"theme": "dark"}')
        self.sync("render")
        self.assertEqual(json.loads(self.runtime.read_text())["theme"], "dark")

    def test_failed_replace_cleans_unique_temporary_and_allows_retry(self):
        write_json = runpy.run_path(str(SCRIPT))["write_json"]
        stale = self.public.with_suffix(".json.tmp")
        stale.write_text("stale")
        self.public.write_text("original")
        with patch("os.replace", side_effect=OSError("injected failure")), self.assertRaises(OSError):
            write_json(self.public, {"theme": "dark"})
        self.assertEqual(set(self.public.parent.iterdir()), {stale, self.public})
        self.assertEqual(self.public.read_text(), "original")
        write_json(self.public, {"theme": "dark"})
        self.assertEqual(json.loads(self.public.read_text()), {"theme": "dark"})
        self.assertEqual(stale.read_text(), "stale")


if __name__ == "__main__":
    unittest.main()
