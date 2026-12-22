#!/bin/sh
# Generated from sources.json by generate.py — do not edit; run `make generate`.
# Entrypoint — psp-gcc/1.3.1-psp
# cc wrapper — PSP GCC (mipsallegrex).
#
# The vendor driver is a 32-bit i386 binary and finds its cc1/binutils through
# the prefix baked in at build time, so this wrapper only normalizes `-o` and
# forwards every other flag.
#
# cc -c f.c -o f.o
#
# The driver prints a `pspspecs not found` warning: those scripts are for
# linking, and compiling does not need them.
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
case "$SRC" in /*) SRC_ABS="$SRC" ;; *) SRC_ABS="$(pwd)/$SRC" ;; esac
case "$OUT" in /*) OUT_ABS="$OUT" ;; *) OUT_ABS="$(pwd)/$OUT" ;; esac

rebrew_exec /usr/local/psp/devkit/bin/gcc -c "$@" -o "$OUT_ABS" "$SRC_ABS"
