#!/bin/sh
# wrapper-common.sh — shared helpers for rebrew toolchain entrypoints.
#
# Every toolchain image's ENTRYPOINT wrapper sources this file so the
# argument handling, source validation, DOSBox sandboxing and artifact
# copy-back are one implementation instead of N copies.
#
# Usage:  . /usr/local/lib/rebrew/wrapper-common.sh

rebrew_die() {
    echo "rebrew: $*" >&2
    exit 1
}

rebrew_stage_error() {
    _stage_status="$1"
    shift
    case "$_stage_status" in
        124|125|126|127|137|143)
            echo "rebrew: $*" >&2
            exit "$_stage_status"
            ;;
        *) rebrew_die "$@" ;;
    esac
}

# rebrew_timeout_secs <default> <value> <name> — echoes the effective
# watchdog timeout in seconds for an external run (emulator or PE loader).
# A hung compiler must fail loudly instead of blocking the caller forever;
# <value> (usually ${NAME:-}) must be empty or a positive integer.
# Returns nonzero (after printing the reason) on bad input rather than
# exiting: the helpers run in command substitution, where `exit` would only
# leave the subshell and leak an empty value into the caller.  Callers must
# handle the status (e.g. `t=$(rebrew_timeout_secs ...) || exit 1`).
rebrew_timeout_secs() {
    if [ -n "$2" ]; then
        case "$2" in
            *[!0-9]*) ;;
            *[1-9]*) printf '%s' "$2"; return ;;
            *) ;;
        esac
        echo "rebrew: $3 must be a positive integer of seconds (got '$2')" >&2
        return 1
    else
        printf '%s' "$1"
    fi
}

# rebrew_pick_source "$@" — locates the readable source file among the args
# (MSVC-style invocations put flags first, e.g. "/c f.c"; POSIX-style put the
# source first).  The first arg that is not a flag and resolves to a readable
# regular file wins — including absolute paths like /work/f.c, which would
# otherwise be misclassified as MSVC flags by their leading '/'; a real MSVC
# flag (/c, /O2, ...) is never an existing file at the filesystem root.
# Sets $SRC (the file) and $STEM (basename without the final extension).
# Exits with a message on misuse.
rebrew_pick_source() {
    [ "$#" -ge 1 ] || rebrew_die "usage: <source> [flags...]"
    SRC=""
    for _a in "$@"; do
        case "$_a" in
            -*) continue ;;  # POSIX-style flags start with '-'
            *) ;;  # everything else: the regular-file test below decides
        esac
        if [ -f "$_a" ] && [ -r "$_a" ]; then
            SRC="$_a"
            break
        fi
    done
    [ -n "$SRC" ] || rebrew_die "no readable source file in: $*"
    _base=$(basename "$SRC")
    STEM="${_base%.*}"
    [ -n "$STEM" ] || rebrew_die "source basename '$SRC' has no stem"
}

# rebrew_now_secs — integer seconds from a step-free clock for elapsed-time
# measurement: /proc/uptime reads the kernel's boottime clock, which NTP
# steps and manual clock changes never jump (unlike date +%s), so watchdog
# start/now pairs taken across a run measure real elapsed time even when
# the wall clock is corrected mid-run.  Falls back to date +%s where
# /proc/uptime does not exist (non-Linux hosts running the test harness).
# Every <start> fed to rebrew_watchdog_status must come from this helper:
# values from different sources are not comparable.
rebrew_now_secs() {
    _up=""
    if [ -r /proc/uptime ]; then
        read -r _up _rest < /proc/uptime 2>/dev/null || _up=""
    fi
    case "${_up:-}" in
        '' | *[!0-9.]*) date +%s ;;
        *) printf '%s' "${_up%%.*}" ;;
    esac
}

# rebrew_watchdog_status <start-secs> <timeout> <status> — echoes the status
# with watchdog escalations normalized to 124.  GNU timeout reports its own
# TERM kill as 124, but when the run survives --kill-after and is SIGKILLed
# it reports the raw 128+9 (= 137), which would otherwise pass through as if
# the tool itself died and defeat the fail-loud contract.  An external kill
# of the tool mid-run also exits 137, but well before the cap, so the
# elapsed-time guard keeps that passing through unchanged.  <start-secs>
# must be a rebrew_now_secs reading taken immediately before the run.
rebrew_watchdog_status() {
    [ "$3" -eq 137 ] || { printf '%s' "$3"; return; }
    _now=$(rebrew_now_secs)
    if [ $((_now - $1)) -ge "$2" ]; then
        printf '124'
    else
        printf '%s' "$3"
    fi
}

