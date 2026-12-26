#!/usr/bin/env python3
import argparse
import hashlib
import json
import os
import plistlib
import shlex
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
HOME_DIR = Path.home()
ARC_LABEL = 'org.alchemmist.arcadia-mount'
LAUNCH_AGENTS = (
    ('macos/org.alchemmist.arcadia-mount.plist', ARC_LABEL),
    ('macos/org.alchemmist.syncthing.plist', 'org.alchemmist.syncthing'),
    ('hammerspoon/org.alchemmist.hammerspoon.plist', 'org.alchemmist.hammerspoon'),
)


def launch_agents(profile):
    return [(path, label) for path, label in LAUNCH_AGENTS if profile == 'work' or label != ARC_LABEL]


def relocate(value, home):
    if isinstance(value, str):
        return value.replace('/Users/antonmoss', str(home))
    if isinstance(value, list):
        return [relocate(item, home) for item in value]
    if isinstance(value, dict):
        return {key: relocate(item, home) for key, item in value.items()}
    return value


def render(root=REPO_ROOT, home=HOME_DIR, profile='work'):
    destination = root / '.private/macos/launchagents'
    destination.mkdir(parents=True, exist_ok=True, mode=0o700)
    for source, label in launch_agents(profile):
        content = relocate(plistlib.loads((root / source).read_bytes()), home)
        target = destination / (label + '.plist')
        encoded = plistlib.dumps(content, sort_keys=False)
        if not target.exists() or target.read_bytes() != encoded:
            target.write_bytes(encoded)


def run(command, **kwargs):
    subprocess.run([str(value) for value in command], check=True, **kwargs)


def completed(step):
    print(f'Completed: {step}', flush=True)


def atomic_write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd, temporary = tempfile.mkstemp(prefix=f'.{path.name}.', dir=path.parent)
    try:
        with os.fdopen(fd, 'w') as stream:
            os.fchmod(fd, 0o600)
            stream.write(text)
        os.replace(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)


def ensure_token(*, check=False):
    path = HOME_DIR / '.mcp/token'
    if path.parent.is_symlink():
        raise RuntimeError(f'Refusing symlink directory: {path.parent}')
    try:
        info = path.lstat()
    except FileNotFoundError:
        info = None
    token = ''
    if info is not None:
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_nlink != 1:
            raise RuntimeError(f'Expected a private regular file owned by this user: {path}')
        with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW)) as stream:
            token = stream.read().strip()
    if not token:
        token = os.environ.get('IDP_MCP_TOKEN', '').strip()
        if not token:
            raise RuntimeError('Restore a non-empty IDP_MCP_TOKEN, then rerun dotter deploy.')
    elif stat.S_IMODE(info.st_mode) == 0o600:
        return
    if not check:
        atomic_write(path, token + '\n')


def preflight(profile):
    if profile == 'personal':
        return None
    arcadia = Path(os.environ.get('ARCADIA_ROOT', HOME_DIR / 'arcadia')).expanduser()
    source = arcadia / 'zootopia/analytics/ml/stefania'
    if not (source / 'agent-core/references/skills-catalog.md').is_file():
        raise RuntimeError('Mount Arcadia with corporate access or select the macos-personal preset.')
    if not (arcadia / 'ya').is_file() or not os.access(arcadia / 'ya', os.X_OK):
        raise RuntimeError(f'Missing executable: {arcadia / "ya"}')
    ensure_token(check=True)
    return arcadia


def plist_path(label):
    path = HOME_DIR / 'Library/LaunchAgents' / (label + '.plist')
    if not path.is_file() or path.is_symlink() or plistlib.loads(path.read_bytes()).get('Label') != label:
        raise RuntimeError(f'Dotter has not deployed a valid {path}')
    return path


def register(profile, label, *, reload=False):
    path = plist_path(label)
    domain = f'gui/{os.getuid()}'
    service = f'{domain}/{label}'
    state = HOME_DIR / '.local/state/dotter/launchagents' / (label + '.sha256')
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    probe = subprocess.run(['/bin/launchctl', 'print', service], capture_output=True, check=False)
    if probe.returncode == 0:
        if not reload:
            # launchctl print has no stable machine-readable plist representation.
            if not state.is_file() or state.read_text() != digest:
                reason = 'plist changed since bootstrap' if state.is_file() else 'loaded version unknown'
                print(f'{label}: {reason}; left running. To restart explicitly:\n'
                      f'  python3 scripts/deploy-macos.py reload --profile {profile} --label {label}', file=sys.stderr)
            return
        run(['/bin/launchctl', 'bootout', service])
    run(['/bin/launchctl', 'bootstrap', domain, path])
    atomic_write(state, digest)
    completed(f'launchctl bootstrap {label}')


