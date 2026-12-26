#!/bin/bash
# Optional systemd system-sleep hook (runs as root). Only undo our own change.
set -eu
export LC_ALL=C
marker=/run/dotfiles-wifi-disabled

case ${1:-} in
    pre)
        rm -f -- "$marker"
        wifi=$(nmcli radio wifi)
        case $wifi in
            disabled) exit 0 ;;
            enabled) ;;
            *) echo 'Unknown Wi-Fi radio state.' >&2; exit 1 ;;
        esac
        # Check that state can be saved before switching the radio off.
        : > "$marker"
        if ! nmcli radio wifi off; then
            rm -f -- "$marker"
            exit 1
        fi
        ;;
    post)
        [[ -f $marker ]] || exit 0
        sleep 3
        nmcli radio wifi on
        rm -f -- "$marker"
        ;;
esac
