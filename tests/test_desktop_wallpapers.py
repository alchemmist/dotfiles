import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RANDOM = "swww_random.sh"
SELECT = "wallpaper_pack_selector.sh"


class DesktopWallpaperTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        self.home = base / "test home"
        self.repo = base / "checkout"
        scripts = self.repo / "scripts"
        scripts.mkdir(parents=True)
        for name in (RANDOM, SELECT):
            shutil.copy2(ROOT / "scripts" / name, scripts)
        self.root = self.home / "Pictures/wallpapers"
        self.nature = self.root / "nature/images"
        self.nature.mkdir(parents=True)
        self.scripts = self.home / "scripts"
        self.scripts.mkdir()
        for name in (RANDOM, SELECT):
            (self.scripts / name).symlink_to(scripts / name)

        self.state = base / "custom state"
        self.current = self.state / "wallpapers/current-wallpaper"
        self.log = self.home / "awww.log"
        self.env = {
            "HOME": str(self.home),
            "XDG_STATE_HOME": str(self.state),
            "PATH": f"{self.scripts}:/usr/bin:/bin",
        }
        self.stub("fzf", 'cat > "$HOME/choices"; echo "$PACK"; exit "${FZF_EXIT:-0}"')
        self.stub("awww", 'echo "$1 $2" >> "$HOME/awww.log"; exit "${AWWW_EXIT:-0}"')

    def stub(self, name, command):
        path = self.scripts / name
        path.write_text(f"#!/bin/sh\n{command}\n")
        path.chmod(0o755)

    def invoke(self, script, expected=0, **env):
        result = subprocess.run(
            [self.scripts / script],
            cwd=self.home,
            env={**self.env, **env},
            capture_output=True,
            text=True,
            check=False,
            timeout=5,
        )
        self.assertEqual(result.returncode, expected, result.stderr)
        return result.stdout.strip()

    def test_select_and_reuse_pack_without_editing_deployed_files(self):
        pack = "space & stars"
        image = self.root / pack / "images/night sky.JPG"
        image.parent.mkdir(parents=True)
        image.touch()
        (self.nature / "other.png").touch()
        (self.root / "not a pack").mkdir()
        self.invoke(SELECT, PACK=pack)
        self.assertEqual(
            (self.home / "choices").read_text().splitlines(), ["nature", pack]
        )
        self.assertEqual(self.current.readlink(), image)
        self.invoke(RANDOM)
        self.assertEqual(self.log.read_text().splitlines(), [f"img {image}"] * 2)
        self.assertFalse((self.root / "current-wallpaper").is_symlink())
        for name in (SELECT, RANDOM):
            self.assertEqual(
                (self.scripts / name).read_bytes(),
                (ROOT / "scripts" / name).read_bytes(),
            )

    def test_cancel_or_empty_selection_is_a_noop(self):
        (self.nature / "image.png").touch()
        self.invoke(SELECT, PACK="nature", FZF_EXIT="130")
        self.invoke(SELECT, PACK="")
        self.assertFalse(self.state.exists())
        self.assertFalse(self.log.exists())

    def test_unexpected_selection_cannot_escape_the_pack_directory(self):
        outside = self.root.parent / "outside/images"
        outside.mkdir(parents=True)
        (outside / "photo.png").touch()
        self.invoke(SELECT, PACK="../outside", expected=1)
        self.assertFalse(self.log.exists())
        self.assertFalse(self.current.is_symlink())

    def test_failed_apply_does_not_change_pack_or_link(self):
        old = self.nature / "old.png"
        old.touch()
        self.invoke(RANDOM)
        other = self.root / "other/images/new.png"
        other.parent.mkdir(parents=True)
        other.touch()
        self.invoke(SELECT, expected=42, PACK="other", AWWW_EXIT="42")
        self.assertEqual(self.current.readlink(), old)
        self.invoke(RANDOM)
        self.assertEqual(
            self.log.read_text().splitlines(),
            [f"img {old}", f"img {other}", f"img {old}"],
        )

    def test_empty_pack_ignores_non_images_and_unrelated_links(self):
        ignored = self.nature.parent / "outside.png"
        ignored.touch()
        (self.nature / "README.md").touch()
        (self.nature / "link.png").symlink_to(ignored)
        (self.nature / "folder.jpg").mkdir()
        self.invoke(RANDOM, expected=1)
        self.assertFalse(self.log.exists())
        self.assertFalse(self.current.is_symlink())

    def test_recursive_dotter_links_and_default_xdg_state(self):
        original = self.repo / "wallpapers/nature/images/forest.jpeg"
        original.parent.mkdir(parents=True)
        original.touch()
        deployed = self.nature / original.name
        deployed.symlink_to(original)
        del self.env["XDG_STATE_HOME"]
        self.invoke(RANDOM)
        self.assertEqual(
            (self.home / ".local/state/wallpapers/current-wallpaper").readlink(),
            deployed,
        )

    def test_session_supplies_state_path_to_hyprlock(self):
        self.stub("tdm.sh", 'echo "$XDG_STATE_HOME"')
        session = ROOT / "wlinitrc/wlinitrc"
        self.assertEqual(self.invoke(session), str(self.state))
        self.assertEqual(
            self.invoke(session, XDG_STATE_HOME=""), str(self.home / ".local/state")
        )
        lock = (ROOT / "hypr/hyprlock.conf").read_text()
        self.assertIn("path = $XDG_STATE_HOME/wallpapers/current-wallpaper", lock)

    def test_desktop_commands_point_to_deployed_scripts(self):
        hypr = (ROOT / "hypr/hyprland.conf").read_text()
        waybar = (ROOT / "waybar/hypr-config.json").read_text()
        sway = (ROOT / "sway/config").read_text()
        for config in (hypr, waybar):
            self.assertIn(
                f"kitty --title wallpaper_pack_selector ~/scripts/{SELECT}", config
            )
        self.assertRegex(
            hypr, r"(?m)^bind = , F12, exec, ~/scripts/macos-screenshot\.sh$"
        )
        self.assertNotIn("sway_init_workspaces.sh", sway)
        self.assertNotIn("Frame 3.png", sway)
        self.assertNotIn("/home/", hypr + waybar + sway)
