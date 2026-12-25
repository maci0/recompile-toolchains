#!/usr/bin/env bash
# Build the rebrew toolchain docker images from this repo.
#
#   ./build.sh                 # build every image (toolchains in parallel)
#   ./build.sh msvc-6.0       # build one (dir name: msvc/6.0-win32 or the tag suffix)
#   ./build.sh 6.0-win32       # ...also accepted
#
# Required base images build first in dependency order. The selected
# toolchains then run REBREW_BUILD_JOBS at a time (default 4).
# Every build downloads its pinned source tarball, so a
# full sweep is network-bound and parallelism cuts wall-clock roughly by the
# job count.  Set REBREW_BUILD_JOBS=1 for strictly sequential builds.
#
# The images are self-contained: every image downloads its pinned,
# sha256-verified source from the URL recorded in sources.json (curl inside
# the Dockerfile) — the win32 MSVC/Borland trees from archaic-msvc /
# archaic-toolchains, Open Watcom from its project's CI snapshot, and the
# six 16-bit toolchains (msvc-1.0, msvc-1.5, msvc-1.52, borland-2.0, borland-3.1, delphi-1.0)
# from their archaic-toolchains repos.  No media tarballs are needed.
set -euo pipefail
shopt -s inherit_errexit  # command substitutions keep set -e (SC2311)

ROOT="$(cd "$(dirname "$0")" && pwd)"
PREFIX="${PREFIX:-rebrew}"
# require_positive_int <message> <value> — user-supplied env knobs must be
# positive integers; garbage fails fast instead of misbehaving downstream.
require_positive_int() {
  case "$2" in
    *[!0-9]*) ;;
    *[1-9]*) return ;;
    *) ;;
  esac
  echo "$1 (got '$2')" >&2
  exit 2
}
JOBS="${REBREW_BUILD_JOBS:-4}"
require_positive_int "REBREW_BUILD_JOBS must be a positive integer" "$JOBS"
# Wall-clock cap per image build (seconds).  Every build downloads its pinned
# tarball over the network; a stalled transfer would otherwise hold a pool
# slot forever.  The default is far above any healthy build so only genuine
# hangs are killed; raise it for very slow links.
BUILD_TIMEOUT="${REBREW_BUILD_TIMEOUT:-3600}"
require_positive_int "REBREW_BUILD_TIMEOUT must be a positive integer of seconds" "$BUILD_TIMEOUT"

REVISION="$(git -C "$ROOT" rev-parse HEAD)"
VERSION="$(git -C "$ROOT" describe --tags --match 'v[0-9]*' --always "$REVISION")"
DIRTY="$(git -C "$ROOT" status --porcelain --untracked-files=all)"
if [ "${REBREW_RELEASE_BUILD:-0}" == 1 ]; then
  if [ -n "$DIRTY" ] ||
     ! VERSION="$(git -C "$ROOT" describe --tags --match 'v[0-9]*' --exact-match "$REVISION" 2>/dev/null)"; then
    echo "release image builds require a clean checkout at a version tag" >&2
    exit 2
  fi
elif [ -n "$DIRTY" ]; then
  VERSION="$VERSION-dirty"
fi
OCI_LABELS=(
  --label "org.opencontainers.image.version=$VERSION"
  --label "org.opencontainers.image.revision=$REVISION"
)

