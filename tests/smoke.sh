#!/bin/sh
# smoke.sh — build and compile with one image per runtime class.
#
# `make lint`/`make test` are file-level checks: they can prove a Dockerfile's
# pins are present and its contract is met, but not that the image produces an
# object.  This is the smallest runnable version of the check every image in
# this repo passed by hand before it landed — the class of bug it catches is
# "the build succeeds and the wrapper runs, but the compiler emits nothing",
# which has shipped here more than once (see docs/ADDING-TOOLCHAIN.md).
#
# Usage:  tests/smoke.sh [profile ...]     (default: one image per runtime)
#
# Set REBREW_SMOKE_BUILT=1 to run locally built images under PREFIX.
# Needs Docker and network access for the first build of each image.  The
# dosemu2 images additionally need /dev/kvm (GitHub's ubuntu runners have it)
# and are skipped with a message where it is missing, so the same script runs
# on a developer machine and in CI.
#
# Wine images need an engine whose default seccomp profile lets a 32-bit
# process create a socket: Docker 29.4.2 ships moby/profiles seccomp v0.2.2,
# which answers socketcall(2) with ENOSYS, so every wineserver (32-bit here)
# dies with "socket: Function not implemented" (reverted in v0.2.3, Docker
# 29.4.3).  The first Wine case probes the engine; where it refuses, the Wine
# cases run with `--security-opt seccomp=unconfined` and say so.  The last
# line counts the cases that ran, ran unconfined, were skipped and failed.
set -eu

REPO="$(cd "$(dirname "$0")/.." && pwd)"
cd "$REPO"
PREFIX="${PREFIX:-rebrew}"

# The expected fragments below are deliberately loose: they must hold for any
# file(1) magic database, which words the same object differently across
# distributions ("Intel i386 COFF" here, "Intel 80386 COFF" on Ubuntu).  They
# still catch the failure this harness exists for — an empty object, or one for
# the wrong target.
command -v file >/dev/null 2>&1 || {
    echo "smoke: the file(1) command is required to identify the artifacts" >&2
    exit 1
}

# Scratch lives in the repository's ignored .scratch/, on disk: never a tmpfs.
mkdir -p "$REPO/.scratch"
scratch="$(mktemp -d "$REPO/.scratch/smoke.XXXXXX")"
trap 'rm -rf "$scratch"' EXIT

fail=0
ran=0
unconfined=0
skipped=0
# Set by wine_probe: "" until probed, then "ok" or "refused".
wine_engine=""
# Wine start-up plus the wrapper's 5 s grace and its TERM; a spin left to the
# 600 s watchdog fails this bound.
FATAL_STOP_LIMIT_SECS=30

# wine_probe <tag> — once per run, whether the engine lets the 32-bit
# wineserver in <tag> create its socket.  A healthy server waits for clients
# until `timeout` stops it (124); a refused one exits at once.
wine_probe() {
    [ -z "$wine_engine" ] || return 0
    if docker run --rm --pull=never --network=none --entrypoint timeout "$1" \
        3 /usr/lib/wine/wineserver32 -f -p0 >"$scratch/probe.log" 2>&1; then
        _status=0
    else
        _status=$?
    fi
    if [ "$_status" -ne 124 ] && grep -q 'socket: Function not implemented' "$scratch/probe.log"; then
        wine_engine=refused
        echo "-- this engine's seccomp profile refuses a 32-bit socket (wineserver: socket: Function not implemented); Wine cases run with --security-opt seccomp=unconfined"
    else
        wine_engine=ok
    fi
}

# Everything except the fixture and the wrapper's declared DOSBox log is an output.
artifacts() {
    find "$1" -mindepth 1 ! -path "$1/$source" ! -path "$1/${diagnostic:-$source}"
}

