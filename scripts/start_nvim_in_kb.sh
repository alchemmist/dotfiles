#!/bin/sh
set -eu
CDPATH='' cd "${KB_DIR:-$HOME/CU}"
exec nvim
