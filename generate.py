#!/usr/bin/env python3
"""generate.py — render every image's Dockerfile and wrapper from sources.json.

The manifest owns everything about a toolchain: its pins, its install recipe,
its entrypoint and its runtime.  This module turns that data into the two files
`docker build` consumes, so the repository has one source of truth instead of
272 hand-maintained copies of the same eight procedures.

    make generate          # rewrite the generated files
    python3 generate.py --check   # fail if a generated file is stale (CI)

Generated files start with a marker line; `--check` re-renders in memory and
compares, so a hand edit cannot survive CI (the same contract the generated
catalog has).

The recipe schema, per profile under `"recipe"`:

    shape       pe | native | cc1 | dosbox | dosemu2 | qemu-irix | pipeline
                (drives the wrapper default and the catalog's runtime column)
    base        base | base-noble | base-dosemu      (the shared base image)
    runner      wine | wibo            (pe only; the default PE loader)
    apt         extra apt packages to install
    fetch       downloads, in order; each references a pin from the manifest:
                {"pin": "primary"|"parser"|"helper"|"sdk"|"binutils"|"extra0..",
                 "as": "/tmp/x.tar.gz"}
    steps       install operations, in order:
                {"op": "tar", "from": ..., "into": ..., "strip": 1,
                 "compression": "gz"|"xz"|"bz2"}
                {"op": "unzip", "from": ..., "into": ...}
                {"op": "cp", "from": "src"|[sources], "into": ...}
                {"op": "mkdir", "paths": [...]}
                {"op": "chmod", "paths": [...]} | {"op": "chmod", "recursive": "/dir"}
                {"op": "link", "target": ..., "name": ...}
                {"op": "guard", "check": "/opt/.../cl.exe"}
                {"op": "check_run", "cmd": "/opt/.../gcc --version"}
                {"op": "script", "run": "..."}      # last resort, discouraged
    env         environment variables for the image
    root        the image's install directory under /opt (defaults to the
                `<version>-<platform>` directory name); unused when `binary` is
                absolute
    binary      path of the compiler (a pipeline's compiler stage), relative to
                /opt/<root> — or absolute
                when the wrapper reaches a shared prefix (`/opt/cross/bin/gcc`)
    wrapper     {"shape": "passthrough"|"normalising", "validate_source": bool,
                 "set_e": bool, "stop_after_fatal": bool (wine: rebrew_run_fatal),
                 "source_suffixes": [...] (a -c compile of another suffix exits 2),
                 "env": [{"name": ..., "value": ..., "style": "prefix"|"export"}],
                 ...shape parameters}
                (their Dockerfile and wrapper are left alone)

Anything the schema cannot express is a `wrapper.shape` of `handwritten`, which a test
counts and lists — silent special cases are what this file exists to prevent.
"""

from __future__ import annotations

import json
import pathlib
import sys

REPO = pathlib.Path(__file__).resolve().parent
MARKER = "# Generated from sources.json by generate.py — do not edit; run `make generate`."
CURL = "curl -fsSL --retry 3 --retry-all-errors"
PIN_KEYS = ("parser", "helper", "sdk", "binutils")
BASES = ("base", "base-noble", "base-dosemu")


def manifest() -> dict[str, dict[str, object]]:
    text = (REPO / "sources.json").read_text(encoding="utf-8")
    data: dict[str, dict[str, object]] = json.loads(text)
    return data


def _text(entry: dict[str, object], key: str) -> str:
    value = entry.get(key, "")
    return value if isinstance(value, str) else ""


def recipe(entry: dict[str, object]) -> dict[str, object]:
    value = entry.get("recipe", {})
    return value if isinstance(value, dict) else {}


def _list(value: object) -> list[object]:
    return value if isinstance(value, list) else []


def pin_urls(entry: dict[str, object]) -> dict[str, tuple[str, str]]:
    """Every pinned download, keyed by the name a recipe refers to."""
    pins = {"primary": (_text(entry, "url"), _text(entry, "sha256"))}
    for key in PIN_KEYS:
        url = _text(entry, f"{key}_url")
        if url:
            pins[key] = (url, _text(entry, f"{key}_sha256"))
    for index, pin in enumerate(_list(entry.get("extra_pins"))):
        if isinstance(pin, dict):
            pins[f"extra{index}"] = (_text(pin, "url"), _text(pin, "sha256"))
    return pins


def _title(profile: str, entry: dict[str, object]) -> tuple[str, str]:
    """The image's OCI labels.

    They are recipe data because they are documentation — what the image is and
    where it came from — and every profile carries them.  The old fallback
    rendered the directory name, which is a worse label nobody chose; a missing
    one is a manifest gap, and the manifest is expected to say so.
    """
    rec = recipe(entry)
    title, description = _text(rec, "title"), _text(rec, "description")
    _require(title, f"{profile}: recipe has no title")
    _require(description, f"{profile}: recipe has no description")
    return title, description


def _require(condition: object, message: str) -> None:
    """Validation that survives `python -O`; `assert` does not."""
    if not condition:
        raise ValueError(message)