# rebrew profile name -> toolchain dir + pinned url/sha256, parsed from
# sources.json (the single source of truth; a parse failure must stop the
# build, not silently drop profiles).  Every profile header is emitted even
# when its fields are missing, so the loop below can reject incomplete pins
# instead of validating them vacuously.
PINS="$(awk -F'"' '
    /^  "[^"]+": \{$/    { key = $2; seen[key] = 1 }
    /^    "host_dir": "/ { dir[key] = $4 }
    /^    "url": "/      { url[key] = $4 }
    /^    "sha256": "/   { sha[key] = $4 }
    /^    "aliases": \[/ { in_aliases = 1 }
    in_aliases {
      line = $0
      sub(/^[^[]*\[/, "", line); sub(/\].*$/, "", line)
      gsub(/[",]/, "", line); gsub(/[ \t]/, "", line)
      alias[key] = alias[key] " " line   # space-separated: several names per profile
      if ($0 ~ /\]/) in_aliases = 0
    }
    END {
      for (k in seen)
        print k "\t" dir[k] "\t" url[k] "\t" sha[k] "\t" alias[k]
    }
' "$ROOT/sources.json")"
[ -n "$PINS" ] || { echo "failed to parse $ROOT/sources.json" >&2; exit 2; }

# Withdrawn profiles (host_dir <tab> profile <tab> reason): an explicit
# selection is refused with the reason, a full sweep skips them.
WITHDRAWN="$(awk -F'"' '
    /^  "[^"]+": \{$/       { key = $2 }
    /^    "host_dir": "/    { dir[key] = $4 }
    /^    "withdrawn": "/   { why[key] = $4 }
    END { for (k in why) print dir[k] "\t" k "\t" why[k] }
' "$ROOT/sources.json")"
# withdrawn_reason <dir> — "<profile> is withdrawn: <reason>", or empty.
withdrawn_reason() {
  printf '%s\n' "$WITHDRAWN" | awk -F'\t' -v d="$1" \
    '$1 == d && d != "" { print $2 " is withdrawn: " $3 }'
}

# Each pinned url/sha256 also appears verbatim in the host_dir's Dockerfile
# (its curl + sha256sum RUN is what actually builds the image), so the two
# are rendered from sources.json by generate.py. Verify they agree before
# building anything: a one-sided edit must fail, not fetch something the manifest does
# not pin.
while IFS=$'\t' read -r profile dir url sha _aliases; do
  if [ -z "$profile" ] || [ -z "$dir" ] || [ -z "$url" ] || [ -z "$sha" ]; then
    echo "sources.json: incomplete pin for profile '$profile':" \
      "host_dir, url and sha256 must all be present and non-empty" >&2
    exit 2
  fi
  if [ ! -f "$ROOT/$dir/Dockerfile" ]; then
    echo "sources.json: host_dir '$dir' ($profile) has no Dockerfile" >&2
    exit 2
  fi
  grep -Fq -- "$url" "$ROOT/$dir/Dockerfile" || {
    echo "sources.json: pinned url of '$profile' is missing from" \
      "$dir/Dockerfile — manifest and image disagree" >&2
    exit 2
  }
  grep -Fq -- "$sha" "$ROOT/$dir/Dockerfile" || {
    echo "sources.json: pinned sha256 of '$profile' is missing from" \
      "$dir/Dockerfile — manifest and image disagree" >&2
    exit 2
  }
done <<<"$PINS"

# Reverse sweep: every toolchain dir with a Dockerfile must have a manifest
# entry.  The forward checks above only validate dirs the manifest names;
# without this a fresh Dockerfile could curl an unpinned source and build
# with the provenance contract silently skipped.
for d in "$ROOT"/*/*/; do
  [ -f "${d}Dockerfile" ] || continue
  dir="${d#"$ROOT"/}"
  dir="${dir%/}"  # the glob yields a trailing slash — strip it
  known="$(printf '%s\n' "$PINS" | awk -F'\t' -v d="$dir" \
    '$2 == d { found = 1 } END { print found + 0 }')"
  [ "$known" -eq 1 ] || {
    echo "sources.json: no manifest entry for toolchain '$dir'" \
      "(its download pins would go unverified)" >&2
    exit 2
  }
done

# rebrew profile name -> toolchain dir (resolve_dir's profile lookup).
PROFILE_DIRS="$(printf '%s\n' "$PINS" | awk -F'\t' '{ print $1 "=" $2 }')"

# Community/legacy names -> toolchain dir, from each profile's optional
# "aliases" list (decomp.me ids and the pre-normalization rebrew names, e.g.
# `mwcc_233_163` or `ido7.1`).  An alias may not shadow a profile name or
# another profile's dir; both would make `build.sh <name>` ambiguous, so they
# fail here instead.
ALIAS_DIRS=""
while IFS=$'\t' read -r profile dir _url _sha aliases; do
  for alias in $aliases; do
    shadow="$(printf '%s\n' "$PROFILE_DIRS" | awk -F= -v a="$alias" \
      '$1 == a { print "profile" }')"
    [ -z "$shadow" ] || {
      echo "sources.json: alias '$alias' of '$profile' shadows the profile" \
        "of the same name — drop the alias" >&2
      exit 2
    }
    for kv in $ALIAS_DIRS; do
      if [ "${kv%%=*}" == "$alias" ] && [ "${kv#*=}" != "$dir" ]; then
        echo "sources.json: alias '$alias' maps to both '${kv#*=}' and" \
          "'$dir'" >&2
        exit 2
      fi
    done
    ALIAS_DIRS="$ALIAS_DIRS${ALIAS_DIRS:+ }$alias=$dir"
  done
done <<<"$PINS"


resolve_dir() {
  local arg="$1"
  # Family-qualified path to a toolchain dir (e.g. msvc/6.0-win32).
  # Only a dir that actually holds a Dockerfile counts — a bare family dir
  # like `watcom/` has no Dockerfile and must fall through to the profile
  # lookup below (the `watcom-2.0-win32` profile would otherwise short-circuit here).
  [ -f "$ROOT/$arg/Dockerfile" ] && { echo "${arg%/}"; return; }
  # Bare dir name (6.0-win32) — normalize an optional trailing slash.
  # `1.0-win16` and `2.0-win32` exist under more than one family (msvc+delphi,
  # msvc+watcom), so an ambiguous bare name is rejected with guidance rather
  # than silently building an arbitrary family's image.
  local last="${arg%/}" match="" count=0 d
  local matches=()
  for d in "$ROOT"/*/*/; do
    [ "$(basename "$d")" == "$last" ] && [ -f "$d/Dockerfile" ] || continue
    match="${d#"$ROOT"/}"
    match="${match%/}"  # glob yields a trailing slash — strip it
    count=$((count + 1))
    matches+=("$match")
  done
  if [ "$count" -gt 1 ]; then
    # Die here rather than returning empty: the caller's "unknown toolchain"
    # fallback would misreport an ambiguous name as a nonexistent one.  The
    # status propagates out of resolve_dir's command substitution and, under
    # set -e, stops the script.
    echo "ambiguous toolchain name '$arg': it matches multiple families;" \
      "use a family-qualified path: ${matches[*]}" >&2
    exit 2
  fi
  [ "$count" -eq 1 ] && { echo "$match"; return; }
  # rebrew profile name (msvc-6.0, borland-5.5, watcom-2.0-win32, ...) -> dir
  for kv in $PROFILE_DIRS; do
    if [ "${kv%%=*}" == "$arg" ]; then
      echo "${kv#*=}"
      return
    fi
  done
  # community/legacy alias (mwcc_233_163, ido7.1, agbccpp, ...) -> dir
  for kv in $ALIAS_DIRS; do
    if [ "${kv%%=*}" == "$arg" ]; then
      echo "${kv#*=}"
      return
    fi
  done
  echo ""
}

tag_for() {
  local dir="$1" family verarch
  family="${dir%%/*}"
  verarch="${dir#*/}"
  local tag="$PREFIX/$family:$verarch"
  printf '%s' "$tag"
}

# Per-build docker output is buffered in a log file under LOG_DIR so
# concurrent builds do not interleave on the terminal; the start and result
# lines stream as usual, a failure dumps its full log.
#
# In-flight builds are tracked in PIDS (everything running) and JOB_PIDS
# (pooled builds awaiting their report) so an interrupted sweep cannot leak
# them: bash runs EXIT traps only on normal exits, so SIGINT/SIGTERM are
# converted into exits whose trap TERM-then-KILLs every pending job — each
# job's direct background child is the watchdog `timeout`, which relays the
# signal to the docker build it supervises — and removes LOG_DIR.  Without
# this, every cancelled run would leave N docker processes running detached
# plus a /tmp/rebrew-build.* log dir behind.
LOG_DIR=""
PIDS=()
JOB_PIDS=()
JOB_TAGS=()
JOB_LOGS=()
# Set by reap_build when any pooled build fails; checked after the drain.
fail=0
cleanup() {
  local pid
  if [ "${#PIDS[@]}" -gt 0 ]; then
    for pid in "${PIDS[@]}"; do
      kill -TERM "$pid" 2>/dev/null || true
    done
    # Give the watchdogs a moment to relay the signal down their trees,
    # then force-kill anything still alive so nothing outlives us.
    sleep 2
    for pid in "${PIDS[@]}"; do
      kill -KILL "$pid" 2>/dev/null || true
    done
    wait 2>/dev/null || true
  fi
  [ -z "$LOG_DIR" ] || rm -rf "$LOG_DIR"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

# reap_build — wait for the oldest in-flight build, report its outcome, and
# drop it from the tracking arrays.  FIFO order (not any-finished-first) is
# what lets plain pid arrays track exactly the jobs still running; build
# wall-clocks are similar enough that the slot idle time is negligible.
reap_build() {
  local status
  if wait "${JOB_PIDS[0]}"; then
    echo "==> built ${JOB_TAGS[0]}"
  else
    status=$?
    echo "==> FAILED ${JOB_TAGS[0]}; build log:"
    cat "${JOB_LOGS[0]}"
    if [ "$status" -eq 124 ]; then
      echo "==> build exceeded ${BUILD_TIMEOUT}s (REBREW_BUILD_TIMEOUT)" \
        "and was killed: ${JOB_TAGS[0]}" >&2
    fi
    fail=1
  fi
  JOB_PIDS=("${JOB_PIDS[@]:1}")
  JOB_TAGS=("${JOB_TAGS[@]:1}")
  JOB_LOGS=("${JOB_LOGS[@]:1}")
  PIDS=("${PIDS[@]:1}")
}

# build_pool <dir>... — run the toolchain builds, JOBS at a time.  Any
# failed build is reported with its log and fails the whole run.
build_pool() {
  LOG_DIR="$(mktemp -d "${TMPDIR:-/tmp}/rebrew-build.XXXXXX")" || {
    echo "cannot create build log directory" >&2
    exit 1
  }
  local dir log tag base
  for dir in "$@"; do
    log="$LOG_DIR/${dir//\//-}.log"
    tag="$(tag_for "$dir")"
    base="$(base_image_for "$dir")"
    echo "==> building $tag (from $dir)"
    # The direct background child must be `timeout` itself (no wrapping
    # subshell): $! then names the process cleanup() has to signal.
    timeout --kill-after=30 "$BUILD_TIMEOUT" docker build "${OCI_LABELS[@]}" \
      --build-arg "BASE_IMAGE=$base" -t "$tag" \
      "$ROOT/$dir" >>"$log" 2>&1 &
    PIDS+=("$!")
    JOB_PIDS+=("$!")
    JOB_TAGS+=("$tag")
    JOB_LOGS+=("$log")
    if [ "${#JOB_PIDS[@]}" -ge "$JOBS" ]; then
      reap_build
    fi
  done
  while [ "${#JOB_PIDS[@]}" -gt 0 ]; do
    reap_build
  done
  rm -rf "$LOG_DIR"; LOG_DIR=""
  [ "$fail" -eq 0 ] || { echo "one or more image builds failed" >&2; exit 1; }
}

# base_image_for <dir> — the base image a toolchain Dockerfile declares in its
# `ARG BASE_IMAGE=` default, with our own namespace re-pointed at $PREFIX so
# `PREFIX=reg/` builds against a matching base.  The Dockerfile is the single
# source of truth: most images inherit rebrew/base:1.0, the 16-bit DOS family
# inherits rebrew/base-dosemu:1.0, and an image may legitimately build FROM a
# distro image (ubuntu:noble) when its runtime is not packaged for Debian.
base_image_for() {
  local declared
  declared="$(sed -n 's/^ARG BASE_IMAGE=//p' "$ROOT/$1/Dockerfile" | head -n 1)"
  [ -n "$declared" ] || declared="rebrew/base:1.0"
  case "$declared" in
    rebrew/*) printf '%s/%s' "$PREFIX" "${declared#rebrew/}" ;;
    *) printf '%s' "$declared" ;;
  esac
}

# Resolve the selection before building so unrelated bases cannot block it.
dirs=()
if [ $# -eq 0 ]; then
  for d in "$ROOT"/*/*/; do
    [ -f "$d/Dockerfile" ] || continue
    rel="${d#"$ROOT"/}"
    rel="${rel%/}"  # the glob yields a trailing slash — strip it
    reason="$(withdrawn_reason "$rel")"
    if [ -n "$reason" ]; then
      echo "==> skipping: $reason" >&2
      continue
    fi
    dirs+=("$rel")
  done
else
  declare -A want=()
  for arg in "$@"; do
    dir="$(resolve_dir "$arg")"
    [ -n "$dir" ] || { echo "unknown toolchain: $arg" >&2; exit 2; }
    reason="$(withdrawn_reason "$dir")"
    [ -z "$reason" ] || { echo "refusing to build: $reason" >&2; exit 2; }
    [ -n "${want[$dir]:-}" ] && continue  # duplicate args build once
    want[$dir]=1
    dirs+=("$dir")
  done
fi

# Visit only the selected base dependencies, helpers before their consumers.
base_order=()
declare -A base_seen=()
add_base() {
  local ref="$1" name dependency dependencies
  case "$ref" in
    "$PREFIX"/*:1.0) name="${ref#"$PREFIX"/}"; name="${name%:1.0}" ;;
    *) return ;;
  esac
  [ -f "$ROOT/$name/Dockerfile" ] || return 0
  [ -z "${base_seen[$name]:-}" ] || return 0
  base_seen[$name]=1
  dependencies="$(sed -n 's/^ARG [A-Z_]*=\(rebrew\/[^ ]*\)$/\1/p' "$ROOT/$name/Dockerfile")"
  while IFS= read -r dependency; do
    [ -z "$dependency" ] || add_base "$PREFIX/${dependency#rebrew/}"
  done <<<"$dependencies"
  base_order+=("$name")
}
toolchain_dirs=()
for dir in "${dirs[@]}"; do
  if [[ "$dir" != */* ]]; then
    # Explicit base selections use the same dependency walk as inherited bases.
    add_base "$PREFIX/$dir:1.0"
  else
    selected_base="$(base_image_for "$dir")"
    add_base "$selected_base"
    toolchain_dirs+=("$dir")
  fi
done
for _base_name in "${base_order[@]}"; do
  _base_dir="$ROOT/$_base_name/"
  echo "==> building $PREFIX/$_base_name:1.0"
  set +e
  timeout --kill-after=30 "$BUILD_TIMEOUT" docker build "${OCI_LABELS[@]}" \
    --build-arg "HELPER_IMAGE=$PREFIX/base:1.0" \
    --build-arg "NOBLE_IMAGE=$PREFIX/base-noble:1.0" \
    -t "$PREFIX/$_base_name:1.0" "$_base_dir" &
  PIDS+=("$!")
  wait "${PIDS[0]}"
  _status=$?
  PIDS=("${PIDS[@]:1}")
  set -e
  if [ "$_status" -ne 0 ]; then
    if [ "$_status" -eq 124 ]; then
      echo "==> base image build exceeded ${BUILD_TIMEOUT}s (REBREW_BUILD_TIMEOUT)" \
        "and was killed" >&2
    fi
    echo "==> FAILED $PREFIX/$_base_name:1.0 (see docker output above)" >&2
    exit 1
  fi
done

build_pool "${toolchain_dirs[@]}"
echo "done."
