#!/bin/sh
# cc wrapper — Cygnus 2.7-96Q3 (Sega Saturn) pipeline.
#
#   cpp -> cc1 -> as -> sh-elf-objcopy (-Icoff-sh -Oelf32-sh)
#
# The three compiler stages are DOS binaries, so each runs in its own dosemu2
# session (see rebrew_dosemu_run).  Host cpp does the preprocessing, exactly as
# decomp.me's recipe does, and the final coff-sh -> elf32-sh conversion uses the
# Linux sh-elf-objcopy (the archive's DOS OBJCOPY.EXE does not run).
#
#   cc -c f.c -o f.o
#
# -o names the output (default <stem>.o); every other argument goes to CC1.
# shellcheck source=base/wrapper-common.sh
. /usr/local/lib/rebrew/wrapper-common.sh

rebrew_pick_source "$@"

OUT=""
CC_FLAGS=""
while [ "$#" -gt 0 ]; do
    case "$1" in
        -o)
            [ "$#" -ge 2 ] || rebrew_die "-o requires an output file"
            OUT="$2"
            shift 2
            ;;
        -c) shift ;;
        "$SRC") shift ;;
        *)
            CC_FLAGS="$CC_FLAGS $1"
            shift
            ;;
    esac
done
[ -n "$OUT" ] || OUT="$STEM.o"
case "$SRC" in /*) SRC_ABS="$SRC" ;; *) SRC_ABS="$(pwd)/$SRC" ;; esac
case "$OUT" in /*) OUT_ABS="$OUT" ;; *) OUT_ABS="$(pwd)/$OUT" ;; esac

_work="$(mktemp -d)" || rebrew_die "cannot create a temporary directory"
# shellcheck disable=SC2064  # expand $_work now: the trap runs after it may be unset
trap "rm -rf '$_work'" EXIT
cd "$_work" || rebrew_die "cannot enter temporary directory"

# The DOS preprocessor turns GNU cpp's line-zero markers into invalid line -1
# markers. Keep the numbered source markers for diagnostics.
/usr/bin/cpp -E "$SRC_ABS" > input.i \
    || rebrew_stage_error "$?" "preprocessing $SRC failed"
sed '/^# 0 /d' input.i > dos_src.c || rebrew_die "line filtering for $SRC failed"
unix2dos -q dos_src.c || rebrew_die "line conversion for $SRC failed"

rebrew_dosemu_run "$_work" /opt/saturn-cygnus \
    "CPP.EXE D:\\dos_src.c -o D:\\src_proc.c"
if [ "$DOSEMU_STATUS" -ne 0 ] || [ ! -s "$_work/src_proc.c" ]; then
    _note=$(rebrew_dosemu_failure_note)
    tail -n 12 "$_work/dosemu.log" >&2
    rebrew_stage_error "$DOSEMU_STATUS" "cpp.exe failed for $SRC$_note"
fi

# shellcheck disable=SC2086  # CC_FLAGS is a flag list, word-split
rebrew_dosemu_run "$_work" /opt/saturn-cygnus \
    "CC1.EXE -quiet $CC_FLAGS D:\\src_proc.c -o D:\\output.s"
if [ "$DOSEMU_STATUS" -ne 0 ] || [ ! -s "$_work/output.s" ]; then
    _note=$(rebrew_dosemu_failure_note)
    tail -n 12 "$_work/dosemu.log" >&2
    rebrew_stage_error "$DOSEMU_STATUS" "cc1.exe failed for $SRC$_note"
fi

rebrew_dosemu_run "$_work" /opt/saturn-cygnus \
    "AS.EXE D:\\output.s -o D:\\output.o"
if [ "$DOSEMU_STATUS" -ne 0 ] || [ ! -s "$_work/output.o" ]; then
    _note=$(rebrew_dosemu_failure_note)
    tail -n 12 "$_work/dosemu.log" >&2
    rebrew_stage_error "$DOSEMU_STATUS" "as.exe failed for $SRC$_note"
fi

# The archive's DOS OBJCOPY.EXE cannot do this conversion under dosemu2
# (silent, errorlevel 1), so the Linux sh-elf-objcopy does it — decomp.me's
# own recipe uses sh-elf-objcopy for this step too.
sh-elf-objcopy -Icoff-sh -Oelf32-sh "$_work/output.o" "$OUT_ABS"