def render_dockerfile(profile: str, entry: dict[str, object]) -> str:
    rec = recipe(entry)
    base = _text(rec, "base") or "base"
    _require(base in BASES, f"{profile}: unknown base {base}")
    lines = [MARKER, f"# profile: {profile}", ""]

    lines += [f"ARG BASE_IMAGE=rebrew/{base}:1.0", "", "FROM ${BASE_IMAGE}", "", "USER root", ""]
    title, description = _title(profile, entry)
    lines += [
        'LABEL org.opencontainers.image.source="https://github.com/maci0/recompile-toolchains" \\',
        '      org.opencontainers.image.licenses="MIT" \\',
        f'      org.opencontainers.image.title="{title}" \\',
        f'      org.opencontainers.image.description="{description}"',
        "",
    ]

    apt = [str(p) for p in _list(rec.get("apt"))]
    if apt:
        lines += [
            "RUN apt-get update \\",
            f"    && apt-get install -y --no-install-recommends {' '.join(apt)} \\",
            "    && rm -rf /var/lib/apt/lists/*",
            "",
        ]

    env = rec.get("env")
    if isinstance(env, dict) and env:
        pairs = " \\\n    ".join(f"{k}={v}" for k, v in env.items())
        lines += [f"ENV {pairs}", ""]

    pins = pin_urls(entry)
    fetches = [f for f in _list(rec.get("fetch")) if isinstance(f, dict)]
    steps = [s for s in _list(rec.get("steps")) if isinstance(s, dict)]
    # Downloads run before the install steps, so a download that lands in a
    # directory of its own needs that `mkdir` to happen first — the images did
    # it in the RUN that also downloaded (`mkdir -p /opt/x /tmp/y && curl …`).
    # That step is rendered here and not repeated in the steps RUN below.
    # `setdefault` is the whole fix: the mkdir must ride the FIRST
    # download into each directory, because each RUN is a fresh layer and a
    # later layer cannot retroactively create the directory for an earlier
    # `curl -o` (bare `curl: (23) Failure writing output to destination`).
    needed: dict[str, int] = {}
    for index, f in enumerate(fetches):
        parent = str(pathlib.PurePosixPath(str(f["as"])).parent)
        if parent != "/tmp":  # noqa: S108
            needed.setdefault(parent, index)
    early: dict[int, str] = {}
    rest: list[dict[str, object]] = []
    for step in steps:
        paths = [str(p) for p in _list(step.get("paths"))]
        targets = [needed[p] for p in paths if p in needed]
        if step.get("op") == "mkdir" and targets and min(targets) not in early:
            early[min(targets)] = "mkdir -p " + " ".join(paths)
            continue
        rest.append(step)

    for index, fetch in enumerate(fetches):
        name = str(fetch.get("pin", "primary"))
        url, sha = pins.get(name, ("", ""))
        _require(url, f"{profile}: fetch names unknown pin {name}")
        # Every download is verified in-build; a pin with no hash is a manifest
        # gap, not a licence to fetch blind (the image contract test enforces
        # the same rule for the manifest itself).
        _require(sha, f"{profile}: pin {name} has no sha256 in sources.json")
        dest = str(fetch["as"])
        mkdir = f"{early[index]} && " if index in early else ""
        agent = f" -A '{fetch['user_agent']}'" if fetch.get("user_agent") else ""
        transport = str(fetch.get("transport", "curl"))
        _require(transport in {"curl", "urllib"}, f"{profile}: unknown fetch transport")
        if transport == "urllib":
            # devkitPro rejects the base image's curl TLS client with HTTP 403.
            script = (
                "import sys,shutil,urllib.request; "
                "r=urllib.request.urlopen(urllib.request.Request(sys.argv[1],"
                'headers={"User-Agent":sys.argv[3]}),timeout=120); '
                'shutil.copyfileobj(r,open(sys.argv[2],"wb"))'
            )
            command = f"python3 -c '{script}' \"{url}\" {dest} '{fetch['user_agent']}'"
            lines.append(f"RUN {mkdir}{command} \\")
        else:
            lines += [f"RUN {mkdir}{CURL}{agent} -o {dest} \\", f'        "{url}" \\']
        lines += [f'    && echo "{sha}  {dest}" | sha256sum -c -', ""]

    patches = patch_names(entry)
    if patches:
        lines += [f"COPY {' '.join(patches)} /tmp/", ""]

    steps = rest
    if steps:
        body = _render_steps(profile, steps)
        # One RUN, chained with && and carried by backslashes: a recipe step
        # that is not chained would silently become its own instruction.
        lines += [f"RUN {body[0]} \\"]
        lines += [f"    && {c} \\" for c in body[1:-1]]
        lines.append(f"    && {body[-1]}")
        lines.append("")

    wrapper_file = wrapper_filename(entry)
    lines += [f"COPY {wrapper_file} /usr/local/bin/{entrypoint_name(entry)}"]
    lines += [
        f"RUN chmod +x /usr/local/bin/{entrypoint_name(entry)}",
        "",
        f'ENTRYPOINT ["/usr/local/bin/{entrypoint_name(entry)}"]',
        "",
        "USER rebrew",
        "",
    ]
    return "\n".join(lines)


def patch_names(entry: dict[str, object]) -> list[str]:
    """Files under `patches/` that the recipe's steps apply from `/tmp`."""
    return [str(name) for name in _list(recipe(entry).get("patches"))]


def install_root(entry: dict[str, object]) -> str:
    """The image's /opt directory — not always the host_dir's tail (agbcc/arm-gba
    installs to /opt/agbcc-agbcc_arm, psp-gcc to /opt/psp-gcc-1.3.1)."""
    rec = recipe(entry)
    return _text(rec, "root") or _text(entry, "host_dir").split("/", 1)[1]


def binary_path(entry: dict[str, object]) -> str:
    binary = _text(recipe(entry), "binary")
    if binary.startswith("/"):
        return binary
    return f"/opt/{install_root(entry)}/{binary}"


def entrypoint_name(entry: dict[str, object]) -> str:
    rec = recipe(entry)
    name = _text(rec, "entrypoint")
    if name:
        return name
    wrapper = rec.get("wrapper")
    if isinstance(wrapper, dict) and _text(wrapper, "name"):
        return _text(wrapper, "name")
    return "cc"


def wrapper_filename(entry: dict[str, object]) -> str:
    """The wrapper file's name: what the recipe names, or the entrypoint's.

    `recipe.wrapper.file` is the only place this lives; a second top-level
    `wrapper_file` key used to shadow it for 53 profiles.
    """
    wrapper = recipe(entry).get("wrapper")
    name = _text(wrapper, "file") if isinstance(wrapper, dict) else ""
    return name or f"{entrypoint_name(entry)}-wrapper.sh"


