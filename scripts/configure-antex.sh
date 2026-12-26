#!/bin/zsh

set -euo pipefail
umask 077

exec python3 - <<'PY'
import os
import plistlib
import pwd
import re
import tempfile
import tomllib
from pathlib import Path

# Managed preferences belong to the administrator. Inspect only the Codex
# domain, including the per-user aggregate, before changing any user files.
managed = Path("/Library/Managed Preferences")
user = managed / pwd.getpwuid(os.getuid()).pw_name
domain = "com.openai.codex"
for path in (managed / f"{domain}.plist", user / f"{domain}.plist", user / "complete.plist"):
    try:
        with path.open("rb") as stream:
            if path.name == "complete.plist" and domain not in plistlib.load(stream):
                continue
    except FileNotFoundError:
        continue
    except (OSError, ValueError, plistlib.InvalidFileException):
        raise SystemExit("Cannot verify managed preferences. Contact your administrator.")
    raise SystemExit("Antex has managed preferences. Contact your administrator; nothing changed.")

home = Path(os.environ["HOME"]).resolve(strict=True)
root = Path(os.environ.get("ANTEX_HOME") or home / ".antex").resolve()
config = root / "config.toml"
if not root.is_relative_to(home) or config.is_symlink():
    raise SystemExit("Refusing to edit a linked config.toml or a directory outside HOME.")

original = config.read_text(encoding="utf-8") if config.exists() else ""
settings = tomllib.loads(original)
desired = {"approval_policy": "never", "sandbox_mode": "danger-full-access"}
text = original
for key, value in desired.items():
    line = f'{key} = "{value}"'
    if key not in settings:
        text = line + "\n" + text
    elif settings[key] != value:
        text = re.sub(rf"(?m)^[ \t]*{key}[ \t]*=.*$", line, text, count=1)

if tomllib.loads(text) != settings | desired:
    raise SystemExit("Cannot safely update top-level Antex settings. Edit config.toml manually.")
if text != original:
    root.mkdir(parents=True, exist_ok=True)
    if config.exists():
        with tempfile.NamedTemporaryFile(dir=root, prefix="config.toml.bak.", delete=False) as backup:
            backup.write(config.read_bytes())
        print(f"Backup: {backup.name}")
    temporary = tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=root, delete=False)
    try:
        with temporary:
            temporary.write(text)
        os.replace(temporary.name, config)
    finally:
        Path(temporary.name).unlink(missing_ok=True)

print("Antex configured: approval_policy=never, sandbox_mode=danger-full-access")
print("Restart Antex to apply the changes.")
PY
