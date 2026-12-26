import argparse
import json
import os
import sys
import tempfile
from contextlib import suppress
from pathlib import Path
from uuid import uuid4

AGENTS = ("antex", "codex", "claude")
PUBLIC_ENV = {
    "ANTHROPIC_BASE_URL": ("https://api.eliza.yandex.net/raw/anthropic", "https://api.anthropic.com"),
    "DISABLE_BUG_COMMAND": ("0", "1"),
    "DISABLE_ERROR_REPORTING": ("0", "1"),
    "DISABLE_TELEMETRY": ("0", "1"),
}
PUBLIC_CHOICES = {
    "theme": ("dark", "light", "system", "dark-daltonized", "light-daltonized"),
    "model": ("sonnet", "opus", "haiku", "default"),
    "effortLevel": ("low", "medium", "high", "max"),
}
PUBLIC_FLAGS = {"skipWorkflowUsageWarning", "switchModelsOnFlag", "voiceEnabled", "hasCompletedOnboarding"}
HOOK_EVENTS = {
    "Notification", "SessionStart", "UserPromptSubmit", "PreCompact", "SessionEnd",
    "PostToolUseFailure", "PostToolUse", "PreToolUse", "Stop",
}
# Free-form text, command lines and nested objects must be reviewed in the
# public file first. Capture may retain these sections, never publish new ones.
REVIEW_ONLY = {
    "attribution", "permissions", "hooks", "statusLine", "enabledPlugins", "language",
    "spinnerVerbs", "remote", "voice", "skillListingBudgetFraction",
}


def environment(settings):
    env = settings.get("env", {})
    if not isinstance(env, dict) or not all(isinstance(value, str) for value in env.values()):
        raise ValueError("Expected an environment mapping with string values")
    return env


def safe_preference(key, value):
    if key in PUBLIC_CHOICES:
        return value in PUBLIC_CHOICES[key]
    if key in PUBLIC_FLAGS:
        return isinstance(value, bool)
    if key == "hooks" and isinstance(value, dict):
        return all(event in HOOK_EVENTS and hooks == [] for event, hooks in value.items())
    return False


def split_settings(settings, reviewed=None):
    reviewed = reviewed or {}
    public = {}
    private_env = {}
    for key, value in settings.items():
        if key == "env":
            public[key] = {}
            for name, item in environment(settings).items():
                if name not in PUBLIC_ENV:
                    private_env[name] = item
                elif item in PUBLIC_ENV[name]:
                    public[key][name] = item
                else:
                    raise ValueError(f"Unapproved public environment value for {name}")
        elif safe_preference(key, value):
            public[key] = value
        elif key in REVIEW_ONLY and key in reviewed and value == reviewed[key]:
            public[key] = reviewed[key]
        else:
            raise ValueError("Unknown or unapproved setting; review the public schema before capture")
    return public, {"env": private_env}


def merge_settings(public, private):
    result, unexpected = split_settings(public, reviewed=public)
    if unexpected["env"]:
        raise ValueError("Only approved environment keys may appear in public settings")
    if private.keys() != {"env"} or PUBLIC_ENV.keys() & environment(private).keys():
        raise ValueError("Invalid private settings; expected private environment keys only")
    result.setdefault("env", {}).update(private["env"])
    return result


def read_json(path):
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise TypeError("Expected a JSON object")
    return value


def write_json(path, value, private=False):
    new_profile = private and not path.parent.exists()
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        if private:
            path.parent.chmod(0o700)
        descriptor, temporary = tempfile.mkstemp(dir=path.parent)
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            json.dump(value, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            Path(temporary).unlink(missing_ok=True)
        if new_profile and not path.exists():
            # Don't mistake an empty directory from a failed first write for a lost profile.
            with suppress(OSError):
                path.parent.rmdir()


def main():
    parser = argparse.ArgumentParser(description="Capture reviewed preferences or render private agent settings.")
    parser.add_argument("mode", choices=("capture", "render"))
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--home", type=Path, default=Path.home())
    parser.add_argument(
        "--allow-secret-removal", action="store_true",
        help="confirm capture of missing secret keys after reviewing the reported names",
    )
    args = parser.parse_args()
    if args.allow_secret_removal and args.mode != "capture":
        parser.error("--allow-secret-removal is only for capture")

    private_root = args.root / ".private"
    writes = []
    removals = False
    for agent in AGENTS:
        public_path = args.root / agent / "settings.public.json"
        profiles = private_root / "agent-settings"
        private_path = profiles / agent / "secrets.json"
        runtime_path = private_path.with_name("settings.json")
        source = args.home / ("." + agent) / "settings.json"
        input_path = source if args.mode == "capture" else public_path
        if not input_path.exists():
            continue
        try:
            if any(path.is_symlink() for path in (private_root, profiles, private_path.parent, private_path, public_path)):
                raise ValueError("Refusing a symbolic link in the settings path")
            public = read_json(public_path) if public_path.exists() else {}
            previous = read_json(private_path) if private_path.exists() else None
            live_profile = args.mode == "render" and os.path.lexists(source)
            if previous is None and (private_path.parent.exists() or live_profile):
                raise ValueError("Missing secrets.json for an existing profile; restore it from a secure backup")

            if args.mode == "capture":
                if previous is not None:
                    merge_settings(public, previous)  # Validate before overwriting either file.
                public, private = split_settings(read_json(source), reviewed=public)
                if previous is not None and previous != private:
                    missing = previous["env"].keys() - private["env"].keys()
                    if missing:
                        removals = True
                        print(f"{agent}: removing private keys: {json.dumps(sorted(missing))}", file=sys.stderr)
                    backup = private_path.with_name(f"secrets.json.bak.{uuid4().hex}")
                    writes.append((backup, previous, True))
                writes.append((private_path, private, True))
                writes.append((public_path, public, False))
            else:
                if previous is None:
                    # Only a genuinely new profile may start without secrets.
                    previous = {"env": {}}
                    writes.append((private_path, previous, True))
                writes.append((runtime_path, merge_settings(public, previous), True))
        except (OSError, TypeError, ValueError) as error:
            parser.error(f"{agent}: {error}")

    if removals and not args.allow_secret_removal:
        parser.error("No files changed. Review the keys and rerun capture with --allow-secret-removal to confirm")
    # Finish validation for every agent before making even the first backup.
    if writes:
        private_root.mkdir(exist_ok=True, mode=0o700)
        private_root.chmod(0o700)
    for path, value, private_file in writes:
        write_json(path, value, private=private_file)


if __name__ == "__main__":
    main()