def _render_steps(profile: str, steps: list[dict[str, object]]) -> list[str]:
    """Emit the recipe's operations, in order, with archive ownership normalized.

    Recipes choose commands and order; archive ownership is normalized to the
    build user because publisher IDs are not runtime identities. `mkdir`, cleanup
    `rm` and `ls` guards remain explicit recipe operations. Download cleanup and
    compiler guards are checked by `validate()`.
    """
    out: list[str] = []
    for step in steps:
        op = _text(step, "op")
        if op == "tar":
            strip = f" --strip-components={step['strip']}" if step.get("strip") else ""
            flag = {"gz": "z", "xz": "J", "bz2": "j"}[_text(step, "compression") or "gz"]
            members = " ".join(str(m) for m in _list(step.get("members")))
            wild = " --wildcards" if step.get("wildcards") else ""
            # Options come before the members: GNU tar reads everything after
            # the first member name as a member, so `tar xzf a.tar b/c --strip-
            # components=1` fails with exit 2 on the option.
            middle = f" {members}" if members else ""
            # Compiler archive owner IDs belong to the publisher, not the image runtime.
            out.append(
                f"tar x{flag}f {step['from']} --no-same-owner{strip}{wild} "
                f"-C {step['into']}{middle}"
            )
        elif op == "unzip":
            out.append(f"unzip -q {step['from']} -d {step['into']}")
        elif op == "cp":
            raw = step.get("from")
            sources = raw if isinstance(raw, list) else [raw]
            flags = _text(step, "flags") or "-a"
            out.append(f"cp {flags} {' '.join(str(s) for s in sources)} {step['into']}")
        elif op == "mkdir":
            out.append("mkdir -p " + " ".join(str(p) for p in _list(step.get("paths"))))
        elif op in {"chmod", "guard", "rm"}:
            out.append(str(step["cmd"]))
        elif op == "link":
            out.append(f"ln -s {step['target']} {step['name']}")
        elif op == "check_run":
            out.append(str(step["cmd"]))
        elif op == "script":
            out.append(str(step["run"]))
        else:
            raise ValueError(f"{profile}: unknown step op {op!r}")
    return out


def handwritten_wrapper(entry: dict[str, object]) -> str:
    """The reason this image's wrapper is not generated ("" when it is)."""
    wrapper = recipe(entry).get("wrapper")
    if isinstance(wrapper, dict) and _text(wrapper, "shape") == "handwritten":
        return _text(wrapper, "why") or "no reason given"
    return ""


def render_wrapper(profile: str, entry: dict[str, object]) -> str:
    rec = recipe(entry)
    wrapper = rec.get("wrapper")
    wrapper = wrapper if isinstance(wrapper, dict) else {}
    shape = _text(wrapper, "shape")
    if shape == "handwritten":
        raise ValueError(f"{profile}: wrapper is declared hand-written")
    if shape == "passthrough":
        return _wrapper_passthrough(profile, entry, wrapper)
    if shape == "normalising":
        return _wrapper_normalising(entry, wrapper)
    if shape == "dosbox_compile":
        return _wrapper_dosbox_compile(entry, wrapper)
    if shape == "psyq_dosemu":
        return _wrapper_psyq_dosemu(entry, wrapper)
    if shape == "daze":
        return _wrapper_daze(entry, wrapper)
    if shape == "object_mode":
        return _wrapper_object_mode(profile, entry, wrapper)
    if shape == "staged_object":
        return _wrapper_staged_object(profile, entry, wrapper)
    if shape == "psyq_native":
        return _wrapper_psyq_native(entry, wrapper)
    if shape == "sn64_pe":
        return _wrapper_sn64_pe(entry, wrapper)
    if shape == "apple_gcc":
        return _wrapper_apple_gcc(entry, wrapper)
    raise ValueError(f"{profile}: wrapper shape {shape!r} is not expressible; mark it handwritten")


def _head(
    entry: dict[str, object], what: str, wrapper: dict[str, object], *, interpreter: str = "sh"
) -> list[str]:
    """The wrapper's opening block: marker, entrypoint line, then its prose.

    The prose is the wrapper's documentation and lives in the recipe as
    `notes`; it sits between the generated header and the shellcheck directive,
    where a reader looks for it.
    """
    lines = [f"#!/bin/{interpreter}", MARKER, f"# {what} — {_text(entry, 'host_dir')}"]
    lines.extend(f"# {note}".rstrip() for note in _list(wrapper.get("notes")))
    return [
        *lines,
        "#",
        "# shellcheck source=base/wrapper-common.sh",
        ". /usr/local/lib/rebrew/wrapper-common.sh",
        "",
    ]


