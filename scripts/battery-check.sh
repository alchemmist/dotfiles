#!/bin/bash
set -eu
umask 077
# shellcheck source=scripts/battery.sh
source "$(dirname -- "$0")/battery.sh"

: "${XDG_RUNTIME_DIR:?No user runtime directory}"
if [[ $XDG_RUNTIME_DIR != /* || ! -d $XDG_RUNTIME_DIR || ! -O $XDG_RUNTIME_DIR ]]; then
    echo 'Invalid user runtime directory.' >&2
    exit 1
fi
state="$XDG_RUNTIME_DIR/battery-check.state"
if [[ -L $state || ( -e $state && ! -f $state ) ]]; then
    echo 'Unsafe battery state file.' >&2
    exit 1
fi
charge_target=85

read_battery
if [[ $status == Discharging && $level -le 5 ]]; then
    event=critical
    title='⚠️ Battery critically low'
    urgency=critical
elif [[ $status == Discharging && $level -le 15 ]]; then
    event=low
    title='🔌 Charging needed'
    urgency=critical
elif [[ $status == Full || ( $status == Charging && $level -ge $charge_target ) ]]; then
    event=charged
    title='⚡ Charge target reached'
    urgency=normal
else
    rm -f -- "$state"
    exit 0
fi

if [[ -f $state && $(<"$state") == "$event" ]]; then
    exit 0
fi
notify-send -u "$urgency" "$title" "Battery: ${level}%"
printf '%s\n' "$event" > "$state"