# rebrew_exec <exe> [args...] — runs a command under the watchdog cap shared
# by every entrypoint (REBREW_RUNNER_TIMEOUT, seconds, default 600): the
# command's own exit status passes through unchanged, and only a watchdog
# kill (hung compiler) dies with its own explicit error naming the knob.
# This is the single implementation of the fail-loud contract; rebrew_run
# and the native-binary wrappers both go through it.
rebrew_exec() {
    # Deliberate `|| exit 1`: rebrew_timeout_secs prints its own error and
    # returns nonzero; the explicit handling is the documented contract.
    # shellcheck disable=SC2310
    _exec_timeout=$(rebrew_timeout_secs 600 \
        "${REBREW_RUNNER_TIMEOUT:-}" REBREW_RUNNER_TIMEOUT) || exit 1
    set +e
    _start=$(rebrew_now_secs)
    timeout --kill-after=10 "$_exec_timeout" "$@"
    _status=$(rebrew_watchdog_status "$_start" "$_exec_timeout" "$?")
    set -e
    if [ "$_status" -eq 124 ]; then
        printf 'rebrew: %s exceeded %ss (REBREW_RUNNER_TIMEOUT) and was killed\n' \
            "$1" "$_exec_timeout" >&2
    fi
    exit "$_status"
}

# rebrew_run <exe> [args...] runs a PE tool under the selected loader and watchdog.
rebrew_run() {
    case "${REBREW_RUNNER:-wine}" in
        wine) _runner=wine ;;
        wibo) _runner=wibo ;;
        zine)
            if [ "${SOURCE_DATE_EPOCH+x}" = x ]; then
                rebrew_clock_epoch="${SOURCE_DATE_EPOCH}"
                case "$rebrew_clock_epoch" in
                    ''|*[!0-9]*) rebrew_die "invalid SOURCE_DATE_EPOCH for zine" ;;
                    *) ;;
                esac
                [ "$rebrew_clock_epoch" -le 2147483647 ] 2>/dev/null ||
                    rebrew_die "invalid SOURCE_DATE_EPOCH for zine"
                export ZINE_VIRTUAL_CLOCK_NS="${rebrew_clock_epoch}000000000" ZINE_CLOCK_STEP_NS=0 TZ=UTC0
            fi
            rebrew_exec zine --quiet --no-gui -- "$@"
            ;;
        *) rebrew_die "unknown REBREW_RUNNER '${REBREW_RUNNER}' (wine|wibo|zine)" ;;
    esac
    if [ "${SOURCE_DATE_EPOCH+x}" = x ]; then
        [ "$_runner" = wine ] || rebrew_die "SOURCE_DATE_EPOCH clock requires the wine runner"
        rebrew_exec /usr/local/bin/rebrew-clock "$_runner" "$@"
    fi
    rebrew_exec "$_runner" "$@"
}

# Seconds a compiler that has printed a fatal error gets to exit by itself.
REBREW_FATAL_GRACE_SECS=5

# rebrew_term_children <pid> — sends TERM to each direct child of <pid>,
# found by exact parent PID in /proc.
rebrew_term_children() {
    for _proc in /proc/[0-9]*; do
        _ppid=$(sed -n 's/^PPid:[[:space:]]*//p' "$_proc/status" 2>/dev/null) || continue
        if [ "$_ppid" = "$1" ]; then
            kill -TERM "${_proc#/proc/}" 2>/dev/null || :
        fi
    done
}