def _wrapper_passthrough(profile: str, entry: dict[str, object], wrapper: dict[str, object]) -> str:
    rec = recipe(entry)
    runner = _text(rec, "runner")
    helper = {"wibo": "rebrew_run", "wine": "rebrew_run", "exec": "rebrew_exec"}[runner]
    if wrapper.get("stop_after_fatal"):
        _require(runner == "wine", f"{profile}: stop_after_fatal needs wine, not {runner}")
        helper = "rebrew_run_fatal"
    binary = _text(rec, "binary")
    _require(binary, f"{profile}: passthrough wrapper needs a binary")
    argv = " ".join(str(a) for a in _list(wrapper.get("argv")))

    lines = _head(entry, "Entrypoint", wrapper)
    if wrapper.get("set_e"):
        lines.append("set -e")
    if wrapper.get("validate_source"):
        lines.append('rebrew_pick_source "$@"')
    suffixes = [str(s) for s in _list(wrapper.get("source_suffixes"))]
    if suffixes:
        lines += _source_suffix_check(profile, suffixes)

    # Wrapper-scoped environment, in the style the image already uses: an
    # `export`ed assignment (visible to everything the wrapper runs) or a
    # command-scoped prefix.  Image-level env belongs in the Dockerfile and is
    # not repeated here.
    exported: list[str] = []
    prefixed: list[str] = []
    for item in _list(wrapper.get("env")):
        if not isinstance(item, dict):
            continue
        name, value = _text(item, "name"), _text(item, "value")
        style = _text(item, "style")
        if style == "export_inline":
            lines.append(f"export {name}={value}")
        elif style == "export":
            lines.append(f"{name}={value}")
            exported.append(name)
        else:
            prefixed.append(f"{name}={value}")
    if exported:
        lines.append("export " + " ".join(exported))

    call = f"{helper} {binary_path(entry)}"
    if argv:
        call = f"{call} {argv}"
    if prefixed:
        for item in prefixed:
            lines.append(f"{item} \\")
    lines.append(f'{call} "$@"')
    return "\n".join(lines) + "\n"


def _source_suffix_check(profile: str, suffixes: list[str]) -> list[str]:
    """Refuse, with 2, a compile (`-c`) of a file whose suffix the driver silently ignores.

    The file operands of a compile are its sources; the `-o` value is not one.
    """
    names = [f".{s}" for s in suffixes]
    accepted = ", ".join(names[:-1]) + f" and {names[-1]}" if len(names) > 1 else names[0]
    patterns = "|".join(f"*{name}" for name in names)
    return [
        "_compile=no",
        'for _a in "$@"; do',
        '    [ "$_a" != -c ] || _compile=yes',
        "done",
        "_output=no",
        'for _a in "$@"; do',
        '    if [ "$_output" = yes ]; then _output=no; continue; fi',
        '    case "$_a" in',
        "        -o) _output=yes; continue ;;",
        f"        -*|{patterns}) continue ;;",
        "        *) ;;",
        "    esac",
        '    if [ "$_compile" = yes ] && [ -f "$_a" ]; then',
        (
            f'        echo "rebrew: $_a: {profile} accepts {accepted} sources;'
            ' its driver ignores any other suffix" >&2'
        ),
        "        exit 2",
        "    fi",
        "done",
    ]


# Strip preprocessor operands before looking for the source. A forced include
# can be a readable file that precedes the actual source on the command line.
_PREPROCESSED_ARGS = r"""OUT=""
args=()
cpp_flags=()
while [ "$#" -gt 0 ]; do
    case "$1" in
        -o)
            [ "$#" -ge 2 ] && [ -n "$2" ] || rebrew_die "-o requires an output file"
            OUT="$2"
            shift 2
            ;;
        -c) shift ;;
        -I|-D|-U|-include|-imacros|-isystem|-iquote|-idirafter)
            [ "$#" -ge 2 ] && [ -n "$2" ] || rebrew_die "$1 requires an argument"
            cpp_flags+=("$1" "$2")
            shift 2
            ;;
        -I*|-D*|-U*|-nostdinc|-undef)
            cpp_flags+=("$1")
            shift
            ;;
        *) args+=("$1"); shift ;;
    esac
done
rebrew_pick_source "${args[@]}"
[ -n "$OUT" ] || OUT="$STEM.o"
CC_FLAGS=()
for arg in "${args[@]}"; do
    [ "$arg" == "$SRC" ] || CC_FLAGS+=("$arg")
done
"""


#: The PSY-Q 2.6.3 / 3.x pipeline, verbatim: the host `cpp` preprocesses
#: with DOS line endings, CC1PSX and ASPSX each run in their own dosemu2
#: session (their DJGPP `go32` stub cannot load under DOSBox), and the
#: image's `psyq-obj-parser` turns the Sony object into an ELF relocatable.
#: Four images run exactly this, so the body lives here once; `{dir}` is the
#: recipe's install root.  Raw string on purpose: the printf formats below
#: contain literal `\r\n`, which a regular literal would turn into bytes.
_PSYQ_DOSEMU_BODY = r"""{args}
case "$SRC" in /*) SRC_ABS="$SRC" ;; *) SRC_ABS="$(pwd)/$SRC" ;; esac
case "$OUT" in /*) OUT_ABS="$OUT" ;; *) OUT_ABS="$(pwd)/$OUT" ;; esac

_work="$(mktemp -d)" || rebrew_die "cannot create a temporary directory"
# shellcheck disable=SC2064  # expand $_work now: the trap runs after it may be unset
trap "rm -rf '$_work'" EXIT
/usr/bin/cpp -E "${cpp_flags[@]}" "$SRC_ABS" > "$_work/input.i" \
    || rebrew_die "preprocessing $SRC failed"
cd "$_work" || rebrew_die "cannot enter temporary directory"

# CC1PSX wants preprocessed input with DOS line endings; the DOS side sees this
# directory as drive D: (dosemu2's `+0 <dir> +1` image, set by the helper).
unix2dos < input.i > dos_src.c || rebrew_die "line conversion for $SRC failed"
{
    printf '@echo off\r\n'
    printf 'CC1PSX.EXE -quiet %s D:\\dos_src.c -o D:\\output.s\r\n' "${CC_FLAGS[*]}"
    printf 'EXIT /B\r\n'
} > COMPILE.BAT

rebrew_dosemu_run "$_work" {dir} "D:\\COMPILE.BAT"
if [ "$DOSEMU_STATUS" -ne 0 ] || [ ! -s "$_work/output.s" ]; then
    # Assign first: SC2312 — a command substitution inside the message would
    # mask rebrew_dosemu_failure_note's own exit status.
    _note=$(set -e; rebrew_dosemu_failure_note)
    tail -n 12 "$_work/dosemu.log" >&2
    rebrew_stage_error "$DOSEMU_STATUS" "cc1psx failed for $SRC$_note"
fi

rebrew_dosemu_run "$_work" {dir} "ASPSX.EXE -quiet D:\\output.s -o D:\\output.obj"
if [ "$DOSEMU_STATUS" -ne 0 ] || [ ! -s "$_work/output.obj" ]; then
    _note=$(set -e; rebrew_dosemu_failure_note)
    tail -n 12 "$_work/dosemu.log" >&2
    rebrew_stage_error "$DOSEMU_STATUS" "aspsx failed for $SRC$_note"
fi

{dir}/psyq-obj-parser "$_work/output.obj" -o "$OUT_ABS"
"""


