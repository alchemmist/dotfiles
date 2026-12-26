#!/bin/sh
# tmux may start before the interactive shell adds the Go bin directory.
set -eu

notify() {
    if [ -n "${TMUX:-}" ]; then
        tmux display-message "$1" || printf '%s\n' "$1" >&2
    else
        printf '%s\n' "$1" >&2
    fi
}

PATH="$PATH:${GOPATH:-$HOME/go}/bin:$HOME/applications/go/bin:$HOME/go/bin"
if ! command -v lazy-tmux >/dev/null 2>&1; then
    notify 'lazy-tmux: executable not found in PATH or Go bin directories'
    exit 127
fi
if [ "${1:-}" != daemon ]; then
    exec lazy-tmux "$@"
fi

umask 077
state="${XDG_STATE_HOME:-$HOME/.local/state}/lazy-tmux"
if ! mkdir -p "$state" || ! log=$(mktemp "$state/daemon.XXXXXXXX"); then
    notify "lazy-tmux: cannot create log in $state"
    exit 1
fi

# A reload must not truncate the active daemon's log or read stale errors.
if lazy-tmux "$@" >"$log" 2>&1; then
    exit 0
else
    status=$?
fi
# The CLI uses exit 1 both for lock contention and unrelated startup errors.
if grep -Fxq 'lazy-tmux: run daemon: daemon already running' "$log"; then
    rm -f "$log"
    notify 'lazy-tmux daemon already running'
    exit 0
fi
notify "lazy-tmux daemon failed (exit $status); see $log"
exit "$status"
