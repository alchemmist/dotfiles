#!/bin/bash
# Foreground only; use the system power policy for unattended shutdowns.
set -eu
# shellcheck source=scripts/battery.sh
source "$(dirname -- "$0")/battery.sh"

threshold=10
previous=
while true; do
    read_battery
    if [[ $status == Discharging && $level -le $threshold ]]; then
        [[ $previous == "$battery" ]] && break
        previous=$battery
    else
        previous=
    fi
    sleep 60
done

printf 'Warning: battery at %s%%. Type poweroff to shut down now, or Enter to cancel: ' "$level" >&2
if ! read -r answer || [[ $answer != poweroff ]]; then
    exit 0
fi

# The charger may have been connected while waiting for input.
read_battery
if [[ $battery != "$previous" || $status != Discharging || $level -gt $threshold ]]; then
    echo 'Battery conditions changed; cancelled.' >&2
    exit 0
fi
exec systemctl --no-ask-password poweroff
