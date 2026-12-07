#!/bin/sh
# Generated from sources.json by generate.py — do not edit; run `make generate`.
# Entrypoint — quickc/2.51-msdos
#
# shellcheck source=base/wrapper-common.sh
. /usr/local/lib/rebrew/wrapper-common.sh

set -e
rebrew_pick_source "$@"
rebrew_flags_except_source "$@"

rebrew_dosbox_compile /opt/quickc-2.51 quickc \
    "set INCLUDE=C:\\INCLUDE
set PATH=C:\\BIN;C:\\
C:\\BIN\\QCL.EXE /c $FLAGS SRC.C > C:\\compile.txt" \
    compile.txt
