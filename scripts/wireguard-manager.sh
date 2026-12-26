#!/usr/bin/env bash
set -eu

case ${1:-} in
    -s|--status) action=status ;;
    -t|--toggle) action=toggle ;;
    *) echo "Usage: $0 --status|--toggle" >&2; exit 2 ;;
esac

# A successful list without wg0 is different from a failed query. Never
# prompt for a password from Waybar, including on click.
if ! interfaces=$(sudo -n wg show interfaces); then
    if [[ $action == toggle ]]; then
        echo 'Cannot determine wg0 status; not toggling.' >&2
        exit 1
    fi
    # Waybar needs a successful exit to display this state.
    echo '{"text":"Unknown","class":"unknown","alt":"unknown","tooltip":"VPN: status unavailable"}'
elif [[ " $interfaces " == *' wg0 '* ]]; then
    if [[ $action == toggle ]]; then
        exec sudo -n wg-quick down wg0
    fi
    echo '{"text":"Connected","class":"connected","alt":"connected","tooltip":"VPN: connected"}'
else
    if [[ $action == toggle ]]; then
        exec sudo -n wg-quick up wg0
    fi
    echo '{"text":"Disconnected","class":"disconnected","alt":"disconnected","tooltip":"VPN: disconnected"}'
fi
