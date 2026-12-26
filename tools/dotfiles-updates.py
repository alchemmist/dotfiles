"""Review a Git update against the last Dotter deployment. Never pull or deploy."""

import argparse
import os
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def git(*args):
    return os.fsdecode(subprocess.check_output(['git', *args], cwd=ROOT))


def review(ref):
    commit = git('rev-parse', '--verify', '--end-of-options', ref + '^{commit}').strip()
    ahead, behind = git('rev-list', '--left-right', '--count', 'HEAD...' + commit).split()
    dirty = bool(git('status', '--porcelain', '--untracked-files=normal'))
    print(f'HEAD vs {commit[:12]}: {ahead} local, {behind} incoming commit(s).')
    if dirty:
        print('Local edits detected. Review git status before updating.')
    if not int(behind):
        return
    if int(ahead):
        print('Not a fast-forward. Showing upstream changes since the common ancestor.')

    changed = git('diff', '--no-ext-diff', '--no-renames', '--name-only', '-z', 'HEAD...' + commit, '--')
    paths = sorted(filter(None, changed.split('\0')))
    cache = ROOT / '.dotter/cache.toml'
    if cache.is_file():
        data = tomllib.loads(cache.read_text())
        links, templates = data['symlinks'], data['templates']
    else:
        print('No default Dotter cache. Showing all paths, not predicting active links.')
        links, templates = {}, {}
    live, rendered, deployment, helpers, other = [], [], [], [], []
    groups = {
        'LIVE link (checkout changes it immediately)': live,
        'Rendered template': rendered,
        'Deployment rules or hooks': deployment,
        'Scripts outside cached links (review deployment after updating)': helpers,
        'Other': other,
    }
    for path in paths:
        if path in links or any(str(parent) in links for parent in Path(path).parents):
            live.append(path)
        elif path in templates:
            rendered.append(path)
        elif path.startswith('.dotter/'):
            deployment.append(path)
        elif path.startswith('scripts/'):
            helpers.append(path)
        else:
            other.append(path)
    for title, files in groups.items():
        if files:
            print(f'{title} ({len(files)}):')
            for path in files[:20]:
                print(f'  {path!r}')
            if len(files) > 20:
                print(f'  ... {len(files) - 20} more')
    print(f'Full review: git diff HEAD...{commit} --')
    print('Cache is a snapshot, not a dependency graph. Check imports and new files too.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('ref', nargs='?', default='@{upstream}', help='already fetched Git ref')
    try:
        review(parser.parse_args().ref)
    except (OSError, KeyError, tomllib.TOMLDecodeError, subprocess.CalledProcessError) as error:
        print(f'Cannot review update ({type(error).__name__}). Check the Git ref and Dotter cache.', file=sys.stderr)
        sys.exit(1)