#: The PSY-Q 4.x pipeline, verbatim: the SDK's own `CC1PSX.EXE` and
#: `ASPSX.EXE` behind a host `cpp -P`, with the image's obj parser turning
#: the Sony object into an ELF relocatable.  Nothing in the body names a
#: version — the SDK tree comes from the image's `PSYQ_ROOT` — so four
#: images share it exactly.  Raw string on purpose: the trailing `\`
#: line continuations are the shell's, not Python's.
_PSYQ_4X_BODY = r"""# The image sets this; failing loudly beats exec'ing "/CC1PSX.EXE".
PSYQ_ROOT="${PSYQ_ROOT:?PSYQ_ROOT must point at the SDK tree (set by the image)}"

{args}

# resolve the caller's paths before changing directory
case "$SRC" in /*) SRC_ABS="$SRC" ;; *) SRC_ABS="$(pwd)/$SRC" ;; esac
case "$OUT" in /*) OUT_ABS="$OUT" ;; *) OUT_ABS="$(pwd)/$OUT" ;; esac

_work="$(mktemp -d)" || rebrew_die "cannot create a temporary directory"
# shellcheck disable=SC2064  # expand $_work now: the trap runs after it may be unset
trap "rm -rf '$_work'" EXIT

/usr/bin/cpp -P "${cpp_flags[@]}" "$SRC_ABS" > "$_work/input.i" \
    || rebrew_die "preprocessing $SRC failed"
cd "$_work" || rebrew_die "cannot enter temporary directory"

# CC1PSX consumes the preprocessed source on stdin and the SDK's own flow
# converts it to DOS line endings first, so keep both steps.
unix2dos < input.i > src.i || rebrew_die "line conversion for $SRC failed"

# SC2310: the stage helpers exit on completion by design, so they are called
# in a subshell under `||`; set -e must not turn a handled failure into an exit.
# shellcheck disable=SC2310
( rebrew_run "$PSYQ_ROOT/CC1PSX.EXE" -quiet "${CC_FLAGS[@]}" -o out.s < src.i ) \
    || rebrew_stage_error "$?" "CC1PSX failed on $SRC"
# shellcheck disable=SC2310  # same subshell contract as the CC1PSX stage
( rebrew_run "$PSYQ_ROOT/ASPSX.EXE" -quiet out.s -o out.bj ) \
    || rebrew_stage_error "$?" "ASPSX failed on the assembly CC1PSX produced"

"$PSYQ_ROOT/psyq-obj-parser" out.bj -o "$OUT_ABS"
"""


#: The SN64 PE pipeline, verbatim: the host `cpp` preprocesses, `cc1n64.exe`
#: and `asn64.exe` each run in a subshell (the shared run helper exits by
#: design, which would end the pipeline after stage one) inside a scratch
#: directory with relative filenames (they mangle absolute Unix paths), and
#: `psyq-obj-parser` turns the resulting object into an ELF relocatable.
#: Seven images share the skeleton and differ in four places, which are the
#: holes below; `{root}` is the recipe's install root.  Raw string on
#: purpose: the trailing `\` line continuations are the shell's, not
#: Python's.
_SN64_PE_BODY = r"""{args}
case "$SRC" in /*) SRC_ABS="$SRC" ;; *) SRC_ABS="$(pwd)/$SRC" ;; esac
case "$OUT" in /*) OUT_ABS="$OUT" ;; *) OUT_ABS="$(pwd)/$OUT" ;; esac

_work="$(mktemp -d)" || rebrew_die "cannot create a temporary directory"
# shellcheck disable=SC2064  # expand $_work now: the trap runs after it may be unset
trap "rm -rf '$_work'" EXIT
{cpp} "${cpp_flags[@]}" "$SRC_ABS" > "$_work/input.i" \
    || rebrew_die "preprocessing $SRC failed"
cd "$_work" || rebrew_die "cannot enter temporary directory"

# SC2310: the run helper exits by design, so a stage is called in a subshell
# under `||`; set -e must not turn a handled failure into an exit.
# shellcheck disable=SC2310
( rebrew_run /opt/{root}/{cc1} {cc1_flags} "${CC_FLAGS[@]}" -o out.s < input.i ) \
    || rebrew_stage_error "$?" "{cc1_stem} failed on $SRC"
# shellcheck disable=SC2310  # same subshell contract as the {cc1_stem} stage
( rebrew_run /opt/{root}/asn64.exe {as_flags} out.s -o out.obj ) \
    || rebrew_stage_error "$?" "asn64 failed on the assembly {cc1_stem} produced"
/opt/{root}/psyq-obj-parser out.obj -o "$OUT_ABS" {parser_flags}
"""


