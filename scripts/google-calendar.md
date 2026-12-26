# Google Calendar for Waybar

Use Python 3.11+ with the dependencies in [requirements.txt](requirements.txt).
From the repository root, for example:

```sh
python3 -m venv "$HOME/.local/share/venvs/google-calendar"
. "$HOME/.local/share/venvs/google-calendar/bin/activate"
python -m pip install -r scripts/requirements.txt
```

Enable the Google Calendar API and create a **Desktop app** OAuth client in
Google Cloud. Keep its JSON outside the repository, readable only by you.
Authorize read-only calendar access from a terminal with a browser:

```sh
python scripts/google-calendar.py --authorize "$HOME/.secrets/calendar-client.json"
python scripts/google-calendar.py
```

Only `--authorize` opens a browser and starts a local callback server. Without
arguments the script refreshes an existing token if necessary and prints one
Waybar JSON object. If access is missing or revoked, follow the tooltip and
repeat authorization in a terminal. The token is replaced atomically in
`$XDG_STATE_HOME/google-calendar/token.json` (default
`~/.local/state/google-calendar/token.json`); the `google-calendar` directory
is `0700` and the file `0600`. Use the same state location in your terminal
and graphical session. Legacy `token.json` files in working directories are
ignored. Revoke any exposed credentials and remove obsolete copies yourself.

The `custom/google_calendar` block in [hypr-config.json](../waybar/hypr-config.json)
is optional. Add its name to a `modules-*` list to enable it. The default
`exec` expects `~/scripts/google-calendar.py` and a `python3` on Waybar's PATH
with the dependencies installed. For the virtual environment above, use:

```json
"exec": "\"$HOME/.local/share/venvs/google-calendar/bin/python\" \"$HOME/scripts/google-calendar.py\""
```

The next timed event is shown in local time; meetings already started are
skipped. Alerts cover starts less than 30 minutes away. All-day dates stay
unchanged in the tooltip and become the main label if there is no timed event.
Calendars containing `Yandex` in the ID, name or display override are skipped.

Offline tests (no Google packages, credentials or network needed):

```sh
python3 -ISB -m unittest discover -s tests -p test_google_calendar.py
```
