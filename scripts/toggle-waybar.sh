#!/usr/bin/env bash
set -u

config_dir="${XDG_CONFIG_HOME:-$HOME/.config}/waybar"
WAYBAR_CMD=(waybar --config "$config_dir/hypr-config.json" --style "$config_dir/hypr-style.css")

has_waybar() {
    pgrep -u "$EUID" -x waybar >/dev/null 2>&1
}

start_waybar() {
    hyprctl keyword general:gaps_out "8, 15, 15, 15" >/dev/null 2>&1 || true
    setsid "${WAYBAR_CMD[@]}" >/dev/null 2>&1 &
}

stop_waybar() {
    pkill -u "$EUID" -x waybar >/dev/null 2>&1 || true
    hyprctl keyword general:gaps_out "15, 15, 15, 15" >/dev/null 2>&1 || true
}

if has_waybar; then
    stop_waybar
else
    start_waybar
fi
