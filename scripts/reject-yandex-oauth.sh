#!/bin/bash
# Scan the whole index, including binary blobs. Never log matching text.
export LC_ALL=C

# -z separates path and line number even when a path contains colons/newlines.
git grep --cached --full-name --no-color --no-heading --no-break --no-column \
    -a -n -z -o -E 'y1__[A-Za-z0-9_-]{20,}' -- :/ 2>/dev/null |
    while IFS= read -r -d '' path && IFS= read -r -d '' number && IFS= read -r _; do
        printf '%q:%s\n' "$path" "$number"
    done >&2
status=${PIPESTATUS[0]}
case $status in
    0) echo 'Refusing commit: Yandex OAuth token in the index.' >&2; exit 1 ;;
    1) exit 0 ;;
    *) echo "Could not scan the Git index (git grep exited $status)." >&2; exit "$status" ;;
esac
