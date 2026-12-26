#!/usr/bin/env python3
"""Preview deletion and renumbering. Use --apply to commit, --rollback DIR to undo."""

import argparse
import difflib
import hashlib
import json
import os
import re
import tempfile
from dataclasses import dataclass
from pathlib import Path

import yaml


@dataclass(frozen=True)
class Change:
    path: Path
    original: str
    replacement: str | None


def note_number(text):
    """Return the number and its exact span, never re-serialize the YAML."""
    opening = re.match(r"\ufeff?---[ \t]*\r?\n", text)
    if not opening:
        return None
    start = opening.end()
    closing = re.compile(r"^---[ \t]*\r?$", re.MULTILINE).search(text, start)
    if not closing:
        raise ValueError("unterminated frontmatter")
    header = text[start : closing.start()]
    document = yaml.compose(header, Loader=yaml.SafeLoader)
    if document is None:
        return None
    if not isinstance(document, yaml.MappingNode):
        raise TypeError("expected a frontmatter mapping")
    fields = {}
    for key, value in document.value:
        if (
            not isinstance(key, yaml.ScalarNode)
            or key.value == "<<"
            or key.value in fields
        ):
            raise ValueError("ambiguous frontmatter keys")
        fields[key.value] = value
    if "type" not in fields or fields["type"].value != "note":
        return None
    number = fields.get("number")
    if not isinstance(number, yaml.ScalarNode) or number.tag != "tag:yaml.org,2002:int":
        raise ValueError("expected an integer note number")
    left, right = number.start_mark.index, number.end_mark.index
    # Reject aliases, non-decimal forms and anchors rather than editing another field.
    if not re.fullmatch(r"0|[1-9][0-9]*", header[left:right]):
        raise ValueError("expected a plain decimal note number")
    return int(number.value), start + left, start + right


def fail_walk(error):
    raise error


def build_plan(vault, target):
    seen = {}
    changes = []
    deletion = None
    for root, dirs, names in os.walk(vault, onerror=fail_walk):
        dirs.sort()
        for name in sorted(names):
            if not name.endswith(".md"):
                continue
            path = Path(root) / name
            if path.is_symlink() or not path.is_file():
                raise ValueError(f"not a regular note: {path}")
            text = path.read_bytes().decode("utf-8")  # Keep CRLF and BOM intact.
            try:
                info = note_number(text)
            except (TypeError, ValueError, yaml.YAMLError) as error:
                raise ValueError(f"{path}: {error}") from error
            if info is None:
                continue
            number, left, right = info
            if number in seen:
                raise ValueError(
                    f"duplicate number {number}: {seen[number]} and {path}"
                )
            seen[number] = path
            if number == target:
                deletion = Change(path, text, None)
            elif number > target:
                changes.append(
                    Change(path, text, text[:left] + str(number - 1) + text[right:])
                )
    if deletion is None:
        raise ValueError(f"note {target} not found")
    return [*changes, deletion]  # Delete last, after all replacements have succeeded.


def show_diff(vault, changes):
    for change in changes:
        name = change.path.relative_to(vault).as_posix()
        for line in difflib.unified_diff(
            change.original.splitlines(),
            (change.replacement or "").splitlines(),
            fromfile=name,
            tofile=name if change.replacement is not None else "/dev/null",
            lineterm="",
        ):
            print(line)


def atomic_write(path, data, mode):
    fd, name = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as tmp:
            tmp.write(data)
            tmp.flush()
            os.fchmod(fd, mode)
            os.fsync(fd)
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)


def digest(data):
    return None if data is None else hashlib.sha256(data).hexdigest()


def backup(vault, changes):
    state = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state")
    root = state / "obsidian-rm-note"
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(dir=root))
    journal = []
    for index, change in enumerate(changes):
        original = change.original.encode()
        atomic_write(folder / f"{index}.bak", original, 0o600)
        journal.append(
            {
                "path": str(change.path.relative_to(vault)),
                "mode": change.path.stat().st_mode & 0o777,
                "before": digest(original),
                "after": None
                if change.replacement is None
                else digest(change.replacement.encode()),
            }
        )
    manifest = json.dumps({"vault": str(vault), "files": journal}, indent=2)
    atomic_write(folder / "journal.json", manifest.encode(), 0o600)
    return folder, journal


def rollback(vault, folder, attempted=None):
    manifest = json.loads((folder / "journal.json").read_bytes())
    if manifest["vault"] != str(vault):
        raise ValueError("journal is for a different vault")
    conflicts = []
    files = manifest["files"][:attempted]
    for index, entry in reversed(list(enumerate(files))):
        path = vault / entry["path"]
        if (
            path.resolve() != path
            or not path.is_relative_to(vault)
            or path.suffix != ".md"
        ):
            raise ValueError(f"unsafe journal path: {path}")
        original = (folder / f"{index}.bak").read_bytes()
        if digest(original) != entry["before"]:
            raise ValueError(f"damaged backup for {path}")
        current = path.read_bytes() if path.exists() else None
        if current == original:
            continue
        if digest(current) != entry["after"]:
            conflicts.append(str(path))  # Don't clobber edits made since the operation.
            continue
        atomic_write(path, original, entry["mode"] & 0o777)
    if conflicts:
        raise ValueError(
            "not restored (changed independently): " + ", ".join(conflicts)
        )


def apply_plan(vault, changes):
    folder, journal = backup(vault, changes)
    print(f"Rollback directory: {folder}", flush=True)
    attempted = 0
    try:
        for change, entry in zip(changes, journal):
            path = change.path
            if path.resolve() != path or path.read_bytes() != change.original.encode():
                raise ValueError(f"changed since preview: {path}")
            attempted += 1
            if change.replacement is None:
                path.unlink()
            else:
                atomic_write(path, change.replacement.encode(), entry["mode"])
    except BaseException:
        rollback(vault, folder, attempted)
        raise
    return folder


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--vault", type=Path, default=Path.home() / "knowledge-base")
    parser.add_argument("number", type=int, nargs="?")
    action = parser.add_mutually_exclusive_group()
    action.add_argument(
        "--apply", action="store_true", help="write after previewing the diff"
    )
    action.add_argument(
        "--rollback", type=Path, metavar="DIR", help="restore originals from a journal"
    )
    args = parser.parse_args()
    if (args.number is None) == (args.rollback is None):
        parser.error("provide a note number or --rollback DIR")
    try:
        vault = args.vault.resolve(strict=True)
        if args.rollback is not None:
            rollback(vault, args.rollback)
        else:
            changes = build_plan(vault, args.number)
            show_diff(vault, changes)
            if args.apply:
                apply_plan(vault, changes)
            else:
                print("Preview only. Pass --apply to make these changes.")
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"Error: {error}\n")


if __name__ == "__main__":
    main()