# rebrew_run_fatal <exe> [args...] — rebrew_run for a compiler that, under
# Wine, can segfault or spin after printing a fatal error (MSVC 7.1 and 8.0
# cl.exe after C1189 or C1034).  Once its output holds a "fatal error C" line
# it gets REBREW_FATAL_GRACE_SECS to exit, then the watchdog's `timeout` is sent
# TERM, which it forwards to the compiler (KILL follows 10 s later).  A stop,
# or a death by signal, after a fatal error answers cl's own fatal status, 2;
# every other status, the watchdog's 124 included, passes through.  The
# output is replayed when the compiler ends, stdout and stderr each to its
# own stream.
rebrew_run_fatal() {
    _fatal_dir=$(mktemp -d) || rebrew_die "cannot create a temporary directory"
    # SC2310: the run helper exits by design, so it runs in a subshell.
    # shellcheck disable=SC2310
    ( rebrew_run "$@" ) > "$_fatal_dir/out" 2> "$_fatal_dir/err" &
    _fatal_job=$!
    _fatal_since=""
    _fatal_stopped=""
    while kill -0 "$_fatal_job" 2>/dev/null; do
        _fatal_now=$(rebrew_now_secs)
        if [ -z "$_fatal_since" ]; then
            if grep -q 'fatal error C[0-9]' "$_fatal_dir/out" "$_fatal_dir/err"; then
                _fatal_since=$_fatal_now
            fi
        elif [ $((_fatal_now - _fatal_since)) -ge "$REBREW_FATAL_GRACE_SECS" ]; then
            rebrew_term_children "$_fatal_job"
            _fatal_stopped=yes
            break
        fi
        sleep 1
    done
    set +e
    wait "$_fatal_job"
    _fatal_status=$?
    set -e
    cat "$_fatal_dir/out"
    cat "$_fatal_dir/err" >&2
    if grep -q 'fatal error C[0-9]' "$_fatal_dir/out" "$_fatal_dir/err" \
        && { [ -n "$_fatal_stopped" ] || [ "$_fatal_status" -ge 128 ]; }; then
        _fatal_status=2
    fi
    rm -rf "$_fatal_dir"
    exit "$_fatal_status"
}

# rebrew_dosbox_run <sandbox> <autoexec-line> — writes a headless DOSBox
# config that mounts the sandbox as C:, runs the autoexec line, and exits.
# The run's output is kept in <sandbox>/dosbox.log and its exit status in
# $DOSBOX_STATUS so callers can tell an emulator crash/timeout from a
# compile that ran and failed.  REBREW_DOSBOX_TIMEOUT (seconds, default 600)
# caps the run.
rebrew_dosbox_run() {
    _sandbox="$1"
    _autoexec="$2"
    DOSBOX_STATUS=0
    # Deliberate `|| exit 1`: rebrew_timeout_secs prints its own error and
    # returns nonzero; the explicit handling is the documented contract.
    # shellcheck disable=SC2310
    _dosbox_timeout=$(rebrew_timeout_secs 600 \
        "${REBREW_DOSBOX_TIMEOUT:-}" REBREW_DOSBOX_TIMEOUT) || exit 1
    _start=$(rebrew_now_secs)
    {
        printf '[sdl]\nfullscreen=false\n\n[cpu]\ncycles=fixed 30000\n\n[autoexec]\n'
        printf 'mount c "%s"\nC:\ncd \\\n%s\nexit\n' \
            "$_sandbox" "$_autoexec"
    } > "$_sandbox/toolchain.conf"
    SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy \
        timeout --kill-after=10 "$_dosbox_timeout" \
        dosbox -conf "$_sandbox/toolchain.conf" -noconsole \
            >"$_sandbox/dosbox.log" 2>&1 || DOSBOX_STATUS=$?
    DOSBOX_STATUS=$(rebrew_watchdog_status "$_start" "$_dosbox_timeout" "$DOSBOX_STATUS")
}

