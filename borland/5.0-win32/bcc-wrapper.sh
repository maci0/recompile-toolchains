#!/bin/sh
# Generated from sources.json by generate.py — do not edit; run `make generate`.
# Entrypoint — borland/5.0-win32
# Compile with Borland C++ 5.0. The object defaults to <source>.obj.
#
# shellcheck source=base/wrapper-common.sh
. /usr/local/lib/rebrew/wrapper-common.sh

set -e
rebrew_pick_source "$@"
rebrew_run /opt/bcc50/BIN/BCC32.EXE -I/opt/bcc50/INCLUDE -L/opt/bcc50/LIB "$@"
