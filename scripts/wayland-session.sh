#!/bin/bash
set -eu
: "${WAYLAND_DISPLAY:?No Wayland session}"
systemctl --user import-environment WAYLAND_DISPLAY XDG_CURRENT_DESKTOP
# Standalone compositors need not start graphical-session.target. Refresh the
# daemon's socket on login, but only if the user opted into this service.
if systemctl --user is-enabled --quiet pinglod.service; then
    systemctl --user restart pinglod.service
fi
