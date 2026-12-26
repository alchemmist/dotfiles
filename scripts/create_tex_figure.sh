#!/bin/sh
set -eu
figure_name=$(rofi -dmenu -p 'Enter figure name:') || exit 0
[ -n "$figure_name" ] || exit 0
figures=${FIGURES_DIR:-$HOME/knowledge-base/CU/figures}
result=$(inkscape-figures create "$figure_name" "$figures")
printf '%s' "$result" | wl-copy
printf '%s\n' "$result"
hyprctl dispatch workspace 7
