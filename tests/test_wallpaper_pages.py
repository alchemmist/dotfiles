import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


class WallpaperPagesTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="wallpaper test ")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.pack = self.root / "wallpapers" / "test"
        self.images = self.pack / "images"
        self.preview = self.root / "media" / "wlp-preview" / "test"
        self.readme = self.pack / "README.md"
        self.tools = self.root / "scripts"
        for path in (self.images, self.preview, self.tools):
            path.mkdir(parents=True)
        self.readme.write_text("old gallery")
        (self.images / "a.jpg").write_text("new preview")
        (self.preview / "a.png").write_text("old preview")
        for helper in ("png-radius.sh", "png-shadow.sh"):
            (self.tools / helper).write_text('cp "$1" "$2"\n')
        magick = self.tools / "magick"
        magick.write_text('#!/bin/bash\ncat > "${!#}"\n')
        magick.chmod(0o755)
        self.env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
        self.env.update(REPO_ROOT=str(self.root), PATH=f"{self.tools}:{os.environ['PATH']}")

    def generate(self, *args, single=False, success=True):
        script = "gen-readme-for-wlp.sh" if single else "build-wallpaper-pages.sh"
        result = subprocess.run(
            [SCRIPTS / script, *args],
            cwd=self.pack if single else self.root,
            capture_output=True,
            env=self.env,
            check=False,
        )
        self.assertEqual(result.returncode == 0, success, result.stderr)
        return result.stdout if success else result.stderr

    def snapshot(self):
        return {
            p: (p.read_bytes(), p.stat().st_mtime_ns) if p.is_file() else None
            for p in self.root.rglob("*")
        }

    def test_missing_tool_or_empty_input_preserves_readme(self):
        for command in ("bash", "dirname", "python3"):
            target = sys.executable if command == "python3" else shutil.which(command)
            (self.tools / command).symlink_to(target)
        (self.tools / "magick").unlink()
        self.env["PATH"] = str(self.tools)
        before = self.snapshot()
        self.assertIn(b"ImageMagick", self.generate(single=True, success=False))
        self.assertEqual(self.snapshot(), before)
        (self.images / "a.jpg").unlink()
        before = self.snapshot()
        self.assertIn(b"No images", self.generate(single=True, success=False))
        self.assertEqual(self.snapshot(), before)

    def test_late_failure_preserves_every_output_and_cleans_stage(self):
        (self.images / "b.jpg").write_text("fail")
        (self.tools / "png-shadow.sh").write_text(
            'cp "$1" "$2"\nif grep -q fail "$1"; then exit 7; fi\n'
        )
        before = self.snapshot()
        self.assertIn(b"7", self.generate(single=True, success=False))
        self.assertEqual(self.snapshot(), before)

    def test_duplicate_stems_fail_before_replacing_any_output(self):
        (self.images / "a.PNG").write_text("duplicate")
        before = self.snapshot()
        self.assertIn(b"Duplicate", self.generate(success=False))
        self.assertEqual(self.snapshot(), before)

    def test_refuses_symlinked_preview_directory(self):
        external = self.root / "external"
        self.preview.rename(external)
        self.preview.symlink_to(external, target_is_directory=True)
        before = self.snapshot()
        self.assertIn(b"Invalid directory", self.generate(success=False))
        self.assertEqual(self.snapshot(), before)

    def test_stale_report_is_read_only_and_respects_links_and_covers(self):
        (self.preview.parent / "cover.png").touch()
        (self.preview / "stale.png").touch()
        (self.images / "future.avif").touch()
        (self.preview / "future.png").touch()
        (self.preview / "keep me.png").touch()
        self.readme.write_text('<img src="/media/wlp-preview/test/keep%20me.png">')
        before = self.snapshot()
        self.assertEqual(self.generate("--dry-run"), b"media/wlp-preview/test/stale.png\n")
        self.assertEqual(self.snapshot(), before)

    def test_only_declared_outputs_are_staged_and_second_run_is_a_noop(self):
        (self.images / "b [2].jpg").write_text("new")
        (self.preview / "unrelated.png").write_text("leave alone")
        (self.root / "wallpapers" / "white").mkdir()
        self.generate()
        before = self.snapshot()
        self.generate()
        self.assertEqual(self.snapshot(), before)
        self.assertEqual((self.preview / "a.png").read_text(), "new preview")
        self.assertIn("/media/wlp-preview/test/b%20%5B2%5D.png", self.readme.read_text())
        self.assertEqual((self.preview / "unrelated.png").read_text(), "leave alone")

        def git(*args, data=None):
            return subprocess.run(
                ["git", *args],
                cwd=self.root,
                env=self.env,
                input=data,
                check=True,
                capture_output=True,
            ).stdout

        git("init", "-q")
        git(
            "--literal-pathspecs",
            "add",
            "--pathspec-from-file=-",
            "--pathspec-file-nul",
            data=self.generate("--list-outputs"),
        )
        self.assertEqual(
            git("ls-files").splitlines(),
            [
                b"media/wlp-preview/test/a.png",
                b"media/wlp-preview/test/b [2].png",
                b"wallpapers/test/README.md",
            ],
        )

    @unittest.skipUnless(shutil.which("magick"), "requires ImageMagick 7")
    def test_real_previews_are_reproducible_without_png_timestamps(self):
        self.env["PATH"] = os.environ["PATH"]
        for script in ("png-radius.sh", "png-shadow.sh"):
            shutil.copyfile(SCRIPTS / script, self.tools / script)
        subprocess.run(["magick", "-size", "12x12", "xc:green", self.images / "a.jpg"], check=True)
        self.generate()
        data = (self.preview / "a.png").read_bytes()
        self.assertTrue(data.startswith(b"\x89PNG"))
        self.assertNotIn(b"tIME", data)
        self.assertNotIn(b"date:timestamp", data)
        before = self.snapshot()
        self.generate()
        self.assertEqual(self.snapshot(), before)
