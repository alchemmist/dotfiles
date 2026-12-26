#!/bin/bash
set -euo pipefail

root="$HOME/Pictures/wallpapers"
packs=()
for dir in "$root"/*; do
    [[ -d $dir/images && ! -L $dir && ! -L $dir/images ]] || continue
    name=${dir##*/}
    [[ $name != *$'\n'* ]] || continue
    packs+=("$name")
done

if (( ${#packs[@]} == 0 )); then
    echo "No wallpaper packs under $root" >&2
    exit 1
fi

selected=$(printf '%s\n' "${packs[@]}" | fzf --prompt='Select wallpaper pack: ') || {
    case $? in
        1|130) exit 0 ;; # no match or cancelled
        *) exit 1 ;;
    esac
}
[[ -n $selected ]] || exit 0

exec "$(dirname "$0")/swww_random.sh" "$selected"
