#!/bin/sh
# Generated from sources.json by generate.py — do not edit; run `make generate`.
# Entrypoint — borland/5.01-win32
# Compile with Borland C++ 5.01. The object defaults to <source>.obj.
#
# shellcheck source=base/wrapper-common.sh
. /usr/local/lib/rebrew/wrapper-common.sh

set -e
rebrew_pick_source "$@"
rebrew_run /opt/bcc501/BIN/BCC32.EXE -I/opt/bcc501/INCLUDE -L/opt/bcc501/LIB "$@"
