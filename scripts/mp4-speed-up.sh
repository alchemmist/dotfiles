#!/bin/bash
# Example: mp4-speed-up.sh [--overwrite] 2.5 input.mp4 output_2.5x.mp4
set -euo pipefail
export LC_ALL=C

overwrite=false
if [[ ${1-} == --overwrite ]]; then
    overwrite=true
    shift
fi
if [[ $# != 3 || ! -f $2 || -z $3 ]]; then
    echo 'Usage: mp4-speed-up.sh [--overwrite] SPEED INPUT_FILE OUTPUT_FILE' >&2
    exit 2
fi

speed=$1
input=$2
output=$3
[[ $input == /* ]] || input=./$input
[[ $output == /* ]] || output=./$output
if [[ -L $output || -e $output && ($overwrite == false || ! -f $output || $output -ef $input) ]]; then
    printf 'Refusing to replace: %s\n' "$output" >&2
    exit 1
fi

# Reject expressions before passing a number to awk or the ffmpeg filter parser.
# Halving must strictly decrease the value: this also rejects overflow to infinity.
if [[ ! $speed =~ ^([0-9]+([.][0-9]*)?|[.][0-9]+)([eE][+-]?[0-9]+)?$ ]] ||
    ! tempo=$(awk -v speed="$speed" 'BEGIN {
        n = speed + 0
        if (!(n > 0 && n / 2 < n)) exit 1
        while (n > 2)   { printf "atempo=2,"; n /= 2 }
        while (n < 0.5) { printf "atempo=0.5,"; n *= 2 }
        printf "atempo=%.17g", n
    }'); then
    echo 'Speed must be a finite positive number.' >&2
    exit 2
fi

opts=(-map 0:v:0 -vf "setpts=PTS/$speed")
audio=$(ffprobe -v error -select_streams a:0 -show_entries stream=index -of csv=p=0 "$input")
if [[ -n $audio ]]; then
    opts+=(-map 0:a:0 -af "$tempo")
fi

# Encode beside the destination, never into a pre-existing file, even with --overwrite.
tmp=$(mktemp -d "${output%/*}/.mp4-speed-up.XXXXXX")
trap 'rm -rf -- "$tmp"' EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
ffmpeg -nostdin -n -i "$input" "${opts[@]}" "$tmp/video.mp4"
if [[ $overwrite == true ]]; then
    mv -f "$tmp/video.mp4" "$output"
else
    ln "$tmp/video.mp4" "$output"
fi
