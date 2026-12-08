#!/bin/sh
# Generated from sources.json by generate.py — do not edit; run `make generate`.
# Entrypoint — borland/tcpp-1.0-msdos
#
# shellcheck source=base/wrapper-common.sh
. /usr/local/lib/rebrew/wrapper-common.sh

set -e
rebrew_pick_source "$@"
rebrew_flags_except_source "$@"

rebrew_dosbox_compile /opt/borland-tcpp-1.0 tcc \
    "set INCLUDE=C:\\INCLUDE
set PATH=C:\\BIN;C:\\
C:\\BIN\\TCC.EXE -IC:\\INCLUDE -c -oSRC.OBJ $FLAGS SRC.C > C:\\compile.txt" \
    compile.txt
