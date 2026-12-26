#!/bin/bash
set -euo pipefail

root="$HOME/Pictures/wallpapers"
state="${XDG_STATE_HOME:-$HOME/.local/state}/wallpapers"
current="$state/current-wallpaper"

# One link records both the last successful image and the chosen pack.
pack=${1:-nature}
if (( $# == 0 )) && [[ -L $current ]]; then
    previous=$(readlink "$current")
    relative=${previous#"$root"/}
    pack=${relative%%/*}
    if [[ $previous != "$root/$pack/images/"* ]]; then
        echo "Invalid wallpaper state: $current" >&2
        exit 1
    fi
fi

dir="$root/$pack/images"
if [[ -z $pack || $pack == .* || $pack == */* || ! -d $dir || -L $dir || -L $root/$pack ]]; then
    echo "Invalid wallpaper pack: $pack" >&2
    exit 1
fi

shopt -s nullglob nocaseglob
images=()
script=$(readlink -f "$0")
for file in "$dir"/*.{jpg,jpeg,png,webp,gif}; do
    [[ -f $file && -r $file ]] || continue
    if [[ -L $file ]]; then
        # Recursive Dotter deployments link each image to its source in this repo.
        original="${script%/*}/../wallpapers/$pack/images/${file##*/}"
        [[ ! -L $original && $file -ef $original ]] || continue
    fi
    images+=("$file")
done

if (( ${#images[@]} == 0 )); then
    echo "No wallpaper images in $dir" >&2
    exit 1
fi
img=${images[RANDOM % ${#images[@]}]}

mkdir -p "$state"
if [[ -e $current && ! -L $current ]]; then
    echo "Refusing to overwrite $current" >&2
    exit 1
fi

awww img "$img" \
  --transition-type any \
  --transition-fps 60 \
  --transition-step 90 \
  --transition-duration 1.2 \
  --transition-angle 40

ln -sfn "$img" "$current"
