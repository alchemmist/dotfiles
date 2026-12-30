#!/usr/bin/env bash
# Explicit, networked install. Never called by .tmux.conf.
set -euo pipefail

# Bump these together with the local patches/helper, never track branch tips.
ratio_rev=440e55681e0110c8a63a2e97ed45a62ce626d40a
flash_rev=feb44d0c54a91d6c58b198a1decee9a9ebca06c1
copycat_rev=c0d43c98bad667f2904174ba3da5e57083d0f998
script_dir="$(python3 -c 'import pathlib, sys; print(pathlib.Path(sys.argv[1]).resolve().parent)' "${BASH_SOURCE[0]}")"
plugins_dir="${TMUX_PLUGIN_MANAGER_PATH:-$HOME/.tmux/plugins}"
mkdir -p "$plugins_dir"
stage=$(mktemp -d "$plugins_dir/.install.XXXXXXXX")
trap 'rm -rf "$stage"' EXIT

checkout() {
    local name=$1 repository=$2 revision=$3 dir="$plugins_dir/$1"
    if [[ -e $dir || -L $dir ]]; then
        if [[ ! -d $dir/.git || $(git -C "$dir" rev-parse HEAD) != "$revision" ]]; then
            printf 'Expected %s at %s. Back up and move the existing directory aside before reinstalling.\n' "$revision" "$dir" >&2
            return 1
        fi
    else
        dir="$stage/$name"
        git init -q "$dir" &&
            git -C "$dir" remote add origin "$repository" &&
            git -C "$dir" fetch --depth 1 origin "$revision" &&
            git -C "$dir" checkout -q --detach "$revision" || return 1
    fi
    printf '%s\n' "$dir"
}

# Validate all checkouts before touching any existing files.
flash_dir=$(checkout flash.tmux https://github.com/and-rs/flash.tmux.git "$flash_rev")
copycat_dir=$(checkout tmux-copycat https://github.com/alchemmist/tmux-copycat.git "$copycat_rev")
checkout tmux-pane-ratio-saver https://github.com/higoo-higoo/tmux-pane-ratio-saver.git "$ratio_rev" >/dev/null
helper=scripts/tmux-copycat-fast.py
if ! cmp -s "$script_dir/tmux-copycat-fast.py" "$copycat_dir/$helper" && ! git -C "$copycat_dir" diff --quiet HEAD -- "$helper"; then
    printf 'Refusing to overwrite local changes in %s/%s\n' "$copycat_dir" "$helper" >&2
    exit 1
fi

for patch in "$script_dir"/tmux-flash-{instant,visual}.patch; do
    if ! git -C "$flash_dir" apply --reverse --check "$patch" 2>/dev/null; then
        git -C "$flash_dir" apply "$patch"
    fi
done
(
    cd "$flash_dir"
    if command -v zig >/dev/null 2>&1; then
        zig build -Doptimize=ReleaseFast
    elif command -v uv >/dev/null 2>&1; then
        uv run --with ziglang==0.16.0 python -m ziglang build -Doptimize=ReleaseFast
    else
        printf '%s\n' 'flash.tmux instant input requires Zig 0.16 or uv' >&2
        exit 1
    fi
    cp zig-out/bin/flash_tmux zig-out/bin/flash_tmux_instant
)
if ! cmp -s "$script_dir/tmux-copycat-fast.py" "$copycat_dir/$helper"; then
    cp "$script_dir/tmux-copycat-fast.py" "$copycat_dir/$helper"
fi
for plugin in flash.tmux tmux-copycat tmux-pane-ratio-saver; do
    if [[ -d $stage/$plugin ]]; then
        mv "$stage/$plugin" "$plugins_dir/"
    fi
done
