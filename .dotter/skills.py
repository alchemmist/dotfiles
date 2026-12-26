"""Install only the selected, Dotter-owned links in the shared skills directory."""

import argparse
import json
import os
import stat
import tempfile
from pathlib import Path

SKILLS = ('grill-me', 'grilling', 'impeccable', 'performance-profiler', 'rebase')


def inspect(path, kind):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    if info.st_uid != os.getuid() or not kind(info.st_mode):
        raise RuntimeError(f'Refusing unexpected file type or owner: {path}')
    return True


def install(root, home, *, work, check):
    directory = home / '.agents/skills'
    inspect(directory.parent, stat.S_ISDIR)
    inspect(directory, stat.S_ISDIR)
    # Retain exact destinations, including unselected skills, across checkout moves.
    record = directory.parent / '.dotter-skills.json'
    previous = json.loads(record.read_text()) if inspect(record, stat.S_ISREG) else {}
    updated = previous.copy()
    changes = []
    for name in (('arc-worktrees',) if work else ()) + SKILLS:
        source = root / 'codex/skills' / name
        if not (source / 'SKILL.md').is_file():
            raise RuntimeError(f'Missing skill source: {source}/SKILL.md')
        target = directory / name
        updated[name] = str(source)
        old = None
        if inspect(target, stat.S_ISLNK):
            old = os.readlink(target)
            if target.resolve() == source.resolve():
                continue
            if previous.get(name) != old:
                raise RuntimeError(f'Refusing to replace unmanaged link: {target}')
        changes.append((source, target, old))

    if check or (not changes and previous == updated):
        return
    directory.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=directory) as temp:
        for source, target, old in changes:
            if old is None:
                target.symlink_to(source)  # Atomic, fails if another writer got there first.
            else:
                staged = Path(temp) / target.name
                staged.symlink_to(source)
                if os.readlink(target) != old:
                    raise RuntimeError(f'Skill changed during deploy: {target}')
                os.replace(staged, target)
        if updated != previous:
            staged = Path(temp) / record.name
            staged.write_text(json.dumps(updated, indent=2) + '\n')
            os.replace(staged, record)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--work', action='store_true')
    args = parser.parse_args()
    try:
        install(Path(__file__).resolve().parents[1], Path.home(), work=args.work, check=args.check)
    except (OSError, RuntimeError, ValueError) as error:
        raise SystemExit(str(error)) from error
