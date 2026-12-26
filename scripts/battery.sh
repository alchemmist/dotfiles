#!/bin/bash
# Shared by the notifier and the manual shutdown monitor. Do not act on a
# peripheral's charge, or guess which pack powers a multi-battery system.
read_battery() {
    local supply type scope present
    battery=
    for supply in "${POWER_SUPPLY_ROOT:-/sys/class/power_supply}"/*; do
        [[ -d $supply ]] || continue
        type=$(<"$supply/type") || return 1
        [[ $type == Battery ]] || continue
        if [[ -e $supply/scope ]]; then
            scope=$(<"$supply/scope") || return 1
            [[ $scope != Device ]] || continue
        fi
        if [[ -e $supply/present ]]; then
            present=$(<"$supply/present") || return 1
            [[ $present == 1 ]] || continue
        fi
        if [[ -n $battery ]]; then
            echo 'Multiple system batteries; refusing to guess the charge level.' >&2
            return 1
        fi
        battery=$supply
    done

    if [[ -z $battery ]]; then
        echo 'No system battery found.' >&2
        return 1
    fi
    level=$(<"$battery/capacity") || return 1
    status=$(<"$battery/status") || return 1
    if ! [[ $level =~ ^([0-9]|[1-9][0-9]|100)$ ]]; then
        echo 'Invalid battery capacity.' >&2
        return 1
    fi
    case $status in
        Charging|Discharging|Full|'Not charging') ;;
        *) echo 'Unknown battery status.' >&2; return 1 ;;
    esac
}
