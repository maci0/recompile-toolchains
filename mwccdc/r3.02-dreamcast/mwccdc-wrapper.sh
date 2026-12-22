#!/bin/sh
# Generated from sources.json by generate.py — do not edit; run `make generate`.
# Entrypoint — mwccdc/r3.02-dreamcast
# mwccdc wrapper: CodeWarrior for Dreamcast command-line compiler.
#
# `mwshc` reads a bare `-c` as `-code`, which takes a value, and reads an absolute
# Unix path as an option. The wrapper drops `-c` and gives absolute source and
# output paths the `Z:` drive that both runners map to `/`.
#
# mwccdc -c f.c -o f.o
#
# shellcheck source=base/wrapper-common.sh
. /usr/local/lib/rebrew/wrapper-common.sh

rebrew_pick_source "$@"

OUT=""
# Rotate the arguments once, leaving the driver's own flags in "$@".
left=$#
while [ "$left" -gt 0 ]; do
    arg="$1"
    shift
    left=$((left - 1))
    case "$arg" in
        -o)
            [ "$left" -gt 0 ] || rebrew_die "-o requires an output file"
            OUT="$1"
            shift
            left=$((left - 1))
            ;;
        -c | "$SRC") ;;
        *) set -- "$@" "$arg" ;;
    esac
done
[ -n "$OUT" ] || OUT="$STEM.o"
case "$SRC" in /*) SRC="Z:$SRC" ;; *) ;; esac
case "$OUT" in /*) OUT="Z:$OUT" ;; *) ;; esac

rebrew_run /opt/mwccdc-r3.02/mwshc.exe "$@" -o "$OUT" "$SRC"
