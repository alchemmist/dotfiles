#!/usr/bin/env python3
"""Print one Waybar JSON update, or authorize explicitly (see google-calendar.md)."""

import argparse
import json
import os
import stat
import sys
import tempfile
from datetime import UTC, date, datetime, timedelta
from html import escape
from pathlib import Path
from typing import NamedTuple

SCOPES = ["https://www.googleapis.com/auth/calendar.readonly"]


class AuthorizationRequired(Exception):
    pass


def token_path() -> Path:
    state = Path(os.environ.get("XDG_STATE_HOME", ""))
    if not state.is_absolute():
        state = Path.home() / ".local/state"
    directory = state / "google-calendar"
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    info = directory.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid():
        raise PermissionError("Unsafe calendar state directory")
    if stat.S_IMODE(info.st_mode) != 0o700:
        directory.chmod(0o700)
    return directory / "token.json"


def save_token(path: Path, credentials) -> None:
    fd, temporary = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as temp:
            os.fchmod(fd, 0o600)
            temp.write(credentials.to_json())
        os.replace(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)


def authorize(path: Path, client_file: str) -> None:
    from google_auth_oauthlib.flow import InstalledAppFlow

    flow = InstalledAppFlow.from_client_secrets_file(client_file, SCOPES)
    credentials = flow.run_local_server(port=0, prompt="consent")
    if not credentials.refresh_token:
        raise AuthorizationRequired
    save_token(path, credentials)


def load_credentials(path: Path):
    try:
        info = path.lstat()
    except FileNotFoundError as error:
        raise AuthorizationRequired from error
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_uid != os.getuid():
        raise PermissionError("Unsafe calendar token")
    if stat.S_IMODE(info.st_mode) != 0o600:
        path.chmod(0o600)

    from google.auth.exceptions import RefreshError
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials

    try:
        credentials = Credentials.from_authorized_user_file(str(path), SCOPES)
        if not credentials.valid:
            if not credentials.refresh_token:
                raise AuthorizationRequired
            credentials.refresh(Request())
            save_token(path, credentials)
    except (ValueError, RefreshError) as error:
        raise AuthorizationRequired from error
    return credentials


def calendar_ids(calendars):
    for calendar in calendars:
        calendar_id = calendar.get("id")
        names = (calendar_id, calendar.get("summary"), calendar.get("summaryOverride"))
        if calendar_id and not any("yandex" in (name or "").casefold() for name in names):
            yield calendar_id


def fetch_events(service, now: datetime) -> list[dict]:
    calendars = service.calendarList().list().execute().get("items", [])
    events = []
    for calendar_id in calendar_ids(calendars):
        response = (
            service.events()
            .list(
                calendarId=calendar_id,
                timeMin=now.astimezone(UTC).isoformat(),
                timeZone="UTC",
                maxResults=30,
                singleEvents=True,
                orderBy="startTime",
            )
            .execute()
        )
        events.extend(response.get("items", []))
    return events


class Event(NamedTuple):
    day: date
    start_utc: datetime | None
    label: str


def upcoming_events(items: list[dict], now: datetime, zone=None) -> list[Event]:
    events = []
    for item in items:
        start = item.get("start", {})
        title = escape(item.get("summary") or "(Untitled)", quote=False)
        if start.get("dateTime"):
            instant = datetime.fromisoformat(start["dateTime"])
            # timeMin filters by end, so the API can return meetings already in progress.
            if instant.tzinfo is None or instant < now:
                continue
            local = instant.astimezone(zone)
            events.append(Event(local.date(), instant.astimezone(UTC), f"{local:%H:%M} {title}"))
        elif start.get("date"):
            # An all-day date is a calendar day, not midnight UTC.
            events.append(Event(date.fromisoformat(start["date"]), None, title))
    return sorted(events, key=lambda event: (event.day, event.start_utc is not None, event.start_utc))


def form_tooltip(events: list[Event]) -> str:
    lines = []
    day = None
    for event in events:
        if event.day != day:
            day = event.day
            lines.append(f"------------{day:%d.%m.%Y}------------")
        lines.append(f"    {event.label}")
    return "\n".join(lines)


def render(items: list[dict], now: datetime, zone=None) -> dict:
    events = upcoming_events(items, now, zone)
    if not events:
        return {"text": "No events", "tooltip": False, "class": "normal"}

    meeting = next((event for event in events if event.start_utc is not None), None)
    main = meeting or events[0]
    if main.start_utc is None:
        text = f"All day: {main.label}"
        alert = False
    else:
        text = main.label
        alert = timedelta(0) <= main.start_utc - now < timedelta(minutes=30)
    if main.day != now.astimezone(zone).date():
        prefix = f"{main.day.day}.{main.day.month}"
        text = f"{prefix} в {text}" if meeting else f"{prefix} {text}"
    return {"text": text, "tooltip": form_tooltip(events[:20]), "class": "alert" if alert else "normal"}


def waybar_update() -> dict:
    credentials = load_credentials(token_path())
    from googleapiclient.discovery import build

    service = build("calendar", "v3", credentials=credentials)
    now = datetime.now(UTC)
    return render(fetch_events(service, now), now)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--authorize", metavar="CLIENT_JSON", help="authorize in a browser and exit")
    args = parser.parse_args(argv)
    try:
        if args.authorize is not None:
            authorize(token_path(), args.authorize)
            return 0
        result = waybar_update()
    except Exception as error:  # noqa: BLE001 - sanitize third-party errors at the CLI boundary
        # OAuth and API exceptions can contain secrets. Never send them to Waybar or logs.
        if args.authorize is not None:
            print(
                "Calendar authorization failed. Check dependencies, client file and state directory.",
                file=sys.stderr,
            )
            return 1
        if isinstance(error, AuthorizationRequired):
            message = "Run google-calendar.py --authorize CLIENT_JSON in a terminal."
        else:
            message = "Check Python dependencies, state permissions and Google Calendar connectivity."
        result = {"text": "Calendar unavailable", "tooltip": message, "class": "error"}
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
