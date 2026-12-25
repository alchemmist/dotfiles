#!/bin/sh
set -eu
case $(uname -s) in
    Darwin) dir="$HOME/Library/Application Support/rtk" ;;
    Linux) dir="${XDG_CONFIG_HOME:-$HOME/.config}/rtk" ;;
    *) exit 0 ;;
esac
repo=$(cd "$(dirname "$0")/.." && pwd -P)
file="$dir/filters.toml"
[ -L "$file" ] && [ "$file" -ef "$repo/rtk/filters.toml" ] || exit 0
if ! command -v rtk >/dev/null; then
    echo 'Install RTK 1.4+ and rerun dotter to activate Arcadia filters.' >&2
    exit 0
fi
work=$(mktemp -d)
trap 'rm -d "$work"' EXIT
(cd "$work" && rtk trust --yes)
