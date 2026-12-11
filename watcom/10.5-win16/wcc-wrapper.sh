#!/bin/sh
# Generated from sources.json by generate.py — do not edit; run `make generate`.
# Entrypoint — watcom/10.5-win16
# wcc wrapper: Watcom C/C++ 10.5 16-bit compiler from the full CD.
#
# Invoke:  wcc [flags...] <source.c>
#
# BINNT/WCC.EXE loads BINW/WCC.EXE. The image also holds WLINK, WLIB, WASM
# and WDISASM in BINNT and the LIB286 runtime and Windows import libraries,
# which the compiler-only watcom-10.x archives lack. Runs under wibo: the CD's
# WLINK prints nothing under wine. INCLUDE and WATCOM are Z: paths in the image
# environment because Watcom rejects Unix '/' in them.
#
# shellcheck source=base/wrapper-common.sh
. /usr/local/lib/rebrew/wrapper-common.sh

set -e
rebrew_run /opt/watcom-10.5-cd/BINNT/WCC.EXE "$@"
