"""Check helpers used by linked configs, without running Dotter, scripts or hooks."""

import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Only inspect repository sources, never read the user's own configuration.
ENTRY_POINTS = {
    'tmux/.tmux.conf': '.tmux.conf',
    'hammerspoon/init.lua': '.hammerspoon/init.lua',
    'hypr/hyprland.conf': '.config/hypr/hyprland.conf',
    'sway/config': '.config/sway/config',
    'waybar/hypr-config.json': '.config/waybar/hypr-config.json',
    'systemd/battery-monitor.service': '.config/systemd/user/battery-monitor.service',
}
# Commands which use dirname "$0" rather than resolving the deployment symlink.
SIBLINGS = {
    'battery-check.sh': ['battery.sh'],
    'wallpaper_pack_selector.sh': ['swww_random.sh'],
}
HELPER = re.compile(r'(?:~|\$HOME|%h|os\.getenv\("HOME"\) \.\. ")/scripts/([\w.-]+\.(?:sh|py|zsh))\b')


def linked(path, source):
    try:
        return path.samefile(source)
    except (OSError, ValueError):
        return False


def main():
    home = Path.home()
    targets = {}
    count = 0
    for source, target in ENTRY_POINTS.items():
        if not linked(home / target, ROOT / source):
            continue
        count += 1
        for line in (ROOT / source).read_text().splitlines():
            if line.lstrip().startswith(('#', '--', '//')):
                continue
            for helper in HELPER.findall(line):
                targets.setdefault(helper, set()).add(source)
    for name, siblings in SIBLINGS.items():
        if name in targets and linked(home / 'scripts' / name, ROOT / 'scripts' / name):
            for sibling in siblings:
                targets.setdefault(sibling, set()).add(name)
    failures = 0
    for name, consumers in sorted(targets.items()):
        path = home / 'scripts' / name
        if not path.is_file():
            reason = 'broken symlink' if path.is_symlink() else 'missing or not a file'
        elif not os.access(path, os.R_OK):
            reason = 'not readable'
        elif name not in {'tmux-agent-fork.py', 'battery.sh'} and not os.access(path, os.X_OK):
            reason = 'not executable'
        else:
            if not linked(path, ROOT / 'scripts' / name):
                print(f'Custom override: ~/scripts/{name} (not managed by this checkout)')
            continue
        failures += 1
        print(f'{reason}: ~/scripts/{name} (used by {", ".join(sorted(consumers))})')
    print(f'Linked configs: {count}; required helpers: {len(targets)}; failures: {failures}')
    if failures:
        print('Review dotter --dry-run deploy. Do not overwrite local overrides or use --force.')
    return int(bool(failures))


if __name__ == '__main__':
    sys.exit(main())