# rebrew_dosemu_run <sandbox> <compiler-dir> <dos-command> — runs one DOS
# command through dosemu2, which is what the 1994 DOS-extended compilers
# (PSY-Q 3.x's CC1PSX.EXE, Saturn Cygnus's CPP/CC1/AS) need: DOSBox's DPMI
# cannot load their DJGPP `go32` stubs, and they exit silently there.
# The sandbox becomes drive D: (dosemu2's `+0 <dir> +1` directory image) and
# <compiler-dir> is put on the DOS search path with -K, so a command can name
# either D:\file or a compiler binary.  Output is kept in
# <sandbox>/dosemu.log and the run's status in $DOSEMU_STATUS, mirroring
# rebrew_dosbox_run.  REBREW_DOSEMU_TIMEOUT (seconds, default 600) caps it.
#
# dosemu2 needs /dev/kvm: fail with the fix rather than a dosemu config dump.
rebrew_dosemu_run() {
    _sandbox="$1"
    _compiler="$2"
    _command="$3"
    DOSEMU_STATUS=0
    [ -e /dev/kvm ] || rebrew_die \
        "this image runs 16-bit DOS compilers under dosemu2, which needs KVM" \
        "(run the container with --device /dev/kvm)"
    # shellcheck disable=SC2310  # rebrew_timeout_secs prints its own error
    _dosemu_timeout=$(rebrew_timeout_secs 600 \
        "${REBREW_DOSEMU_TIMEOUT:-}" REBREW_DOSEMU_TIMEOUT) || exit 1
    _start=$(rebrew_now_secs)
    printf "\$_hdimage = '+0 %s +1'\n" "$_sandbox" > "$_sandbox/dosemurc"
    # -t (terminal video) + -k s (stdio keyboard) are the headless pair; the
    # emulator writes the DOS console to stdout, which lands in the log.
    HOME="$_sandbox" TERM=xterm \
        timeout --kill-after=10 "$_dosemu_timeout" \
        /usr/libexec/dosemu2/dosemu2.bin -t -ks \
        -f "$_sandbox/dosemurc" -K "$_compiler" -E "$_command" \
        >"$_sandbox/dosemu.log" 2>&1 || DOSEMU_STATUS=$?
    DOSEMU_STATUS=$(rebrew_watchdog_status "$_start" "$_dosemu_timeout" "$DOSEMU_STATUS")
}

# rebrew_dosemu_failure_note — the dosemu2 twin of rebrew_dosbox_failure_note.
rebrew_dosemu_failure_note() {
    if [ "${DOSEMU_STATUS:-0}" -eq 0 ]; then
        return 0
    fi
    if [ "${DOSEMU_STATUS:-0}" -eq 124 ]; then
        printf '; dosemu2 was killed after exceeding REBREW_DOSEMU_TIMEOUT'
    else
        printf '; dosemu2 exited abnormally (status %s)' "$DOSEMU_STATUS"
    fi
}

# rebrew_dosbox_failure_note — diagnostic suffix describing how the DOSBox
# run itself ended, appended to compile-failure messages so a crashed or
# timed-out emulator is not misreported as a plain compile failure.
rebrew_dosbox_failure_note() {
    if [ "${DOSBOX_STATUS:-0}" -eq 0 ]; then
        return 0
    fi
    if [ "$DOSBOX_STATUS" -eq 124 ]; then
        printf '; DOSBox was killed after exceeding REBREW_DOSBOX_TIMEOUT'
    else
        printf '; DOSBox exited abnormally (status %s)' "$DOSBOX_STATUS"
    fi
}

# rebrew_copy_back <sandbox> <src-name> <dest-name> — copies an artifact the
# DOSBox run produced back into the mounted /work dir (DOSBox FAT-uppercases
# names; the caller passes the uppercase source name).  The copy is staged
# through /work/.<dest>.partial and renamed into place, so a copy that fails
# midway can never leave a truncated artifact looking like fresh compiler
# output; the pre-existing destination (if any) survives untouched.  Returns
# nonzero when the artifact is missing (the usual "compile produced nothing"
# case — callers test this with `if`); when the staging or rename fails
# (e.g. read-only /work) it dies saying so, since conflating that with a
# compile failure would misdiagnose the run.
rebrew_copy_back() {
    _sandbox="$1"
    _src_name="$2"
    _dest_name="$3"
    [ -f "$_sandbox/$_src_name" ] || return 1
    _tmp="/work/.${_dest_name}.partial"
    cp "$_sandbox/$_src_name" "$_tmp" || {
        rm -f "$_tmp"
        rebrew_die "compiler produced $_src_name but copying it to /work/$_dest_name failed" \
            "(is /work mounted writable?)"
    }
    mv "$_tmp" "/work/$_dest_name" || {
        rm -f "$_tmp"
        rebrew_die "compiler produced $_src_name but putting it in place at /work/$_dest_name failed"
    }
    return 0
}

