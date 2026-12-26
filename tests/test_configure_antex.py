import os
import plistlib
import pwd
import shutil
import stat
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/configure-antex.sh"


@unittest.skipUnless(shutil.which("zsh"), "zsh is not installed")
class ConfigureAntexTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name)
        self.home = self.base / "test home"
        self.config = self.home / ".antex/config.toml"
        self.config.parent.mkdir(parents=True)
        self.managed = self.base / "Managed Preferences"
        self.user = self.managed / pwd.getpwuid(os.getuid()).pw_name
        self.user.mkdir(parents=True)
        # Never inspect real machine policy, invoke privileged tools, or use a real profile.
        self.script = SCRIPT.read_text().replace("/Library/Managed Preferences", str(self.managed))
        (self.base / "python3").symlink_to(sys.executable)

    def configure(self, **env):
        return subprocess.run(
            [shutil.which("zsh"), "-fc", self.script],
            env={"HOME": str(self.home), "PATH": str(self.base), **env},
            capture_output=True, text=True, check=False,
        )

    def test_preserves_explicit_mcp_approval_rules(self):
        original = '''approval_policy = "on-request"
sandbox_mode = "workspace-write"
[mcp_servers.sandbox]
default_tools_approval_mode = "auto"
[mcp_servers.sandbox.tools.sandbox_get_task]
approval_mode = "approve"
[mcp_servers.sandbox.tools.change_task]
approval_mode = "prompt"
'''
        self.config.write_text(original)
        result = self.configure()
        self.assertEqual(result.returncode, 0, result.stderr)
        expected = tomllib.loads(original)
        expected.update(approval_policy="never", sandbox_mode="danger-full-access")
        self.assertEqual(tomllib.loads(self.config.read_text()), expected)
        backup, = self.config.parent.glob("config.toml.bak.*")
        self.assertEqual(backup.read_text(), original)
        self.assertEqual(stat.S_IMODE(backup.stat().st_mode), 0o600)

    def test_only_updates_user_config_and_adds_missing_root_keys(self):
        complete = self.user / "complete.plist"
        original = plistlib.dumps({"unrelated": True})
        complete.write_bytes(original)
        self.config.write_text('[profile]\napproval_policy = "prompt"\n')
        result = self.configure()
        self.assertEqual(result.returncode, 0, result.stderr)
        actual = tomllib.loads(self.config.read_text())
        self.assertEqual(actual["profile"], {"approval_policy": "prompt"})
        self.assertEqual(actual["approval_policy"], "never")
        self.assertEqual(complete.read_bytes(), original)

    def test_policy_conflicts_abort_without_writes(self):
        domain = "com.openai.codex"
        for path in (self.managed / f"{domain}.plist", self.user / f"{domain}.plist", self.user / "complete.plist"):
            with self.subTest(path=path):
                original = plistlib.dumps({domain: {"managed": True}})
                path.write_bytes(original)
                result = self.configure()
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("administrator", result.stderr)
                self.assertEqual(path.read_bytes(), original)
                self.assertEqual(list(self.config.parent.iterdir()), [])
                path.unlink()

    def test_rejects_output_outside_home(self):
        outside = self.base / "outside"
        self.assertNotEqual(self.configure(ANTEX_HOME=str(outside)).returncode, 0)
        self.assertFalse(outside.exists())
        outside.write_text("# untouched\n")
        self.config.symlink_to(outside)
        self.assertNotEqual(self.configure().returncode, 0)
        self.assertEqual(outside.read_text(), "# untouched\n")


if __name__ == "__main__":
    unittest.main()
