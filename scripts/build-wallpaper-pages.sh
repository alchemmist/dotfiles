#!/usr/bin/env bash
set -euo pipefail

# --dry-run reports unreferenced PNGs; --list-outputs prints a NUL-delimited
# Git path list. Neither option renders images or modifies the repository.
exec python3 "$(dirname "$0")/wallpaper-pages.py" "${REPO_ROOT:-$PWD}" "$@"