# rebrew_flags_except_source "$@" — sets $FLAGS to every argument except the
# picked source, space-joined for unquoted expansion inside the DOS command
# line (flags-first and source-first invocations both work).
#
# Arguments containing control characters are rejected before they reach
# $FLAGS: the value is embedded verbatim in the generated DOSBox config,
# where a raw newline (or carriage return) would terminate the compile
# command line and execute the remainder as its own autoexec command.
rebrew_flags_except_source() {
    FLAGS=""
    for _a in "$@"; do
        [ "$_a" = "$SRC" ] && continue
        case "$_a" in
            *[[:cntrl:]]*)
                _clean="$(printf '%s' "$_a" | tr -d '[:cntrl:]')"
                rebrew_die "argument with control characters rejected: ${_clean}"
                ;;
            *) ;;  # ordinary flag or non-source argument: kept in $FLAGS
        esac
        FLAGS="$FLAGS $_a"
    done
}

# rebrew_dosbox_collect <sandbox> <sandbox-log> <work-log> <src-name>
#   <dest-name> <no-artifact-msg> — shared tail of the DOSBox compile flows
# (rebrew_dosbox_compile and the dcc wrapper): copies the compiler log to
# /work/<work-log> best effort, then copies the artifact back via
# rebrew_copy_back.  Returns 0 when the artifact was produced; otherwise
# dies embedding <no-artifact-msg>, how the emulator ended
# (rebrew_dosbox_failure_note) and, when present, the compiler log itself.
# The log lands in /work for tooling; it is also embedded in the failure
# message in case that copy failed (e.g. read-only mount).
rebrew_dosbox_collect() {
    _sandbox="$1"
    _sandbox_log="$2"
    _work_log="$3"
    if [ -f "$_sandbox/$_sandbox_log" ]; then
        cp "$_sandbox/$_sandbox_log" "/work/$_work_log" 2>/dev/null || true
    fi
    # Deliberate `if` on the helper: a missing artifact is the ordinary
    # "compile produced nothing" case, not an unhandled failure.
    # shellcheck disable=SC2310
    if rebrew_copy_back "$_sandbox" "$4" "$5"; then
        return 0
    fi
    _note=$(rebrew_dosbox_failure_note)
    if [ -f "$_sandbox/$_sandbox_log" ]; then
        _log="$(cat "$_sandbox/$_sandbox_log" 2>/dev/null)"
        rebrew_stage_error "${DOSBOX_STATUS:-0}" "$6${_note} (see /work/$_work_log); compiler log:
$_log"
    fi
    rebrew_stage_error "${DOSBOX_STATUS:-0}" "$6${_note} (no compiler log written)"
}

# rebrew_dosbox_compile <tree> <tmp-prefix> <autoexec> <log-name> — the
# shared DOSBox compile flow for the 16-bit C toolchains: stage the vendored
# toolchain <tree> plus the picked source (as the 8.3-safe SRC.C) into a
# fresh sandbox C: drive, run the <autoexec> line, then hand the sandbox to
# rebrew_dosbox_collect: log to /work/<log-name>, SRC.OBJ back to /work as
# $STEM.OBJ, die embedding the compiler log when no object was produced.
rebrew_dosbox_compile() {
    [ -n "${SRC:-}" ] || rebrew_die "rebrew_dosbox_compile: run rebrew_pick_source first"
    _tree="$1"
    _prefix="$2"
    _autoexec="$3"
    _log_name="$4"
    _sandbox=$(mktemp -d "/tmp/${_prefix}.XXXXXX") || rebrew_die "mktemp failed"
    trap 'rm -rf "$_sandbox"' EXIT

    cp -R "$_tree/." "$_sandbox"/ || rebrew_die "cannot stage toolchain tree $_tree"
    cp "$SRC" "$_sandbox/SRC.C" || rebrew_die "cannot stage source $SRC"

    rebrew_dosbox_run "$_sandbox" "$_autoexec"

    _sandbox_log="$(printf '%s' "$_log_name" | tr '[:lower:]' '[:upper:]')"
    rebrew_dosbox_collect "$_sandbox" "$_sandbox_log" "$_log_name" \
        SRC.OBJ "$STEM.OBJ" "compiler produced no object"
}
