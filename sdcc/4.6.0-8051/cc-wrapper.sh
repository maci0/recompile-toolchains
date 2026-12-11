#!/bin/bash
# Generated from sources.json by generate.py — do not edit; run `make generate`.
# Entrypoint — sdcc/4.6.0-8051
#
# shellcheck source=base/wrapper-common.sh
. /usr/local/lib/rebrew/wrapper-common.sh
compile=no
for arg in "$@"; do
    [ "$arg" != -c ] || compile=yes
done
if [ "$compile" == no ]; then
    rebrew_exec /opt/sdcc-4.6.0/bin/sdcc -mmcs51 "$@"
fi
set -euo pipefail
out=""
args=()
while [ "$#" -gt 0 ]; do
    case "$1" in
        -o)
            [ "$#" -ge 2 ] && [ -n "$2" ] || rebrew_die "-o requires an output file"
            out="$2"; shift 2 ;;
        *) args+=("$1"); shift ;;
    esac
done
rebrew_pick_source "${args[@]}"
[ -n "$out" ] || out="$STEM.rel"
src=$(realpath -- "$SRC")
out=$(realpath -m -- "$out")
[ "$src" != "$out" ] || rebrew_die "source and output must be different files"
work=$(mktemp -d) || rebrew_die "cannot create a temporary directory"
target=""
trap 'rm -rf -- "$work"; [ -z "$target" ] || rm -f -- "$target"' EXIT
object="$work/object.rel"
( rebrew_exec /opt/sdcc-4.6.0/bin/sdcc -mmcs51 "${args[@]}" -o "$object" )
[ -s "$object" ] || rebrew_die "compiler produced no object"
target=$(mktemp "${out}.tmp.XXXXXX")
cp --preserve=mode -- "$object" "$target"
mv -fT -- "$target" "$out"
