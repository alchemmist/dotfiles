#!/usr/bin/env bash
set -euo pipefail

# Single-pack entry point: run from wallpapers/<pack>.
exec python3 "$(dirname "$0")/wallpaper-pages.py" "${REPO_ROOT:?Set REPO_ROOT}" --current-pack "$@"