#: The Apple GCC pipeline: the shipped `cc1` (or `cc1plus` for C++), the
#: image's `convert_gas_syntax.py` to rewrite the assembly into what the
#: host assembler accepts, then GNU `as`.  Four images share it and differ
#: in where `cc1` lives inside the tree and which binary is the C++ front
#: end.  Raw string on purpose: the trailing `\` continuations are the
#: shell's, not Python's.
_APPLE_GCC_BODY = r"""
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

_cc1=/opt/{root}/{cc1_dir}cc1
case "$SRC" in
    *.cpp | *.cc | *.cxx | *.C)
        [ -x /opt/{root}/{cc1_dir}{cxx_probe} ] && _cc1=/opt/{root}/{cc1_dir}{cxx_probe}
        ;;
    *) ;;
esac

_work="$(mktemp -d)" || rebrew_die "cannot create a temporary directory"
# shellcheck disable=SC2064  # expand $_work now: the trap runs after it may be unset
trap "rm -rf '$_work'" EXIT

# shellcheck disable=SC2086,SC2310  # CC_FLAGS is a flag list; the helper exits by design
( rebrew_exec "$_cc1" -quiet $CC_FLAGS "$SRC_ABS" -o "$_work/out.s" ) \
    || rebrew_stage_error "$?" "cc1 failed on $SRC"
python3 /opt/{root}/convert_gas_syntax.py "$_work/out.s" "$STEM" new > "$_work/out_new.s" \
    || rebrew_die "assembler-syntax conversion failed for $SRC"
powerpc-linux-gnu-as "$_work/out_new.s" -o "$OUT_ABS"
"""


def _wrapper_apple_gcc(entry: dict[str, object], wrapper: dict[str, object]) -> str:
    """The Apple GCC pipeline (cc1, syntax converter, GNU as)."""
    body = _APPLE_GCC_BODY.replace("{root}", install_root(entry))
    body = body.replace("{cc1_dir}", _text(wrapper, "cc1_dir"))
    body = body.replace("{cxx_probe}", _text(wrapper, "cxx_probe"))
    return "\n".join(_head(entry, "Entrypoint", wrapper)) + body


def _wrapper_sn64_pe(entry: dict[str, object], wrapper: dict[str, object]) -> str:
    """The SN64 PE pipeline (cc1n64/asn64 under the run helper)."""
    body = _SN64_PE_BODY.replace("{root}", install_root(entry))
    for hole in ("cpp", "cc1", "cc1_flags", "as_flags", "parser_flags"):
        body = body.replace("{" + hole + "}", _text(wrapper, hole))
    cc1 = _text(wrapper, "cc1")
    body = body.replace("{cc1_stem}", cc1.removesuffix(".exe"))
    return "\n".join(_head(entry, "Entrypoint", wrapper, interpreter="bash")) + body.replace(
        "{args}\n", _PREPROCESSED_ARGS
    )


def _wrapper_psyq_native(entry: dict[str, object], wrapper: dict[str, object]) -> str:
    """The PSY-Q 4.x compile pipeline, from recipe data."""
    return "\n".join(
        _head(entry, "Entrypoint", wrapper, interpreter="bash")
    ) + _PSYQ_4X_BODY.replace("{args}\n", _PREPROCESSED_ARGS)


def _wrapper_psyq_dosemu(entry: dict[str, object], wrapper: dict[str, object]) -> str:
    """The PSY-Q 2.6.3/3.x compile pipeline, from recipe data."""
    body = _PSYQ_DOSEMU_BODY.replace("{dir}", f"/opt/{install_root(entry)}")
    return "\n".join(_head(entry, "Entrypoint", wrapper, interpreter="bash")) + body.replace(
        "{args}\n", _PREPROCESSED_ARGS
    )


def _wrapper_object_mode(profile: str, entry: dict[str, object], wrapper: dict[str, object]) -> str:
    """Add POSIX compile-only ELF output while retaining the original raw invocation."""
    family = _text(entry, "family")
    _require(family in {"agbcc", "agbccpp", "shc", "psyq"}, "unknown object pipeline")
    head = _head(entry, "Entrypoint", wrapper)
    head[0] = "#!/bin/bash"
    fallback = _wrapper_passthrough(profile, entry, wrapper).splitlines()[len(head) :]
    root = f"/opt/{install_root(entry)}"
    if family == "psyq":
        fallback = [
            f"printf '[ccpsx]\\ncompiler_path=Z:{root}\\nassembler_path=Z:{root}\\n' > SN.INI",
            f'SN_PATH=. rebrew_run {root}/CCPSX.EXE "$@"',
        ]
    body = r"""compile=no
for arg in "$@"; do
    [ "$arg" != -c ] || compile=yes
done
if [ "$compile" == no ]; then
__FALLBACK__
fi
set -euo pipefail
out=""
args=()
cpp_flags=()
while [ "$#" -gt 0 ]; do
    case "$1" in
        -o)
            [ "$#" -ge 2 ] && [ -n "$2" ] || rebrew_die "-o requires an output file"
            out="$2"; shift 2 ;;
        -c) shift ;;
        -I|-D|-U|-include|-isystem)
            [ "$#" -ge 2 ] || rebrew_die "$1 requires an argument"
            cpp_flags+=("$1" "$2"); shift 2 ;;
        -I*|-D*|-U*) cpp_flags+=("$1"); shift ;;
        *) args+=("$1"); shift ;;
    esac
done
rebrew_pick_source "${args[@]}"
[ -n "$out" ] || out="$STEM.o"
flags=()
for arg in "${args[@]}"; do
    [ "$arg" == "$SRC" ] || flags+=("$arg")
done
src=$(realpath -- "$SRC")
out=$(realpath -m -- "$out")
[ "$src" != "$out" ] || rebrew_die "source and output must be different files"
work=$(mktemp -d) || rebrew_die "cannot create a temporary directory"
target=""
trap 'rm -rf -- "$work"; [ -z "$target" ] || rm -f -- "$target"' EXIT
( rebrew_exec /usr/bin/cpp -P "${cpp_flags[@]}" "$src" -o "$work/input.i" )
cd "$work"
__STAGES__
[ -s output.o ] || rebrew_die "compiler pipeline produced no ELF object"
target=$(mktemp "${out}.tmp.XXXXXX")
cp --preserve=mode -- output.o "$target"
mv -fT -- "$target" "$out"
"""
    if family in {"agbcc", "agbccpp"}:
        stages = (
            f'( rebrew_exec {binary_path(entry)} "${{flags[@]}}" input.i -o output.s )\n'
            "( rebrew_exec arm-none-eabi-as -mcpu=arm7tdmi output.s -o output.o )"
        )
    elif family == "shc":
        stages = (
            f"cp -a {root}/bin/. .\n"
            "unix2dos -q -n input.i input.c\nexport SHC_LIB=. SHC_TMP=.\n"
            f"( rebrew_run {binary_path(entry)} input.c -cpu=sh4 -endian=little "
            '"${flags[@]}" -object=raw.obj )\n'
            f"( rebrew_exec python3 {root}/rof2elf.py raw.obj output.o )"
        )
    else:
        stages = (
            f"printf '[ccpsx]\\ncompiler_path=Z:{root}\\nassembler_path=Z:{root}\\n' > SN.INI\n"
            f"( SN_PATH=. rebrew_run {root}/CCPSX.EXE -c input.i "
            '"${flags[@]}" -o raw.obj )\n'
            f"( rebrew_exec {root}/psyq-obj-parser raw.obj -o output.o )"
        )
    body = body.replace("__FALLBACK__", "\n".join("    " + line for line in fallback))
    return "\n".join(head) + body.replace("__STAGES__", stages)


