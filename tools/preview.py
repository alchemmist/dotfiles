"""Preview tracked Dotter destinations in a disposable HOME, without hooks or file contents."""

import argparse
import json
import os
import re
import shutil
import subprocess
import tempfile
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOTTER = ROOT / '.dotter'
PRESETS = ('community', 'layered', 'linux', 'macos', 'macos-personal')


def selection(names, packages):
    # Presets may have [files] overrides. Never replace those with a bare package list.
    if len(names) == 1 and names[0] in PRESETS:
        return (DOTTER / f'{names[0]}.toml').read_text()
    unknown = set(names) - packages
    if unknown:
        raise ValueError(f'Unknown package(s) or combined preset: {sorted(unknown)}. Use --list.')
    return 'packages = ' + json.dumps(names)


def fixture(root, config):
    # Mirror only indexed source names. In particular, never copy a template body,
    # a real hook, a cache, .private, or an executable into the preview tree.
    (root / '.preview-home').mkdir()
    (root / '.dotter').mkdir()
    (root / '.dotter/global.toml').write_text(config)
    (root / '.dotter/cache.toml').write_text('[symlinks]\n[templates]\n')
    tracked = subprocess.check_output(['git', 'ls-files', '-z'], cwd=ROOT)
    for name in os.fsdecode(tracked).split('\0'):
        if not name or (name.startswith('.') and not name.startswith('.dotter/templates/')):
            continue
        path = root / name
        path.parent.mkdir(exist_ok=True, parents=True)
        path.touch()


def plan(root, local):
    (root / '.dotter/local.toml').write_text(local)
    home = root / '.preview-home'
    result = subprocess.run(
        ['dotter', '--dry-run', 'deploy'], cwd=root, env={'HOME': str(home), 'PATH': os.environ['PATH']},
        stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30, check=False,
    )
    if result.returncode:
        raise ValueError(result.stderr or result.stdout or 'Dotter preview failed')
    lines = re.sub(r'\x1b\[[0-9;]*m', '', result.stdout + result.stderr).splitlines()
    rules = set()
    for line in lines:
        if not line.strip():
            continue
        _, mark, rule = line.partition('[+] ')
        if not mark or f' -> "{home}/' not in rule:
            raise ValueError(f'Unexpected Dotter output (tested on 0.13.5): {line}')
        rules.add(rule.replace(f' -> "{home}/', ' -> "~/'))
    return rules


def show(title, rules, full):
    print(f'{title}: {len(rules)}')
    for rule in sorted(rules)[:None if full else 15]:
        print('  ' + rule)
    if not full and len(rules) > 15:
        print(f'  ... {len(rules) - 15} more; use --all')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('packages', nargs='*', help='one preset or a list of packages (default: community)')
    parser.add_argument('--compare', nargs='+', metavar='PACKAGE', help='compare with another selection')
    parser.add_argument('--list', action='store_true', help='list available package names')
    parser.add_argument('--all', action='store_true', help='print every mapping')
    args = parser.parse_args()
    config = (DOTTER / 'global.toml').read_text()
    packages = set(tomllib.loads(config)) - {'helpers', 'settings'}
    if args.list:
        print('Presets:', ' '.join(PRESETS))
        print('Packages:', ' '.join(sorted(packages)))
        return
    if not shutil.which('dotter'):
        parser.error('Install Dotter 0.13.5 to preview file mappings.')
    first = args.packages or ['community']
    try:
        left = selection(first, packages)
        right = selection(args.compare, packages) if args.compare else None
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            fixture(root, config)
            before = plan(root, left)
            print('Empty HOME · indexed paths only · no hooks, template bodies or .dotter/local.toml')
            if right is None:
                show(' + '.join(first), before, args.all)
            else:
                after = plan(root, right)
                print(f'Shared mappings: {len(before & after)}')
                show('Only in ' + ' + '.join(first), before - after, args.all)
                show('Only in ' + ' + '.join(args.compare), after - before, args.all)
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        parser.error(str(error))


if __name__ == '__main__':
    main()
