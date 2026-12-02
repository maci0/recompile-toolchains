#!/bin/sh
# Generated from sources.json by generate.py — do not edit; run `make generate`.
# Entrypoint — ido/5.3-cxx-n64
#
# shellcheck source=base/wrapper-common.sh
. /usr/local/lib/rebrew/wrapper-common.sh

_compile=no
for _a in "$@"; do
    [ "$_a" != -c ] || _compile=yes
done
_output=no
for _a in "$@"; do
    if [ "$_output" = yes ]; then _output=no; continue; fi
    case "$_a" in
        -o) _output=yes; continue ;;
        -*|*.C|*.cc|*.c|*.cxx|*.c++) continue ;;
        *) ;;
    esac
    if [ "$_compile" = yes ] && [ -f "$_a" ]; then
        echo "rebrew: $_a: ido-5.3-cxx accepts .C, .cc, .c, .cxx and .c++ sources; its driver ignores any other suffix" >&2
        exit 2
    fi
done
rebrew_exec /opt/ido-5.3-c++/usr/bin/qemu-irix -silent -L /opt/ido-5.3-c++ /opt/ido-5.3-c++/usr/lib/CC -I /opt/ido-5.3-c++/usr/include "$@"
