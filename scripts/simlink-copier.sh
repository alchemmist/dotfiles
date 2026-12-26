#!/bin/sh
# From the source root: simlink-copier.sh ../new-export app/config.json other/config.json
# Only explicitly listed files are exported. No directory walks or hidden paths.
set -eu
if [ "$#" -lt 2 ]; then
    echo 'Usage: simlink-copier.sh NEW_DESTINATION RELATIVE_FILE ...' >&2
    exit 2
fi

exec python3 -I - "$@" <<'PY'
import shutil
import sys
from pathlib import Path


def export(destination, names):
    root = Path.cwd()
    dest = destination.parent.resolve(strict=True) / destination.name
    if not destination.name or destination.name == '..' or dest.is_relative_to(root):
        raise ValueError('destination must be a new directory outside the source root')

    files = {}
    for name in names:
        relative = Path(name)
        if relative.is_absolute() or any(p.startswith('.') for p in relative.parts):
            raise ValueError(f'not a public relative path: {name}')
        source = relative.resolve(strict=True)
        if not source.is_relative_to(root) or not source.is_file():
            raise ValueError(f'not a file inside the source root: {name}')
        if any(p.startswith('.') for p in source.relative_to(root).parts):
            raise ValueError(f'hidden target: {name}')
        files[relative] = source

    # Never merge into an existing directory (which might contain symlinks).
    dest.mkdir(mode=0o700)
    for relative, source in files.items():
        target = dest / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        with source.open('rb') as src, target.open('xb') as out:
            shutil.copyfileobj(src, out)


try:
    export(Path(sys.argv[1]), sys.argv[2:])
except (OSError, RuntimeError, ValueError) as error:
    sys.exit(f'Export failed: {error}')
PY
