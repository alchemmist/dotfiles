import importlib.util
import io
import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import Mock, patch

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/google-calendar.py"
SPEC = importlib.util.spec_from_file_location("google_calendar", SCRIPT)
calendar = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(calendar)


class CalendarEventsTest(unittest.TestCase):
    now = datetime(2026, 1, 1, 20, 45, tzinfo=UTC)
    zone = timezone(timedelta(hours=3))

    def test_calendar_filter_and_utc_query(self):
        service = Mock()
        service.calendarList().list().execute.return_value = {
            "items": [
                {"id": "personal", "summary": "Home"},
                {"id": "renamed", "summary": "Yandex Work", "summaryOverride": "Home"},
                {"id": "other", "summaryOverride": "Yandex"},
                {"id": "user@yandex.example"},
                {"id": "work", "summaryOverride": "renamed"},
            ]
        }
        requests = service.events().list
        requests.return_value.execute.return_value = {"items": [{"summary": "Event"}]}
        events = calendar.fetch_events(service, self.now.astimezone(self.zone))
        self.assertEqual(len(events), 2)
        self.assertEqual(
            [call.kwargs["calendarId"] for call in requests.call_args_list], ["personal", "work"]
        )
        for call in requests.call_args_list:
            self.assertEqual(call.kwargs["timeMin"], "2026-01-01T20:45:00+00:00")

    def test_offsets_local_day_and_in_progress(self):
        events = [
            {"start": {"dateTime": "2026-01-01T17:15:00-04:00"}, "summary": "Later"},
            {"start": {"dateTime": "2026-01-01T20:44:59Z"}, "summary": "Started"},
            {"start": {"dateTime": "2026-01-02T03:01:00+06:00"}},
            {"start": {"date": "2026-01-01"}, "summary": "Holiday"},
        ]
        result = calendar.render(events, self.now, self.zone)
        self.assertEqual(result["text"], "2.1 в 00:01 (Untitled)")
        self.assertEqual(result["class"], "alert")
        self.assertEqual(
            result["tooltip"].splitlines(),
            [
                "------------01.01.2026------------",
                "    Holiday",
                "------------02.01.2026------------",
                "    00:01 (Untitled)",
                "    00:15 Later",
            ],
        )

    def test_alert_window(self):
        for minutes, expected in ((-1, "normal"), (0, "alert"), (29, "alert"), (30, "normal")):
            with self.subTest(minutes=minutes):
                start = self.now + timedelta(minutes=minutes)
                event = {"start": {"dateTime": start.isoformat()}, "summary": "Test"}
                result = calendar.render([event], self.now, UTC)
                self.assertEqual(result["class"], expected)
                if minutes < 0:
                    self.assertEqual(result, calendar.render([], self.now, UTC))

    def test_only_all_day_events_keep_their_calendar_dates(self):
        events = [
            {"start": {"date": "2026-01-02"}},
            {"start": {"date": "2026-01-01"}, "summary": "A & B"},
        ]
        result = calendar.render(events, self.now, timezone(timedelta(hours=-6)))
        self.assertEqual(result["text"], "All day: A &amp; B")
        self.assertIn("(Untitled)", result["tooltip"])
        self.assertEqual(result["class"], "normal")


class CalendarStateTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.state = self.root / "state with spaces"
        self.path = self.state / "google-calendar/token.json"
        self.enterContext(patch.dict(os.environ, HOME=str(self.root), XDG_STATE_HOME=str(self.state)))
        self.flow = Mock()
        self.loader = Mock()
        self.build = Mock()
        self.enterContext(
            patch.dict(
                sys.modules,
                {
                    "google_auth_oauthlib.flow": Mock(InstalledAppFlow=self.flow),
                    "google.auth.exceptions": Mock(RefreshError=RuntimeError),
                    "google.auth.transport.requests": Mock(),
                    "google.oauth2.credentials": Mock(Credentials=self.loader),
                    "googleapiclient.discovery": Mock(build=self.build),
                },
            )
        )

    def test_missing_state_ignores_cwd_and_needs_no_google_packages(self):
        legacy = self.root / "token.json"
        legacy.write_text("dummy")
        result = subprocess.run(
            [sys.executable, "-ISB", str(SCRIPT)],
            cwd=self.root,
            env={"HOME": str(self.root), "XDG_STATE_HOME": "relative"},
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertIn("--authorize", json.loads(result.stdout)["tooltip"])
        self.assertEqual(result.stderr, "")
        self.assertEqual(legacy.read_text(), "dummy")
        self.assertTrue((self.root / ".local/state/google-calendar").is_dir())
        self.assertFalse((self.root / "relative").exists())

    def test_interactive_authorization_and_background_refresh(self):
        flow = self.flow.from_client_secrets_file.return_value
        flow.run_local_server.return_value = Mock(refresh_token="dummy", to_json=lambda: "initial")
        self.assertEqual(calendar.main(["--authorize", "client.json"]), 0)
        self.flow.from_client_secrets_file.assert_called_once_with("client.json", calendar.SCOPES)
        self.build.assert_not_called()
        self.assertEqual(self.path.read_text(), "initial")
        self.assertEqual(stat.S_IMODE(self.path.stat().st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(self.path.parent.stat().st_mode), 0o700)

        self.path.chmod(0o644)
        self.path.parent.chmod(0o755)
        credentials = Mock(valid=False, refresh_token="dummy", to_json=lambda: "refreshed")
        self.loader.from_authorized_user_file.return_value = credentials
        self.build.return_value.calendarList().list().execute.return_value = {}
        with redirect_stdout(io.StringIO()) as output:
            self.assertEqual(calendar.main([]), 0)
        self.assertEqual(json.loads(output.getvalue())["text"], "No events")
        self.loader.from_authorized_user_file.assert_called_once_with(str(self.path), calendar.SCOPES)
        credentials.refresh.assert_called_once()
        flow.run_local_server.assert_called_once()
        self.assertEqual(self.path.read_text(), "refreshed")
        self.assertEqual(stat.S_IMODE(self.path.stat().st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(self.path.parent.stat().st_mode), 0o700)

    def test_failed_refresh_never_opens_browser_or_prints_credentials(self):
        calendar.token_path().write_text("original")
        credentials = Mock(valid=False, refresh_token="dummy")
        credentials.refresh.side_effect = RuntimeError("dummy-secret")
        self.loader.from_authorized_user_file.return_value = credentials
        with redirect_stdout(io.StringIO()) as output, redirect_stderr(io.StringIO()) as errors:
            self.assertEqual(calendar.main([]), 0)
        self.assertIn("--authorize", json.loads(output.getvalue())["tooltip"])
        self.assertNotIn("dummy-secret", output.getvalue() + errors.getvalue())
        self.flow.from_client_secrets_file.assert_not_called()
        self.build.assert_not_called()
        self.assertEqual(self.path.read_text(), "original")

    def test_atomic_failure_keeps_original_and_cleans_temp(self):
        calendar.token_path().write_text("original")
        with patch.object(calendar.os, "replace", side_effect=OSError), self.assertRaises(OSError):
            calendar.save_token(self.path, Mock(to_json=lambda: "replacement"))
        self.assertEqual(self.path.read_text(), "original")
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_refuses_linked_token_and_directory(self):
        external = self.root / "external"
        external.write_text("dummy")
        calendar.token_path().symlink_to(external)
        with self.assertRaises(PermissionError):
            calendar.load_credentials(self.path)
        self.loader.from_authorized_user_file.assert_not_called()
        self.path.unlink()
        self.path.parent.rmdir()
        self.path.parent.symlink_to(self.root, target_is_directory=True)
        with self.assertRaises(PermissionError):
            calendar.token_path()


if __name__ == "__main__":
    unittest.main()
