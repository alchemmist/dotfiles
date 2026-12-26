import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


class WrapperTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.source = self.root / "source tree"
        self.source.mkdir()
        self.bin = self.root / "bin"
        self.bin.mkdir()
        self.log = self.root / "log"
        self.env = {
            "HOME": str(self.root),
            "PATH": f"{self.bin}:/usr/bin:/bin",
            "LOG": str(self.log),
        }

    def stub(self, name, body):
        path = self.bin / name
        path.write_text(f'#!/bin/sh\necho "{name} $*" >> "$LOG"\n{body}\n')
        path.chmod(0o700)

    def invoke(self, script, *args, status=0, **env):
        result = subprocess.run(
            [SCRIPTS / script, *args],
            cwd=self.source,
            env={**self.env, **env},
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        self.assertEqual(result.returncode, status, result.stderr)


class DockerTest(WrapperTest):
    def setUp(self):
        super().setUp()
        self.stub("docker", 'exit "${DOCKER_STATUS:-0}"')
        self.stub("sudo", 'exec "$@"')
        self.stub(
            "systemctl",
            '''
if [ "$1" = is-active ]; then exit "${ACTIVE_STATUS:-3}"; fi
exit "${START_STATUS:-0}"''',
        )

    def test_version_never_contacts_systemctl(self):
        self.invoke("docker.sh", "--version")
        self.assertEqual(self.log.read_text().splitlines(), ["docker --version"])

    def test_explicit_start_does_not_list_or_stop_containers(self):
        self.invoke("docker.sh", "--start-service", "run", "example")
        self.assertEqual(
            self.log.read_text().splitlines(),
            [
                "systemctl is-active --quiet docker",
                "sudo systemctl start docker",
                "systemctl start docker",
                "docker run example",
            ],
        )

    def test_service_errors_propagate(self):
        self.invoke("docker.sh", "--start-service", "ps", status=9, START_STATUS="9")
        self.assertNotIn("docker ps", self.log.read_text())
        self.log.unlink()
        self.invoke("docker.sh", "--start-service", "ps", status=4, ACTIVE_STATUS="4")
        self.assertEqual(
            self.log.read_text().splitlines(), ["systemctl is-active --quiet docker"]
        )

    def test_stop_requires_explicit_project_and_propagates_errors(self):
        for args in ([], [""], ["-x"], ["one", "two"]):
            self.invoke("docker.sh", "--stop-project", *args, status=2)
        self.assertFalse(self.log.exists())
        self.invoke("docker.sh", "--stop-project", "app-1", DOCKER_STATUS="7", status=7)
        self.assertEqual(
            self.log.read_text().splitlines(),
            ["docker compose --project-name app-1 stop"],
        )


class CopierTest(WrapperTest):
    def setUp(self):
        super().setUp()
        (self.bin / "python3").symlink_to(sys.executable)
        self.dest = self.root / "new export"
        for folder in ("one", "two words", ".git", ".private"):
            path = self.source / folder
            path.mkdir()
            (path / "config.json").write_text(folder)

    def test_explicit_files_only_preserve_paths(self):
        (self.source / "link").symlink_to("one/config.json")
        self.invoke(
            "simlink-copier.sh",
            self.dest,
            "one/config.json",
            "two words/config.json",
            "link",
        )
        files = {
            str(p.relative_to(self.dest)): p.read_text()
            for p in self.dest.rglob("*")
            if p.is_file()
        }
        self.assertEqual(
            files,
            {
                "one/config.json": "one",
                "two words/config.json": "two words",
                "link": "one",
            },
        )
        self.assertFalse((self.dest / "link").is_symlink())

    def test_unsafe_source_fails_whole_preflight(self):
        (self.root / "outside").write_text("private")
        (self.source / "link").symlink_to("../outside")
        (self.source / "hidden").symlink_to(".private/config.json")
        (self.source / "alias").symlink_to("..")
        for bad in (
            "link",
            "hidden",
            "alias/outside",
            "../outside",
            ".git/config.json",
            "one",
        ):
            with self.subTest(path=bad):
                self.invoke(
                    "simlink-copier.sh", self.dest, "one/config.json", bad, status=1
                )
                self.assertFalse(self.dest.exists())

    def test_disallow_implicit_export_and_destination_inside_source_or_existing(self):
        self.invoke("simlink-copier.sh", status=2)
        self.invoke("simlink-copier.sh", "trans", "one/config.json", status=1)
        self.assertFalse((self.source / "trans").exists())
        self.dest.symlink_to(self.source)
        self.invoke("simlink-copier.sh", self.dest, "one/config.json", status=1)
        self.assertEqual((self.source / "one/config.json").read_text(), "one")


class SpeedTest(WrapperTest):
    def setUp(self):
        super().setUp()
        self.stub("ffprobe", 'echo "${AUDIO:-}"; exit "${PROBE_STATUS:-0}"')
        self.stub(
            "ffmpeg",
            '''
for arg do last=$arg; done
printf 'new video' > "$last"
exit "${ENCODE_STATUS:-0}"''',
        )
        self.input = self.source / "-my video.mp4"
        self.input.write_text("source")
        self.output = self.source / "sped up.mp4"
        self.paths = [self.input.name, self.output.name]

    def test_rejects_bad_speeds_before_invoking_media_tools(self):
        for factor in (
            "0",
            "0.00",
            "-1",
            "inf",
            "NaN",
            "1e9999",
            "1e-9999",
            "1/2",
            "1;exit",
            "",
        ):
            with self.subTest(factor=factor):
                self.invoke("mp4-speed-up.sh", factor, *self.paths, status=2)
        self.assertFalse(self.log.exists())
        self.assertFalse(self.output.exists())

    def test_video_only(self):
        self.invoke("mp4-speed-up.sh", "2.5", *self.paths)
        command = self.log.read_text().splitlines()[-1]
        self.assertIn("-map 0:v:0 -vf setpts=PTS/2.5", command)
        self.assertNotIn("-af", command)
        self.assertNotIn("0:a", command)
        self.assertIn("-n ", command)
        self.assertEqual(self.output.read_text(), "new video")

    def test_audio_tempo_chaining_and_opt_in_overwrite(self):
        self.output.write_text("old")
        self.invoke("mp4-speed-up.sh", "3", *self.paths, status=1)
        self.assertFalse(self.log.exists())
        self.assertEqual(self.output.read_text(), "old")
        for factor, chain in (
            ("3", "atempo=2,atempo=1.5"),
            ("0.25", "atempo=0.5,atempo=0.5"),
        ):
            self.invoke(
                "mp4-speed-up.sh", "--overwrite", factor, *self.paths, AUDIO="1"
            )
            self.assertIn(
                f"-map 0:a:0 -af {chain}", self.log.read_text().splitlines()[-1]
            )
            self.assertEqual(self.output.read_text(), "new video")

    def test_failures_preserve_existing_output_and_input(self):
        self.output.write_text("old")
        for stage in ("PROBE_STATUS", "ENCODE_STATUS"):
            self.invoke(
                "mp4-speed-up.sh",
                "--overwrite",
                "2",
                *self.paths,
                status=8,
                **{stage: "8"},
            )
            self.assertEqual(self.output.read_text(), "old")
            self.assertCountEqual(self.source.iterdir(), [self.input, self.output])
        self.invoke(
            "mp4-speed-up.sh", "--overwrite", "2", self.input, self.input, status=1
        )
        self.assertEqual(self.input.read_text(), "source")
