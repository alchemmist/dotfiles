"""Read-only preflight for the full local test suite."""

import importlib.util
import shutil
import subprocess
import sys


def main():
    errors = []
    if sys.version_info < (3, 12):
        errors.append('Python 3.12+ required')
    for module in ('tomlkit', 'yaml'):
        if importlib.util.find_spec(module) is None:
            errors.append(f'{module} missing: install tests/requirements.txt')
    for name in ('git', 'bash', 'zsh', 'tmux', 'node', 'ffmpeg', 'ffprobe', 'bc'):
        binary = shutil.which(name)
        if not binary:
            errors.append(f'{name} not in PATH')
            continue
        print(f'{name}: {binary}')
        if name == 'node':
            version = subprocess.check_output([binary, '-p', 'process.versions.node'], text=True)
            if tuple(map(int, version.strip().split('.')[:2])) < (22, 18):
                errors.append('Node 22.18+ required for native TypeScript')
    for error in errors:
        print(error, file=sys.stderr)
    return int(bool(errors))


if __name__ == '__main__':
    sys.exit(main())