# run_case <profile> <arguments> <artifact> <expected-fragment> [extra docker args...]
# `arguments` is the image's own documented invocation (they differ: cl takes
# /c, bcc32 -c, the DOSBox and dosemu2 wrappers -c -o), and `artifact` is the
# file that invocation produces (DOSBox FAT-uppercases names).  `source` is
# the fixture the case compiles: C by default, since delphi-1.0 is a Pascal
# compiler and its wrapper would otherwise fail on the fixture, not the image.
run_case() {
    profile="$1"
    args="$2"
    artifact_name="$3"
    expect="$4"
    shift 4
    host_dir="$(sh tests/manifest_field.sh "$profile" host_dir)"
    if [ -z "$host_dir" ]; then
        echo "FAIL $profile: not in sources.json" >&2
        fail=$((fail + 1))
        return 0
    fi
    runner="$(sh tests/manifest_field.sh "$profile" runner)"
    if [ "$runner" = dosemu2 ]; then
        if [ ! -e /dev/kvm ]; then
            echo "-- skipping $profile: no /dev/kvm on this host"
            skipped=$((skipped + 1))
            return 0
        fi
        set -- "$@" --device /dev/kvm
    fi
    tag="$PREFIX/${host_dir%%/*}:${host_dir#*/}"
    echo "== $profile ($tag)"
    fixture="$(mktemp -d "$scratch/case.XXXXXX")"
    work="$fixture/valid"
    reject="$fixture/invalid"
    log="$fixture/compile.log"
    # The image user is uid 1000 and CI runs as uid 1001.
    mkdir -m 777 "$work" "$reject"
    diagnostic="$(sh tests/manifest_field.sh "$profile" log)"
    case "$args" in
        t.dpr)
            source=t.dpr
            diagnostic=dccout.txt
            printf 'program Hello; begin WriteLn(42); end.\n' > "$work/$source"
            printf 'program Hello; begin WriteLn(42 + ); end.\n' > "$reject/$source"
            ;;
        *)
            case "$args" in
                *t.cpp*) source=t.cpp ;;
                *t.cc*) source=t.cc ;;
                *) source=t.c ;;
            esac
            case "$profile" in
                msc-3.0|msc-4.0)
                    printf 'int f(x) int x; { return x + 1; }\n' > "$work/$source"
                    printf 'int f(x) int x; { return (x + ); }\n' > "$reject/$source"
                    ;;
                ido-5.3-mipspro6.2-cxx)
                    # At -O2 the v1.4 recompile's uopt aborts on this array new and delete.
                    printf 'class A { public: A(); virtual ~A(); int x; };\nA *mk(int n) { return new A[n]; }\nvoid rm(A *p) { delete[] p; }\n' > "$work/$source"
                    printf 'int f(int x) { return (x + ); }\n' > "$reject/$source"
                    ;;
                *)
                    printf 'int f(int x) { return x + 1; }\n' > "$work/$source"
                    printf 'int f(int x) { return (x + ); }\n' > "$reject/$source"
                    ;;
            esac
            ;;
    esac
    chmod 644 "$work/$source" "$reject/$source"
    ran=$((ran + 1))
    if [ "${REBREW_SMOKE_BUILT:-0}" != 1 ] &&
        ! PREFIX="$PREFIX" ./build.sh "$host_dir" >"$fixture/build.log" 2>&1; then
        echo "FAIL $profile: build failed" >&2
        tail -20 "$fixture/build.log" >&2
        fail=$((fail + 1))
        return 0
    fi
    if [ "$runner" = wine ]; then
        wine_probe "$tag"
        if [ "$wine_engine" = refused ]; then
            set -- "$@" --security-opt seccomp=unconfined
            unconfined=$((unconfined + 1))
        fi
    fi
    # shellcheck disable=SC2086  # args are a deliberately word-split list
    if ! docker run --rm --pull=never --network=none "$@" -v "$work":/work -w /work "$tag" \
        $args >"$log" 2>&1; then
        echo "FAIL $profile: compile failed" >&2
        tail -20 "$log" >&2
        fail=$((fail + 1))
        return 0
    fi
    # DOSBox keeps the stem's case and uppercases the extension (t.OBJ), and
    # Borland writes .obj for a .c source, so match the name case-insensitively.
    artifact="$(find "$work" -maxdepth 1 -type f -iname "$artifact_name")"
    outputs="$(artifacts "$work")"
    if [ "$outputs" != "$artifact" ] || [ ! -s "$artifact" ]; then
        printf 'FAIL %s: expected exactly %s, found [%s]\n' "$profile" "$artifact_name" "$outputs" >&2
        tail -20 "$log" >&2
        fail=$((fail + 1))
        return 0
    fi
    # Identify the target as well as checking that the compiler emitted bytes.
    kind="$(file -b "$artifact")"
    # file(1) reports "data" for Xbox 360 COFF, machine 0x1f2 (big-endian PowerPC).
    case "$(od -An -tx2 --endian=little -N2 "$artifact")" in
        *01f2) kind="PowerPC big-endian COFF object" ;;
        *) ;;
    esac
    if [ -n "$expect" ] && ! printf '%s' "$kind" | grep -q "$expect"; then
        echo "FAIL $profile: object is '$kind' (wanted $expect)" >&2
        fail=$((fail + 1))
        return 0
    fi
    # Exit 124 and above includes Docker, timeout, and runner failures.
    # shellcheck disable=SC2086  # args are a deliberately word-split list
    if docker run --rm --pull=never --network=none "$@" -v "$reject":/work -w /work "$tag" \
        $args >"$log" 2>&1; then
        status=0
    else
        status=$?
    fi
    outputs="$(artifacts "$reject")"
    if [ "$status" -eq 0 ] || [ "$status" -ge 124 ] || [ -n "$outputs" ]; then
        printf 'FAIL %s: invalid source exited %s, outputs [%s]\n' "$profile" "$status" "$outputs" >&2
        tail -20 "$log" >&2
        fail=$((fail + 1))
        return 0
    fi
    # Valid C after a failing directive: only the preprocessor rejects it, which
    # a multi-stage wrapper piping cpp into the compiler cannot see without its
    # status.  Compilers measured to warn on #error and compile, as the original
    # does, keep only the missing-include check: IDO 5.3 and 7.1 measured in
    # docs/REJECTION-SMOKE-1.19.5.md, IDO 5.2, 6.0 and MIPSpro 7.4.4 in
    # docs/REJECTION-SMOKE-1.19.6.md; IDO 6.2 v1.5 emitted Warning 605
    # and an object in the same probe.
    for preprocess in error include; do
        [ "$source" != t.dpr ] || break
        case "$preprocess:$profile" in
            error:ido-5.2|error:ido-5.3|error:ido-5.3-irix|error:ido-5.3-linux|error:ido-6.0|error:ido-6.2 \
                |error:ido-7.1|error:ido-7.1-linux|error:ido-mipspro-744)
                continue ;;  # cfe: Warning 605
            *) ;;
        esac
        case "$preprocess" in
            error) directive='#error smoke preprocessing failure' ;;
            *) directive='#include "rebrew-smoke-absent.h"' ;;
        esac
        pre="$fixture/cpp-$preprocess"
        mkdir -m 777 "$pre"
        { printf '%s\n' "$directive"; cat "$work/$source"; } > "$pre/$source"
        chmod 644 "$pre/$source"
        # shellcheck disable=SC2086  # args are a deliberately word-split list
        if docker run --rm --pull=never --network=none "$@" -v "$pre":/work -w /work "$tag" \
            $args >"$log" 2>&1; then
            status=0
        else
            status=$?
        fi
        outputs="$(artifacts "$pre")"
        if [ "$status" -eq 0 ] || [ "$status" -ge 124 ] || [ -n "$outputs" ]; then
            printf 'FAIL %s: failed #%s preprocessing exited %s, outputs [%s]\n' \
                "$profile" "$preprocess" "$status" "$outputs" >&2
            tail -20 "$log" >&2
            fail=$((fail + 1))
            return 0
        fi
    done
    case "$profile" in
        msvc-6.0-sp5|msvc-6.0-sp6)
            hung="$fixture/hung"
            mkdir -m 777 "$hung"
            cp "$work/$source" "$hung/"
            # Delay the loader while exercising the image's normal entrypoint and watchdog.
            printf '%s\n' '#!/bin/sh' 'echo "smoke: compiler wait fixture" >&2' 'exec sleep 30' > "$fixture/wine"
            chmod 755 "$fixture/wine"
            # shellcheck disable=SC2086  # args are a deliberately word-split list
            if docker run --rm --pull=never --network=none "$@" -e REBREW_RUNNER_TIMEOUT=1 \
                -v "$hung":/work -v "$fixture/wine":/usr/local/bin/wine:ro -w /work "$tag" \
                $args >"$log" 2>&1; then
                status=0
            else
                status=$?
            fi
            outputs="$(artifacts "$hung")"
            if [ "$status" -ne 124 ] || [ -n "$outputs" ] \
                || ! grep -Fq 'smoke: compiler wait fixture' "$log" \
                || ! grep -Fq 'REBREW_RUNNER_TIMEOUT' "$log"; then
                printf 'FAIL %s: hung compiler exited %s, outputs [%s]\n' "$profile" "$status" "$outputs" >&2
                tail -20 "$log" >&2
                fail=$((fail + 1))
                return 0
            fi
            echo "ok  $profile: hung compiler returned 124 without an artifact"
            ;;
        *) ;;
    esac
    case "$profile" in
        msvc-7.1|msvc-8.0|msvc-8.0-portable|msvc-8.0-sp1)
            # These cl.exe builds can spin under Wine after a fatal error.
            # A stand-in runner that prints one and spins must answer 2 fast.
            spin="$fixture/fatal-spin"
            mkdir -m 777 "$spin"
            cp "$work/$source" "$spin/"
            printf '%s\n' '#!/bin/sh' \
                'echo "t.c(1) : fatal error C1189: #error :  smoke fatal fixture"' \
                'exec sleep 60' > "$fixture/fatal-wine"
            chmod 755 "$fixture/fatal-wine"
            started=$(date +%s)
            # shellcheck disable=SC2086  # args are a deliberately word-split list
            if docker run --rm --pull=never --network=none "$@" \
                -v "$spin":/work -v "$fixture/fatal-wine":/usr/local/bin/wine:ro -w /work "$tag" \
                $args >"$log" 2>&1; then
                status=0
            else
                status=$?
            fi
            elapsed=$(($(date +%s) - started))
            outputs="$(artifacts "$spin")"
            if [ "$status" -ne 2 ] || [ -n "$outputs" ] || [ "$elapsed" -gt "$FATAL_STOP_LIMIT_SECS" ]; then
                printf 'FAIL %s: compiler spinning after a fatal error exited %s after %ss, outputs [%s]\n' \
                    "$profile" "$status" "$elapsed" "$outputs" >&2
                tail -20 "$log" >&2
                fail=$((fail + 1))
                return 0
            fi
            echo "ok  $profile: compiler spinning after a fatal error stopped with 2 in ${elapsed}s"
            ;;
        *) ;;
    esac
    if [ "$profile" = "delphi-1.0" ]; then
        delphi_module_names "$tag"
        if [ "$names_failed" -ne 0 ]; then
            fail=$((fail + 1))
            return 0
        fi
        kind="$kind (module names ok)"
    fi
    case "$profile" in
        *-maspsx-4ffa8b5)
            if ! docker run --rm --pull=never --network=none --entrypoint python3 \
                -w /opt/maspsx "$tag" -m unittest discover -s tests -t . \
                >"$work/compile.log" 2>&1; then
                echo "FAIL $profile: upstream maspsx regression tests failed" >&2
                tail -20 "$work/compile.log" >&2
                fail=$((fail + 1))
                return 0
            fi
            ;;
        *) ;;
    esac
    case "$profile" in
        saturn-cygnus-2.7-96Q3-native|shc-5.0r32-sh2|*-daze-0.3.0)
            if ! docker run --rm --pull=never --network=none -v "$work":/work -w /work "$tag" \
                -o t.o -c t.c >"$work/compile.log" 2>&1; then
                echo "FAIL $profile: cannot replace an output named before the source" >&2
                fail=$((fail + 1))
                return 0
            fi
            case "$profile" in
                *-daze-0.3.0)
                    cp "$work/t.c" "$work/expected-source"
                    if docker run --rm --pull=never --network=none -v "$work":/work -w /work "$tag" \
                        -o t.c -c t.c >"$work/compile.log" 2>&1 \
                        || ! cmp -s "$work/t.c" "$work/expected-source"; then
                        echo "FAIL $profile: source/output collision was not refused safely" >&2
                        fail=$((fail + 1))
                        return 0
                    fi
                    ;;
                *) ;;
            esac
            # Failed stages must leave an existing output intact.
            # The container owns its output; unlink it before the host writes a fixture.
            rm -f "$work/t.o"
            printf 'keep existing output\n' > "$work/t.o"
            cp "$work/t.o" "$work/expected"
            printf 'this is not C;\n' > "$work/t.c"
            if docker run --rm --pull=never --network=none -v "$work":/work -w /work "$tag" \
                -o t.o -c t.c >"$work/compile.log" 2>&1; then
                echo "FAIL $profile: accepted invalid C" >&2
                fail=$((fail + 1))
                return 0
            fi
            if ! cmp -s "$work/t.o" "$work/expected"; then
                echo "FAIL $profile: failed compile replaced existing output" >&2
                fail=$((fail + 1))
                return 0
            fi
            ;;
        *) ;;
    esac
    case "$profile" in
        mwccps1-*|mwccdc-*)
            # A plugin given a malformed file spec compiles C as C++ at some path
            # lengths and crashes on the initializer named after the source file.
            deep="$(printf 'd%.0s' 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20)"
            deep="$deep$deep/$deep$deep/$deep$deep"
            mkdir -p "$work/$deep"
            printf 'int class(int new) { return new + 1; }\n' > "$work/k.c"
            cp "$work/k.c" "$work/$deep/k.c"
            printf 'struct A { int v; A(int x) : v(x) {} };\nA one(3);\n' > "$work/g.cpp"
            chmod 644 "$work/k.c" "$work/$deep/k.c" "$work/g.cpp"
            for source in k.c "/work/$deep/k.c" g.cpp; do
                rm -f "$work/s.o"
                if ! docker run --rm --pull=never --network=none -v "$work":/work -w /work "$tag" \
                    -O4 -c "$source" -o s.o >"$work/compile.log" 2>&1 || [ ! -s "$work/s.o" ]; then
                    echo "FAIL $profile: $source did not compile" >&2
                    tail -20 "$work/compile.log" >&2
                    fail=$((fail + 1))
                    return 0
                fi
            done
            if ! grep -aq '__sinit_g[_.]cpp' "$work/s.o"; then
                echo "FAIL $profile: the static initializer is not named after g.cpp" >&2
                fail=$((fail + 1))
                return 0
            fi
            ;;
        *) ;;
    esac
    echo "ok  $profile: $kind, invalid source rejected without an artifact"
    return 0
}

