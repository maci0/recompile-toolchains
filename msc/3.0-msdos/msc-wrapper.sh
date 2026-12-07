#!/bin/sh
# Generated from sources.json by generate.py — do not edit; run `make generate`.
# Entrypoint — msc/3.0-msdos
#
# shellcheck source=base/wrapper-common.sh
. /usr/local/lib/rebrew/wrapper-common.sh

set -e
rebrew_pick_source "$@"
rebrew_flags_except_source "$@"

rebrew_dosbox_compile /opt/msc-3.0 msc \
    "set INCLUDE=C:\\INC
set PATH=C:\\BIN;C:\\
C:\\CL.EXE /c $FLAGS SRC.C > C:\\compile.txt" \
    compile.txt
