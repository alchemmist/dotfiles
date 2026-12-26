#!/bin/sh
# Explicit Arch snapshot only. Never stage files or invoke an AUR helper.
set -eu
export LC_ALL=C

if [ "$(uname -s)" != Linux ] || ! grep -Eq '^ID=(arch|"arch")$' /etc/os-release; then
    echo 'Package snapshots require Arch Linux.' >&2
    exit 1
fi
for tool in pacman sort mktemp cp mv rm dirname mkdir; do
    command -v "$tool" >/dev/null || { echo "Missing command: $tool" >&2; exit 1; }
done

unset CDPATH
script_dir=$(dirname "$0")
cd "$script_dir/.."
if [ -L arch ]; then
    echo 'Refusing to write through an arch symlink.' >&2
    exit 1
fi
mkdir -p arch
cd arch
for file in pacman.txt yay.txt; do
    if [ -L "$file" ] || { [ -e "$file" ] && [ ! -f "$file" ]; }; then
        echo "Not a regular file: arch/$file" >&2
        exit 1
    fi
done

tmp=$(mktemp -d .snapshot.XXXXXXXX)
trap 'rm -rf "$tmp"' EXIT
trap 'exit 1' HUP INT TERM

# Do not pipe pacman into sort: POSIX sh would mask a failed query.
pacman -Qqen > "$tmp/native"
pacman -Qqem > "$tmp/foreign"
sort -u "$tmp/native" > "$tmp/pacman.txt"
sort -u "$tmp/foreign" > "$tmp/yay.txt"
if [ ! -s "$tmp/pacman.txt" ]; then
    echo 'Refusing an empty native snapshot.' >&2
    exit 1
fi

# Both outputs are ready. Keep the first original until the second rename succeeds.
if [ -f pacman.txt ]; then
    cp -p pacman.txt "$tmp/original"
fi
# Ignore ordinary interrupts during the two renames and possible rollback.
trap '' HUP INT TERM
mv "$tmp/pacman.txt" pacman.txt
if ! mv "$tmp/yay.txt" yay.txt; then
    if [ -f "$tmp/original" ]; then
        mv "$tmp/original" pacman.txt || {
            trap - EXIT
            echo "Restore arch/pacman.txt from arch/$tmp/original" >&2
        }
    else
        rm -f pacman.txt
    fi
    exit 1
fi