# ne_module_name <exe>: the first resident-name entry of a Windows NE header
# (NE offset at 0x3C, resident-name table offset at NE+0x26, then a
# length-prefixed name).
ne_module_name() {
    _ne=$(od -An -tu4 -j60 -N4 "$1"); _ne=$((_ne))
    _rt=$(od -An -tu2 -j$((_ne + 38)) -N2 "$1"); _rt=$((_rt))
    _len=$(od -An -tu1 -j$((_ne + _rt)) -N1 "$1"); _len=$((_len))
    dd if="$1" bs=1 skip=$((_ne + _rt + 1)) count="$_len" 2>/dev/null
}

# delphi_module_names <tag>: the dcc wrapper stages an 8.3 basename as-is, so
# DCC names the module after it, and falls back to SRC.DPR for a basename DOS
# cannot hold (too long, two dots, or a character DOS rejects).  Each case is
# <basename>|<expected NE module name>.  Sets names_failed to 1 on the first
# failure (like run_case, it returns 0 so `set -e` stays in force).
delphi_module_names() {
    names_failed=1
    for _case in 'hello.dpr|HELLO' 'longername.dpr|SRC' 'a.b.dpr|SRC' 'a+b.dpr|SRC'; do
        _src=${_case%%|*}
        _want=${_case#*|}
        _exe="${_src%.*}.EXE"
        printf 'program Hello; begin WriteLn(42); end.\n' > "$work/$_src"
        chmod 644 "$work/$_src"
        rm -f "$work/$_exe"
        if ! docker run --rm --pull=never --network=none -v "$work":/work -w /work "$1" \
            "$_src" >"$work/compile.log" 2>&1; then
            echo "FAIL delphi-1.0: $_src did not compile" >&2
            tail -20 "$work/compile.log" >&2
            return 0
        fi
        if [ ! -s "$work/$_exe" ]; then
            echo "FAIL delphi-1.0: $_src produced no $_exe" >&2
            return 0
        fi
        _got=$(ne_module_name "$work/$_exe")
        if [ "$_got" != "$_want" ]; then
            echo "FAIL delphi-1.0: $_src built module '$_got' (wanted $_want)" >&2
            return 0
        fi
    done
    names_failed=0
}

if [ "$#" -gt 0 ]; then
    for profile in "$@"; do
        case "$profile" in
            msc-6.0) run_case "$profile" 't.c' 't.obj' 'relocatable' ;;
            delphi-1.0) run_case "$profile" 't.dpr' 't.exe' 'MS-DOS' ;;
            *-maspsx-4ffa8b5) run_case "$profile" '-c t.c -o t.o' t.o 'MIPS' ;;
            psyq-4.6|psyq-*-daze-0.3.0) run_case "$profile" '-c t.c -o t.o' t.o 'MIPS' ;;
            saturn-*-daze-0.3.0) run_case "$profile" '-c t.c -o t.o' t.o 'Renesas SH' ;;
            mwccps1-*) run_case "$profile" '-c t.c -o t.o' t.o 'MIPS' ;;
            mwccdc-*) run_case "$profile" '-c t.c -o t.o' t.o 'Renesas SH' ;;
            msvc-ppc-*) run_case "$profile" '/c t.c' t.obj 'PowerPC' ;;
            mwcc-4.1-51213p1) run_case "$profile" '-c t.c -o t.o' t.o 'PowerPC' ;;
            saturn-cygnus-2.7-96Q3-native|shc-5.0r32-sh2)
                run_case "$profile" '-c t.c -o t.o' t.o 'Renesas SH' ;;
            gcc-16.2.0|clang-23.1.4)
                run_case "$profile" '-c t.c -o t.o' t.o 'x86-64' ;;
            # Its vendor driver compiles .C and .cc only (sources.json notes).
            ido-5.3-cxx) run_case "$profile" '-c t.cc -o t.o' t.o 'MIPS' ;;
            ido-5.3-mipspro6.2-cxx) run_case "$profile" '-O2 -c t.cpp -o t.o' t.o 'MIPS' ;;
            gcc-*-cxx|ido-*-cxx) run_case "$profile" '-c t.cpp -o t.o' t.o '' ;;
            watcom-*-cxx) run_case "$profile" '-fo=t.obj -zq t.cpp' t.obj '' ;;
            *)
                # The image's argument dialect decides the invocation: `cl`
                # ignores `-o` and writes t.obj, so a POSIX call reads as
                # "no object produced" for every MSVC image.
                case "$(sh tests/manifest_field.sh "$profile" arg_style)" in
                    msvc) run_case "$profile" '/c t.c' t.obj 'COFF' ;;
                    borland) run_case "$profile" '-c t.c' t.obj '' ;;
                    dos) run_case "$profile" 't.c' t.obj '' ;;
                    watcom) run_case "$profile" '-fo=t.obj -zq t.c' t.obj '' ;;
                    *) run_case "$profile" '-c t.c -o t.o' t.o '' ;;
                esac
                ;;
        esac
    done