def configure_desktop(profile='work'):
    if profile == 'work':
        logs = HOME_DIR / '.local/state/arcadia-mount'
        logs.mkdir(parents=True, exist_ok=True, mode=0o700)
        for name in ('stdout.log', 'stderr.log'):
            path = logs / name
            if path.is_symlink():
                raise RuntimeError(f'Refusing symlink log: {path}')
            if not path.exists():
                path.touch(mode=0o600, exist_ok=False)
            if stat.S_IMODE(path.stat().st_mode) != 0o600:
                path.chmod(0o600)
    sidebar = subprocess.run(['/usr/bin/defaults', 'read', 'com.apple.finder', 'ShowSidebar'],
                             capture_output=True, check=False, text=True)
    if sidebar.returncode or (sidebar.stdout or '').strip() != '1':
        run(['/usr/bin/defaults', 'write', 'com.apple.finder', 'ShowSidebar', '-bool', 'true'])
    completed('Finder sidebar')
    for _, label in launch_agents(profile):
        register(profile, label)


def configure_agents(arcadia):
    python = HOME_DIR / '.venvs/stefania/bin/python'
    source = arcadia / 'zootopia/analytics/ml/stefania'
    ensure_token()
    completed('MCP token')
    customize = HOME_DIR / '.stefania/customize.env'
    if not customize.exists():
        customize.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        with customize.open('x') as stream:
            stream.write(f'export STEFANIA_PYTHON={shlex.quote(str(python))}\n')
            stream.write(f'export STEFANIA_PROJECT_DIR={shlex.quote(str(source))}\n')
        customize.chmod(0o600)
    restore = [python, REPO_ROOT / 'scripts/restore-stefania.py', '--source-root', source, '--python', python]
    probe = subprocess.run([str(value) for value in restore] + ['--check'], capture_output=True, check=False)
    if probe.returncode:
        run(restore)
    completed('Stefania')
    binary = arcadia / 'yastore/mcp/kitsql/kitsql'
    if not binary.is_file():
        run([arcadia / 'ya', 'make', '-r', arcadia / 'yastore/mcp/kitsql'], cwd=arcadia)
    completed('kitsql')
    setup = [python, REPO_ROOT / 'scripts/ensure-kit-aisuite.py', '--source-root', arcadia]
    if not (HOME_DIR / '.antex/aisuite/kit/antex-import.json').is_file():
        setup += ['--baseline-config', REPO_ROOT / 'antex/config.toml']
    run(setup)
    completed('KIT AISuite')


def apply_cursor_attribution(root=REPO_ROOT, home=HOME_DIR):
    overlay = json.loads((root / 'cursor/cli-config.json').read_text())
    target = home / '.cursor/cli-config.json'
    current = json.loads(target.read_text()) if target.is_file() else {}
    current['attribution'] = overlay['attribution']
    encoded = json.dumps(current, indent=2) + '\n'
    if not target.exists() or target.read_text() != encoded:
        atomic_write(target, encoded)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=('render', 'preflight', 'apply', 'reload'))
    parser.add_argument('--profile', choices=('personal', 'work'), default='work', help='default: work (legacy restore)')
    parser.add_argument('--label', help='single LaunchAgent to restart; required for reload only')
    args = parser.parse_args()
    profile = args.profile
    if args.action == 'reload':
        if args.label not in dict(launch_agents(profile)).values():
            parser.error('reload requires --label naming a LaunchAgent in this profile')
    elif args.label:
        parser.error('--label is only valid for reload')
    if sys.platform != 'darwin':
        return 0
    try:
        if args.action == 'render':
            render(profile=profile)
        elif args.action == 'reload':
            register(profile, args.label, reload=True)
        else:
            arcadia = preflight(profile)
            if args.action == 'preflight':
                print(f'macOS {profile} prerequisites checked.')
                return 0
            for _, label in launch_agents(profile):
                plist_path(label)
            apply_cursor_attribution(home=HOME_DIR)
            completed('Cursor attribution')
            configure_desktop(profile)
            if arcadia is not None:
                configure_agents(arcadia)
    except (OSError, RuntimeError, ValueError, plistlib.InvalidFileException, subprocess.SubprocessError) as error:
        print(f'macOS {profile} setup incomplete: {error}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