def _wrapper_staged_object(
    profile: str, entry: dict[str, object], wrapper: dict[str, object]
) -> str:
    """Compile into a scratch directory and publish only the object.

    SDCC and GBDK's lcc write `.asm`, `.lst` and `.sym` beside the `-o` object.
    The scratch object carries `obj_ext`: SDCC's STM8 port writes `.rel` whatever
    `-o` names.  A call without `-c` (a link) runs unchanged.
    """
    _require(_text(recipe(entry), "runner") == "exec", f"{profile}: staged_object needs exec")
    extension = _text(entry, "obj_ext")
    _require(extension.startswith("."), f"{profile}: staged_object needs obj_ext")
    argv = " ".join(str(a) for a in _list(wrapper.get("argv")))
    call = f"rebrew_exec {binary_path(entry)}" + (f" {argv}" if argv else "")
    head = _head(entry, "Entrypoint", wrapper, interpreter="bash")
    body = r"""compile=no
for arg in "$@"; do
    [ "$arg" != -c ] || compile=yes
done
if [ "$compile" == no ]; then
    __CALL__ "$@"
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
[ -n "$out" ] || out="$STEM__EXT__"
src=$(realpath -- "$SRC")
out=$(realpath -m -- "$out")
[ "$src" != "$out" ] || rebrew_die "source and output must be different files"
work=$(mktemp -d) || rebrew_die "cannot create a temporary directory"
target=""
trap 'rm -rf -- "$work"; [ -z "$target" ] || rm -f -- "$target"' EXIT
object="$work/object__EXT__"
( __CALL__ "${args[@]}" -o "$object" )
[ -s "$object" ] || rebrew_die "compiler produced no object"
target=$(mktemp "${out}.tmp.XXXXXX")
cp --preserve=mode -- "$object" "$target"
mv -fT -- "$target" "$out"
"""
    body = body.replace("__CALL__", call).replace("__EXT__", extension)
    return "\n".join(head) + body


def _wrapper_daze(entry: dict[str, object], wrapper: dict[str, object]) -> str:
    """Run the original DOS compiler stages using Daze's software backend."""
    family = _text(entry, "family")
    _require(family in {"psyq", "saturn"}, "Daze pipeline needs a PSY-Q or Saturn profile")
    head = _head(entry, "Entrypoint", wrapper, interpreter="bash")
    body = r"""set -euo pipefail
{args}
src=$(realpath -- "$SRC")
out=$(realpath -m -- "$OUT")
[ "$src" != "$out" ] || rebrew_die "source and output must be different files"
work=$(mktemp -d) || rebrew_die "cannot create a temporary directory"
target=""
trap 'rm -rf -- "$work"; [ -z "$target" ] || rm -f -- "$target"' EXIT
( rebrew_exec /usr/bin/cpp -E {cpp_flags} "${cpp_flags[@]}" "$src" -o "$work/preprocessed.c" )
cd "$work"

# Each stage keeps its exit status and watchdog; compiler files are read-only.
run_dos() {
    ( rebrew_exec /usr/local/bin/daze --no-tmp --backend unicorn \
        --mount-ro C:{dir} --mount "D:$work" \
        --env TMP=D:/ --env TEMP=D:/ "$@" )
}
unix2dos -q -n preprocessed.c dos_src.c
{precompile}
run_dos C:/{cc1}.EXE -quiet "${CC_FLAGS[@]}" D:/{input} -o D:/output.s
[ -s output.s ] || rebrew_die "compiler produced no assembly"
run_dos C:/{assembler}.EXE {as_flags} D:/output.s -o D:/output.obj
[ -s output.obj ] || rebrew_die "assembler produced no object"
{convert}
[ -s output.o ] || rebrew_die "converter produced no ELF object"
target=$(mktemp "${out}.tmp.XXXXXX")
cp --preserve=mode -- output.o "$target"
mv -fT -- "$target" "$out"
"""
    root = f"/opt/{install_root(entry)}"
    saturn = family == "saturn"
    values = {
        "dir": root,
        # The DOS preprocessor cannot read modern cpp's #0 line markers.
        "cpp_flags": "-P" if saturn else "",
        "cc1": "CC1" if saturn else "CC1PSX",
        "assembler": "AS" if saturn else "ASPSX",
        "as_flags": "" if saturn else "-quiet",
        "input": "src_proc.c" if saturn else "dos_src.c",
        "precompile": (
            "run_dos C:/CPP.EXE D:/dos_src.c -o D:/src_proc.c\n"
            '[ -s src_proc.c ] || rebrew_die "DOS preprocessor produced no source"'
            if saturn
            else ""
        ),
        "convert": (
            "( rebrew_exec sh-elf-objcopy -Icoff-sh -Oelf32-sh output.obj output.o )"
            if saturn
            else f"( rebrew_exec {root}/psyq-obj-parser output.obj -o output.o )"
        ),
    }
    for key, value in values.items():
        body = body.replace("{" + key + "}", value)
    return "\n".join(head) + body.replace("{args}\n", _PREPROCESSED_ARGS)