else
    # Cover the runtimes and additional generated wrapper shapes such as PSY-Q 4.x.
    while IFS='|' read -r profile args artifact expect; do
        [ -n "$profile" ] || continue
        run_case "$profile" "$args" "$artifact" "$expect"
    done <<'CASES'
ido-7.1|-c t.c -o t.o|t.o|MIPS
ido-4.1|-c t.c -o t.o|t.o|MIPS
ido-6.2|-c t.c -o t.o|t.o|MIPS
ido-5.3-mipspro6.2-cxx|-O2 -c t.cpp -o t.o|t.o|MIPS
msc-3.0|t.c|t.obj|relocatable
msvc-6.0-sp6|/c t.c|t.obj|COFF
icc-5.0.1-010525z|-c t.c -o t.obj|t.obj|COFF
borland-5.0|-c t.c|t.obj|relocatable
borland-5.6|-c t.c|t.obj|relocatable
borland-3.1-decompme|t.c|t.obj|relocatable
msc-6.0|t.c|t.obj|relocatable
delphi-1.0|t.dpr|t.exe|MS-DOS
psyq-4.0|-c t.c -o t.o|t.o|MIPS
psyq-4.6|-c t.c -o t.o|t.o|MIPS
gcc-2.7.2-snew|-c t.c -o t.o|t.o|MIPS
gcc-2.8.1-snew-cxx|-c t.c -o t.o|t.o|MIPS
gcc-2.8.1-sn|-c t.c -o t.o|t.o|MIPS
gcc-4.0.1-5363|-c t.c -o t.o|t.o|PowerPC
psp-gcc-1.3.1|-c t.c -o t.o|t.o|MIPS
mwccps1-r5|-c t.c -o t.o|t.o|MIPS
psyq-3.3|-c t.c -o t.o|t.o|MIPS
saturn-cygnus-2.7-96Q3|-c t.c -o t.o|t.o|Renesas SH
saturn-cygnus-2.7-96Q3-native|-c t.c -o t.o|t.o|Renesas SH
shc-5.0r32-sh2|-c t.c -o t.o|t.o|Renesas SH
gcc-2.7.2-psx-maspsx-4ffa8b5|-c t.c -o t.o|t.o|MIPS
psyq-3.3-daze-0.3.0|-c t.c -o t.o|t.o|MIPS
agbcc|-c t.c -o t.o|t.o|ARM
CASES
fi

echo "smoke: $ran cases ran ($unconfined with seccomp=unconfined), $skipped skipped, $fail failed"
[ "$fail" -eq 0 ] || { echo "smoke: FAILED" >&2; exit 1; }
echo "smoke: all cases that ran passed"