def _wrapper_dosbox_compile(entry: dict[str, object], wrapper: dict[str, object]) -> str:
    """A 16-bit compiler run through the shared DOSBox compile flow.

    Nine images do exactly this and differ only in data: the toolchain's home
    in the image, the tag DOSBox mounts it under, the DOS command line, the log
    file it writes, and the prose at the top of the wrapper (which is recipe
    data — `notes` — because a good wrapper says what it is doing and why).
    """
    lines = _head(entry, "Entrypoint", wrapper)
    lines += [
        "set -e",
        'rebrew_pick_source "$@"',
        'rebrew_flags_except_source "$@"',
        "",
        f"rebrew_dosbox_compile {_text(wrapper, 'dir')} {_text(wrapper, 'tool')} \\",
        f'    "{_text(wrapper, "command")}" \\',
        f"    {_text(wrapper, 'log')}",
    ]
    return "\n".join(lines) + "\n"


def _wrapper_normalising(entry: dict[str, object], wrapper: dict[str, object]) -> str:
    """The wrapper for a compiler that only needs `-o` normalised.

    Its driver finds its own `cc1` and binutils through the prefix baked in at
    build time, so the wrapper separates the output flag from the flags that go
    to the driver and passes the source explicitly.  The template had been left
    unused and did not render (it emitted a stray `extras=` and folded the flags
    into one quoted string); psp-gcc 1.3.1 is the case that fixed it.

    `absolute_prefix` is for a Windows driver that reads `/work/a.c` as an
    option: absolute paths get the prefix, and relative ones stay relative.
    """
    rec = recipe(entry)
    runner = _text(rec, "runner") or "exec"
    helper = {"wibo": "rebrew_run", "wine": "rebrew_run", "exec": "rebrew_exec"}[runner]
    default_ext = _text(wrapper, "default_extension") or "o"
    compile_flag = _text(wrapper, "compile_flag") or "-c"
    prefix = " ".join(str(a) for a in _list(wrapper.get("argv")))
    if prefix:
        prefix += " "
    lines = _head(entry, "Entrypoint", wrapper)
    lines += [
        'rebrew_pick_source "$@"',
        "",
        'OUT=""',
        '# Rotate the arguments once, leaving the driver\'s own flags in "$@".',
        "left=$#",
        'while [ "$left" -gt 0 ]; do',
        '    arg="$1"',
        "    shift",
        "    left=$((left - 1))",
        '    case "$arg" in',
        "        -o)",
        '            [ "$left" -gt 0 ] || rebrew_die "-o requires an output file"',
        '            OUT="$1"',
        "            shift",
        "            left=$((left - 1))",
        "            ;;",
        f'        {compile_flag} | "$SRC") ;;',
        '        *) set -- "$@" "$arg" ;;',
        "    esac",
        "done",
        f'[ -n "$OUT" ] || OUT="$STEM.{default_ext}"',
    ]
    drive = _text(wrapper, "absolute_prefix")
    if drive:
        lines += [
            f'case "$SRC" in /*) SRC="{drive}$SRC" ;; *) ;; esac',
            f'case "$OUT" in /*) OUT="{drive}$OUT" ;; *) ;; esac',
        ]
        paths = '-o "$OUT" "$SRC"'
    else:
        lines += [
            'case "$SRC" in /*) SRC_ABS="$SRC" ;; *) SRC_ABS="$(pwd)/$SRC" ;; esac',
            'case "$OUT" in /*) OUT_ABS="$OUT" ;; *) OUT_ABS="$(pwd)/$OUT" ;; esac',
        ]
        paths = '-o "$OUT_ABS" "$SRC_ABS"'
    lines += [
        "",
        f'{helper} {binary_path(entry)} {prefix}"$@" {paths}',
    ]
    return "\n".join(lines) + "\n"


def render_all(entries: dict[str, dict[str, object]]) -> dict[pathlib.Path, str]:
    out: dict[pathlib.Path, str] = {}
    for profile, entry in entries.items():
        host = REPO / _text(entry, "host_dir")
        out[host / "Dockerfile"] = render_dockerfile(profile, entry)
        # A build context holds one image directory, so each gets a copy.
        for name in patch_names(entry):
            out[host / name] = (REPO / "patches" / name).read_text(encoding="utf-8")
        if not handwritten_wrapper(entry):
            out[host / wrapper_filename(entry)] = render_wrapper(profile, entry)
    return out


def main(argv: list[str]) -> int:
    if set(argv) - {"--check"}:
        print("usage: generate.py [--check]", file=sys.stderr)
        return 2
    entries = manifest()
    try:
        rendered = render_all(entries)
    except (ValueError, AssertionError) as error:
        print(f"generate: {error}", file=sys.stderr)
        return 1
    if "--check" in argv:
        stale = [
            str(path.relative_to(REPO))
            for path, text in rendered.items()
            if not path.exists() or path.read_text(encoding="utf-8") != text
        ]
        if stale:
            print("generate: these files are stale — run `make generate`:", file=sys.stderr)
            for path in stale[:20]:
                print(f"  {path}", file=sys.stderr)
            return 1
        print(f"generate: {len(rendered)} file(s) up to date")
        return 0
    for target, text in rendered.items():
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
    print(f"generate: wrote {len(rendered)} file(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
