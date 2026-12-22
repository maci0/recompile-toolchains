#!/usr/bin/env python3
"""Prove the generated images are the images that were already here.

Carries its own Dockerfile and wrapper parsers: it must read a file the way
Docker and a shell do, and it must not share that reading with a renderer whose
mistakes it is supposed to catch.

    python3 tools/migrate/verify_migration.py --baseline 07a7268 [profile ...]

The migration replaced 272 hand-written Dockerfiles (and 233 hand-written
wrappers) with files rendered from ``sources.json``.  A rewrite of that size is
only safe if it can be *shown* to change nothing, so this checks out the
baseline revision into a throw-away worktree and compares each profile's
semantics — base image, apt packages, pins and their hashes, env, entrypoint,
install steps, wrapper commands — against the generated file now in the tree.

``semantics()`` normalises quoting, line continuation, path spelling and
ordering, so an equal verdict means the image builds the same toolchain, not
that the file text matches.  Anything not equal is printed, and the exit status
is non-zero.
"""

from __future__ import annotations

import argparse
import collections
import hashlib
import json
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
from typing import TypedDict

REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "tools" / "migrate"))

import generate  # noqa: E402

#: Differences made on purpose since the baseline, keyed by profile: the reason,
#: the texts one of which every one of that profile's problems must contain,
#: and, for a changed wrapper, the sha256 of the acknowledged wrapper, so any
#: other difference, or any later edit to that wrapper, still fails the run.
#: The clang images fetched ncurses' libtinfo5 over plaintext http; the same
#: bytes are served over https (sha256 unchanged), so the pin was upgraded
#: while migrating.  The Switch clang wrappers pass `-target aarch64-linux-elf`
#: ahead of the caller's flags: the prebuilt host compilers otherwise write
#: x86-64 objects.  The delphi-1.0 wrapper keeps an 8.3 source basename instead
#: of staging every source as SRC.DPR, because DCC takes the NE module name from it.
_SWITCH_TARGET = "selects the Switch target (-target aarch64-linux-elf)"
ACKNOWLEDGED: dict[str, tuple[str, tuple[str, ...], str | None]] = {
    "clang-3.9.1": (
        f"pin upgraded from http to https (same sha256); {_SWITCH_TARGET}",
        ("http://deb.debian.org", "wrapper line "),
        "a24e177fe1f387136c973a982d3c1cdf4ff70bc08b3f593f8ef5504de3fb0a76",
    ),
    "clang-4.0.1": (
        _SWITCH_TARGET,
        ("wrapper line ",),
        "296bd9615488ce36f9be9951db81123eb7e9922d9759527b18e0978dffdaf308",
    ),
    "clang-8.0.0": (
        f"pin upgraded from http to https (same sha256); {_SWITCH_TARGET}",
        ("http://deb.debian.org", "wrapper line "),
        "8fa5c018b1adbe110293c66fdc79c45b43e054059c4852df5a541695e40a51b7",
    ),
    "clang-9.0.0": (
        f"pin upgraded from http to https (same sha256); {_SWITCH_TARGET}",
        ("http://deb.debian.org", "wrapper line "),
        "edc0f40df81aa8b035487590693d424eab23630bb9f00d15148d93008687cc0e",
    ),
    "delphi-1.0": (
        "wrapper preserves the 8.3 module name and stages program units, flags and maps",
        ("wrapper line ",),
        "2af1a8a57e7d38304aa01b9b4df4181aec99c305e152dc8979e100845a31ef7d",
    ),
    "psp-gcc-1.3.1": (
        "wrapper keeps flags that contain spaces or glob characters whole",
        ("wrapper line ",),
        "443a2ab93850780aaa4c98fc10a677ae0b302f1b75ec86fec8930ef818c070c8",
    ),
}


#: Mirrors (mirror URL -> upstream URL) serving byte for byte the files their upstreams served,
#: so every sha256 pin stayed: archaic-toolchains copies of third-party media, and an upstream's
#: own commit-pinned copy of a file a rolling release served.  verify reads a mirror URL as its
#: upstream: moving a pin to its mirror is no migration difference, and every other one still is.
MIRRORS: dict[str, str] = json.loads(
    (REPO / "tools" / "migrate" / "mirrors.json").read_text(encoding="utf-8")
)


class CommitArchive(TypedDict):
    """The branch archive a commit archive replaced: one tree, other bytes."""

    branch: str
    branch_sha256: str
    sha256: str


#: GitHub archives fetched by commit (URL -> the branch archive it replaced).  The
#: archive of a commit names its top directory after the commit, so its sha256
#: differs from the branch archive of that commit; the trees were compared member
#: by member when the pins moved (2026-11-22).  verify reads each one as the
#: branch archive and its sha256, like a mirror.
COMMIT_ARCHIVES: dict[str, CommitArchive] = json.loads(
    (REPO / "tools" / "migrate" / "commit-archives.json").read_text(encoding="utf-8")
)


def predecessors() -> dict[str, str]:
    """Every pinned or labelled string to read as the one it replaced."""
    found = dict(MIRRORS)
    for url, archive in COMMIT_ARCHIVES.items():
        found[url] = archive["branch"]
        found[archive["sha256"]] = archive["branch_sha256"]
    # The generated image label now names the repository that builds it.
    found['org.opencontainers.image.source="https://github.com/maci0/recompile-toolchains"'] = (
        'org.opencontainers.image.source="https://github.com/maci0/rebrew"'
    )
    return found


def unmirrored(directory: pathlib.Path, into: pathlib.Path) -> pathlib.Path:
    """*directory*, or a copy at *into* whose text files name each pin's predecessor."""
    replaced = predecessors()
    texts: dict[pathlib.Path, str] = {}
    for path in directory.rglob("*"):
        if not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:  # a binary COPY source: no URL to put back
            continue
        if any(mirror in text for mirror in replaced):
            texts[path.relative_to(directory)] = text
    if not texts:
        return directory
    shutil.copytree(directory, into)
    for rel, original in texts.items():
        text = original
        for mirror, upstream in replaced.items():
            text = text.replace(mirror, upstream)
        (into / rel).write_text(text, encoding="utf-8")
    return into


#: Intentional post-migration repairs, qualified by the 2026-10-25 smoke and
#: pipeline tests. Hash both files so unrelated recipe/wrapper edits still fail.
# Guarded ELF output repair: mv -f to mv -fT refuses directories and symlink-to-directory
# targets instead of moving a temp-named object into them.
QUALIFIED_REPAIRS: dict[str, str] = {
    # Staged preprocessors and watchdogs, including the SN0001/SN0006 directory-mode repair.
    "gcc-2.7.2-sn0001": "2d0aa26341c39d1e641bee74d9e8581f903e89f16669f00f50b797c92b720a1b",
    "gcc-2.7.2-sn0001-cxx": "ba5796c6d44f31cefdddc2eebbffb9c766c6e5cee1b24b3948ddd9ff0b1744c2",
    "gcc-2.7.2-sn0004": "0e70eb4b3d0a7fac071d4e2816a34c98549511daade31523ed14a42aed1b672c",
    "gcc-2.7.2-sn0006": "1ceff4f9bf784f11f13951dc2617bf89279173a2cce9d35ec021c8f3736839a0",
    "gcc-2.7.2-sn0006-cxx": "a6c2f7ca3c18b477c9b4b42bbaf4244c522a8158cd78c6441b849177cc3028f9",
    "gcc-2.7.2-snew": "4d5ab93276ed559b08135dda867efcd0796a066cd22b20079fbce2ad30f55b42",
    "gcc-2.8.1-sn": "f63de1680613435002bfe761bc092e4457b0bde3597c30f6722d68f618e588a1",
    "gcc-2.8.1-sn-cxx": "0e5806507a118ac352682160b8bb619ef7f12188f8aba905c2c43aa1aee94456",
    "gcc-2.8.1-snew-cxx": "d906ee13622bf087bbdc21e48c134a26ae8ddceb16a0fedf249f80b8a735b7db",
    "gcc-3.1-1041": "d08faa98d42f6846fe5046df36a139f9d2333694aeb877e9dd45a3cda2707ce7",
    "gcc-4.0.0-5026": "b5926d9db15e6ec3f210d99edb0b110e22a849a039dcc9cbde937437eea980e1",
    "gcc-4.0.1-5363": "f258dbac27cf610499f6a2caa949ec4dfdba8e592dbd9b3be63ad8969fba0b03",
    "gcc-4.0.1-5370": "b6331f61bed4994a4eb5142dff076a08ee70dbff684a3091b4a2bf2f39d3863b",
    "psyq-2.6.3-221": "bdc2acacda0d8a4b124c5f4ed774926c9ef39568f20e369896f0392487b6a0d2",
    "psyq-3.3": "317d8215e128ae4612cd8f8b3652aee69740263b0ca3176a160bfcd88dcdcc77",
    "psyq-3.5": "aac14338cea0b73f6932cb5db21ad9ca31444b378df7f59c59ad4de295ab77a5",
    "psyq-3.6": "fd76b23fae1cf5c491a8dd9cfc533b24038d9c63833506a8fb7888b0a2724a98",
    "psyq-4.0": "f8c2aa22795a4333140566477f8078e03216da6840ba9501773a2b92f7caa745",
    "psyq-4.1": "d94662d72d45044be6936bf07e2215cf5deb672dc11c56d48df2c43eca777b8f",
    "psyq-4.3": "4fc63101f3ba273d4fbb1dc2e17fff1c9f28e14619ee42aadfdeb5c99bacf950",
    "psyq-4.4": "da381936abe20069390aef06b8b081f078a6da3271c14f6909d014b3d3572a09",
    # PSY-Q 4.5 adds SDK byte pin 495697696a3288866d83ff7b7aff423560ffaffd3e212274417f3348cc0b29f8;
    # the baseline pinned only its git commit, without an archive checksum.
    "psyq-4.5": "1a6ae9efb83a75e9a1028f7dd5ad6c08865d6120035984f1fa628f33c29f52b2",
    "agbcc": "3bcda7fc464f5dc5f22e9a269d0173395b4dfc1829ec756babfe6e746c1d02e0",
    "agbcc-arm-gba": "fa48f02d526b341de33981e2d4151c158a14a0391d78692fcef92b2bcdb36231",
    "agbcc-fe8j": "4b1b605a7e67cd293b8b0045371ac6344f36959ccc08d0ab1acb9d5b65c7a6d0",
    "agbcc-old-gba": "e15bca3645efb02c56ffcf727f70fad1fc83e8e1a45db2350df18d6b86451a4f",
    "agbccpp": "b22284bde9f319516962169bd08c3aa37cfffa7f68aafc38f0b4be6a644dfc46",
    "borland-3.1-decompme": "1755086e1301301b03f9d245b080fd6bfec9001cc8b6c0cfa2ca3391b9ff6d19",
    "ee-gcc-2.9-991111b-r4": "b2d870b85eda4109a5c15a6d13c9197f5c412242bf9f4b72bb52fa55d80a86bf",
    "gcc-3.2-rh8": "8f96d6782c498835d0c522122f64dac68fe717cb3ae5e8b73b80e7db50e0061a",
    "msvc-6.0-win9x": "05ebc8ce2823c11b9a616f757be27cd5da82b93d6b489f6cbed112544c258f4c",
    "msvc-7.1": "ed09389f8d91fbd83b87c01ae4ef9b68a9d8f890dc1c996274c2fceab0084dfe",
    "msvc-8.0": "b559788b4b707b12cba5890f18177e265bd0fbda603d4812ecb13265a87783bf",
    "msvc-8.0-portable": "f0f303a32c972165b09b6a579712cd7553a7c220e99af44ac783cdfa4afd9e98",
    "msvc-8.0-sp1": "d469f76f4346c7ea511dab436ac54ecebdd0ab99661071472c8346fd95f2c93b",
    "gcc-2.8.1-pm": "f7d4c1539c74ab2d48142cdcafd73f6f941bb2e82009f2a2549e09bc8e0f7b36",
    "ido-4.1": "051dfd67b68aa298412d4d3b8e9b203bedd5f5d4d9bfcc36db3ac35e274c8b8b",
    "saturn-cygnus-2.7-96Q3": "c14ae23f7ad425da513967b29fbad4567f5b0e81e499a77bce62c2ce9ec14e56",
    "msc-6.0": "6f967ae6409917976bc6602e3fe1612aa2bb6defaffa523142b20ed504fe87f8",
    "psyq-4.6": "fe84ace1e1624f3cdb3b12be93294a01ecd4a649534be1a418fc6c1cc1d18f7e",
    "shc-5.0r10": "5612b1c77b85ea6f999bd42c0718af1a4f95a12381f3cdaaf7186f4f33b86fb3",
    "shc-5.0r26": "a62b5666e659c1244169fe612cb11c6ef8ee854a7900c733eb0e83fec1825a4e",
    "shc-5.0r28": "0ce49153aa042a5d6645b299b27a78dbeea26e6ea91f08f2ccd52013e1bd3856",
    "shc-5.0r31": "8d5b7d1fa679b18ecc6d67471099e372988a1f61e966e798b4e378045e03c1cf",
    "shc-5.0r32": "c61fd6932be19268c7c8ec78c8851da0a67f1723ac5b26492fcc9cc5351dd613",
    "shc-5.1r01": "cfd0e4020fc0e3b0751b302b4990993b2165ef3642d66f38036842e808450214",
    "shc-5.1r03": "f3687728d0ba51d850b5b2b9364bb68bf6f209124f02e2d9a024766938b5e36b",
    "shc-5.1r04": "dbc6afc580059a47b0ba95836d95ea2e1add8c88428d179f1b59538be770a3ed",
    "shc-5.1r08": "b7d9812aeea3132dad0fac4d63cab09718876ae9490fb810db9acb3e78f16c67",
    "shc-5.1r11": "6675d9b75dbdf61331b68e8c8513719dc5e6b2fbea592f9bc851e063518037e5",
    "shc-5.1r13": "8db534cde2ca19a30412b05f73cc1b5c16ec9fed95e159dc449e84994af59fa4",
    "ido-5.2": "3bd21bf2b606d02a9a796086f130b4d8f6381bd57074532f05be2e5c45aee2d7",
    "ido-5.3-cxx": "5b0f523c859a8ae7dad1d4494ad1afdc165b38f20d9691e19a587f0d92e5f85b",
    "ido-6.0": "f8db0d95cbbd203995a8370339c155b89d33fd29d3d81cf96a60c4e087f80434",
    "ido-mipspro-744": "0b963e9d430e89f9771b90192db38983790d5fa2b54b0bc8c26490eb30ce3691",
    "watcom-10.0a": "316cd128486e528e5a24ed6d64b931230267a51eacdf71c4b69021e996f0bcc0",
    "watcom-10.0a-cxx": "57bbef244c005fef4c73314f0f7957410c4d2373feedf9f1ce8e45961c694a1b",
}


def checkout(rev: str, into: pathlib.Path) -> pathlib.Path:
    """Check ``rev`` out into ``into`` and return it.

    The comparison needs the files as they were before the migration, so it
    works on a copy of the repository rather than on the tree it is verifying.
    A shallow clone does not have that revision at all, and `git worktree add`
    answers that with a bare exit 128, so the revision is checked first.
    """
    known = subprocess.run(  # noqa: S603  (fixed argv, no shell)
        ["git", "cat-file", "-e", f"{rev}^{{commit}}"],  # noqa: S607
        cwd=REPO,
        check=False,
        capture_output=True,
    )
    if known.returncode:
        raise SystemExit(
            f"verify: {rev} is not in this clone — a shallow checkout hides it, "
            f"so fetch the full history or pass another --baseline"
        )
    if into.exists():
        shutil.rmtree(into)
    subprocess.run(  # noqa: S603  (fixed argv, no shell)
        ["git", "worktree", "add", "--detach", str(into), rev],  # noqa: S607
        cwd=REPO,
        check=True,
        capture_output=True,
    )
    return into


def discard(tree: pathlib.Path, scratch: pathlib.Path) -> None:
    """Remove the worktree and the temporary directory that held it."""
    subprocess.run(  # noqa: S603  (fixed argv, no shell)
        ["git", "worktree", "remove", "--force", str(tree)],  # noqa: S607
        cwd=REPO,
        check=False,
        capture_output=True,
    )
    shutil.rmtree(scratch, ignore_errors=True)


def copy_sources(directory: pathlib.Path) -> list[str]:
    """Every ``COPY`` source in the generated Dockerfile, checked to exist.

    A COPY of a file that is not in the build context fails the build, so this
    is an integrity check rather than an equivalence one.
    """
    problems: list[str] = []
    text = (directory / "Dockerfile").read_text(encoding="utf-8")
    for line in instructions(text):
        m = re.match(r"COPY\s+(?:--from=\S+\s+)?(\S+)\s+(\S+)", line.strip())
        if m and not m.group(1).startswith("$") and not (directory / m.group(1)).exists():
            problems.append(f"COPY {m.group(1)} has no such file")
    return problems


# ---------------------------------------------------------------- the parsers
#
# These read a Dockerfile and its wrapper the way Docker and a shell do: line
# continuations joined, comments dropped before that (a comment inside a
# continued `RUN` swallows the rest of the command if you keep it), the
# install steps and the entrypoint's delivery separated.  They were in
# `derive_and_verify.py`, which existed to re-derive recipes from a baseline;
# that tooling is gone and this proof is what needed them.


def instructions(text: str) -> list[str]:
    """The Dockerfile's instructions, joined across line continuations.

    Comments are dropped wherever they appear, including *inside* a multi-line
    instruction, which is what Docker itself does before joining.  Treating one
    as part of the command swallowed everything after it on that command:
    msvc-6.0-sp6 copies `MSPDB60.DLL` next to `CL.EXE` after a comment, and the
    copy — which its wrapper needs — vanished from the derived recipe while the
    comparison, using this same parser, called the result equal.
    """
    out, buf = [], ""
    for raw in text.splitlines():
        line = raw.rstrip()
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        buf = f"{buf} {line.strip()}" if buf else line.strip()
        if buf.endswith("\\"):
            buf = buf[:-1].rstrip()
            continue
        out.append(buf)
        buf = ""
    if buf:
        out.append(buf)
    for index, instruction in enumerate(out):
        verb, *arguments = instruction.split(maxsplit=1)
        out[index] = verb.upper() + (" " + arguments[0] if arguments else "")
    return out


def _inline_wrapper(instruction: str) -> bool:
    return instruction.startswith("RUN printf ") and "> /usr/local/bin/" in instruction


def wrapper_text(d: pathlib.Path) -> tuple[str, str]:
    parsed = instructions((d / "Dockerfile").read_text())
    entrypoint = semantics(d)["entrypoint"]
    for ins in reversed(parsed):
        match = re.fullmatch(r"COPY (\S+\.sh) /usr/local/bin/" + re.escape(entrypoint), ins)
        if match and (source := d / match[1]).is_file():
            return match[1], source.read_text()
    lines: list[str] = []
    for ins in parsed:
        if _inline_wrapper(ins):
            for quoted in re.findall(r"'((?:[^']|'\\'')*)'", ins):
                chunk = quoted.replace("'\\''", "'")
                if not chunk.startswith("%s"):
                    lines.append(chunk)
    return "", "\n".join(lines) + "\n"


class Semantics(TypedDict):
    """The instruction-by-instruction meaning of one Dockerfile + wrapper."""

    base: str
    stages: list[str]
    apt: list[str]
    pins: list[str]
    env: dict[str, str]
    labels: dict[str, str]
    delivery: list[str]
    entrypoint: str
    entrypoint_command: str
    user: str
    workdir: str


def semantics(d: pathlib.Path) -> Semantics:
    """What the image *does*, independent of formatting or comments."""
    text = (d / "Dockerfile").read_text()
    base = "base"
    stages: list[str] = []
    apt: list[str] = []
    pins: list[str] = []
    env: dict[str, str] = {}
    labels: dict[str, str] = {}
    delivery: list[str] = []
    entrypoint = ""
    entrypoint_command = ""
    user = ""
    workdir = ""
    for ins in instructions(text):
        verb = ins.split(" ", 1)[0].upper()
        if verb == "ARG":
            m = re.match(r"ARG BASE_IMAGE=(\S+)", ins)
            if m:
                base = m.group(1)
        elif verb == "FROM":
            stages.append(ins.split(" ", 1)[1])
        elif verb == "ENTRYPOINT":
            entrypoint_command = ins.split(" ", 1)[1]
            m = re.search(r'"(/usr/local/bin/[^"]+)"', ins)
            if m:
                entrypoint = pathlib.Path(m.group(1)).name
        elif verb == "LABEL":
            # Labels are documentation, and documentation nobody compares is
            # documentation that rots; a wrong title/description is a defect
            # like any other.
            labels.update(re.findall(r"(org\.opencontainers\.image\.[a-z]+)=\"([^\"]*)\"", ins))
        elif verb == "USER":
            user = ins.split(" ", 1)[1]
        elif verb == "WORKDIR":
            workdir = ins.split(" ", 1)[1]
        elif verb == "ENV":
            name, *values = ins[4:].split(maxsplit=1)
            if "=" not in name:
                env[name] = values[0] if values else ""
            else:
                # Keep quote and escape syntax so expansion changes cannot compare equal.
                env.update(
                    re.findall(
                        r"""(?:^|\s)([^\s=]+)=((?:'[^']*'|"(?:\\.|[^"\\])*"|\\.|[^\s'"\\])*)""",
                        ins[4:],
                    )
                )
        elif verb == "RUN":
            body = ins[4:]
            # A printf'd inline wrapper and its trailing `chmod` share one RUN;
            # only the printf itself is wrapper text, the rest is image setup.
            if _inline_wrapper(ins):
                body = body.split("> /usr/local/bin/", 1)[-1]
                body = body[body.find("&&") + 2 :] if "&&" in body else ""
            if "curl" in body:
                pins += re.findall(r'"(https?://[^"]+)"', body)
            m = re.search(r"apt-get install -y --no-install-recommends ([^&|;]+)", body)
            if m:
                apt += sorted(m.group(1).split())
            for raw_cmd in re.split(r"\s*&&\s*", body):
                cmd = raw_cmd.strip()
                # counted, not deduped: the entrypoint must be made executable
                # exactly once, after the COPY that puts it there.  Deduping
                # this is what hid 53 images whose install step chmod'd a file
                # that did not exist yet.
                if cmd.startswith("chmod +x /usr/local/bin/"):
                    delivery.append(cmd)
    return {
        "base": base,
        "stages": stages,
        "apt": apt,
        "pins": pins,
        "env": env,
        "labels": labels,
        "delivery": delivery,
        "entrypoint": entrypoint,
        "entrypoint_command": entrypoint_command,
        "user": user,
        "workdir": workdir,
    }


#: Clauses that are the same command written by a different mechanism, or that
#: another stage already compares: the download, the
#: entrypoint's delivery, and the apt bookkeeping.
_DROPPED_CLAUSES = (
    re.compile(r"^curl -fsSL"),
    re.compile(r"^chmod \+x /usr/local/bin/"),
    re.compile(r"^rm -rf /var/lib/apt/lists"),
    re.compile(r"^apt-get (update|install)"),
)


def _canonical_tar(clause: str) -> str:
    """GNU tar reads long options anywhere before the members, so where
    `--strip-components=1` sits relative to `-C` is not part of the command."""
    tokens = clause.split(" ")
    if tokens[0] != "tar":
        return clause
    # Numeric archive owners do not affect compiler contents; generation tests enforce this flag.
    tokens = [arg for arg in tokens if arg != "--no-same-owner"]
    flags = [token for token in tokens[1:] if token.startswith("--")]
    rest = [token for token in tokens[1:] if not token.startswith("--")]
    return " ".join(["tar", *flags, *rest])


def install_clauses(text: str) -> list[str]:
    """The clauses an image runs to install its toolchain, as written.

    A second, independent comparison to the classified one: this reads the
    clauses as text, so it cannot agree with a renderer by mis-reading a
    command the same way twice.  The classified stage missed a truncated
    `ln -s "$(ldconfig -p | awk …)"` for exactly that reason.
    """
    return [
        _canonical_tar(clause)
        for clause in _run_clauses(text)
        if not any(pattern.match(clause) for pattern in _DROPPED_CLAUSES)
    ]


def _run_clauses(text: str) -> list[str]:
    out: list[str] = []
    for ins in instructions(text):
        if not ins.startswith("RUN "):
            continue
        body = ins[4:]
        if _inline_wrapper(ins):
            # Only the printf is wrapper text; later commands still install the image.
            body = body.split("> /usr/local/bin/", 1)[-1].partition("&&")[2]
        for part in body.split("&&"):
            clause = part.strip()
            if clause:
                out.append(clause)
    return out


def wrapper_lines(directory: pathlib.Path) -> list[str]:
    """The wrapper, exactly as written — commands *and* prose.

    Compared as text for the same reason the install clauses are: the
    classified wrapper comparison sorts the tokens of a `rebrew_…` call, which
    would hide a swapped argument, and an argument is the whole point of a
    compiler wrapper.  Comments are kept too (minus the generator's own
    header): the wrapper's prose says how the compiler has to be driven, and a
    generated file that drops a paragraph is a documentation regression, not a
    formatting difference.
    """
    _, text = wrapper_text(directory)
    out: list[str] = []
    buf = ""
    for raw in text.splitlines():
        stripped = raw.strip()
        if not stripped or stripped == "#":
            continue
        if stripped.startswith("#!"):
            continue
        if stripped.startswith("#"):
            # prose is its own entry; a comment inside a continued command does
            # not continue it
            if buf:
                out.append(buf)
                buf = ""
            if stripped.startswith((generate.MARKER, "# Entrypoint —", "# shellcheck source=")):
                continue
            out.append(re.sub(r"\s+", " ", stripped))
            continue
        buf = f"{buf} {stripped}" if buf else stripped
        if buf.endswith("\\"):
            buf = buf[:-1].rstrip()
            continue
        out.append(buf)
        buf = ""
    if buf:
        out.append(buf)
    return out


def _differences(label: str, old: list[str], new: list[str]) -> list[str]:
    """What changed between two line lists, counting duplicates.

    Membership was the wrong test: `line not in new` finds nothing when a line
    was *duplicated*, and `old == new` had already failed — so a wrapper that
    sourced the shared helper twice was reported as no difference at all.
    """
    if old == new:
        return []
    lost = collections.Counter(old) - collections.Counter(new)
    gained = collections.Counter(new) - collections.Counter(old)
    problems = [f"{label} lost: {line}" for line in list(lost.elements())[:4]]
    problems += [f"{label} gained: {line}" for line in list(gained.elements())[:4]]
    return problems or [f"{label}: the same lines in a different order"]


def wrapper_diff(old_dir: pathlib.Path, new_dir: pathlib.Path) -> list[str]:
    return _differences("wrapper line", wrapper_lines(old_dir), wrapper_lines(new_dir))


_CHECKSUM_CLAUSE = re.compile(r'^echo "[0-9a-f]{64} +([^\"]+)"')


def clause_diff(old_dir: pathlib.Path, new_dir: pathlib.Path) -> list[str]:
    """Raw install clauses that changed, beyond the ones already accounted for."""
    old = install_clauses((old_dir / "Dockerfile").read_text(encoding="utf-8"))
    new_text = (new_dir / "Dockerfile").read_text(encoding="utf-8")
    new = install_clauses(new_text)
    # Generation groups downloads and checks before installation. Compare
    # checks independently, but never accept one that moved after its file's use.
    problems = _differences(
        "checksum",
        sorted(c for c in old if _CHECKSUM_CLAUSE.match(c)),
        sorted(c for c in new if _CHECKSUM_CLAUSE.match(c)),
    )
    problems += _differences(
        "clause",
        [c for c in old if not _CHECKSUM_CLAUSE.match(c)],
        [c for c in new if not _CHECKSUM_CLAUSE.match(c)],
    )
    # Apt and chmod clauses still count as uses even when compared elsewhere.
    raw_new = _run_clauses(new_text)
    for index, clause in enumerate(raw_new):
        if match := _CHECKSUM_CLAUSE.match(clause):
            path = match[1]
            reference = re.compile(rf"(?<![\w./-]){re.escape(path)}(?![\w./-])")
            if any(
                reference.search(previous)
                and not _CHECKSUM_CLAUSE.match(previous)
                and not previous.startswith("curl ")
                for previous in raw_new[:index]
            ):
                problems.append(f"checksum follows use: {path}")
    return problems


def diff(old_dir: pathlib.Path, new_dir: pathlib.Path) -> list[str]:
    old, new = semantics(old_dir), semantics(new_dir)
    # "copies" is deliberately absent: the old files printf'd the wrapper
    # inline and the generated ones COPY it from a sibling file, so the
    # delivery differs while the wrapper *text* — compared line by line in
    # wrapper_diff() — is identical.  copy_sources() checks the new COPY has a
    # file to copy, which is the failure this would otherwise hide.
    keys = (
        "base",
        "stages",
        "apt",
        "pins",
        "env",
        "labels",
        "delivery",
        "entrypoint",
        "entrypoint_command",
        "user",
        "workdir",
    )
    return [
        f"{key}: {old.get(key)!r} -> {new.get(key)!r}"
        for key in keys
        if (key in old or key in new) and old.get(key) != new.get(key)
    ]


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--baseline",
        required=True,
        help="revision holding the hand-written files (e.g. 07a7268); HEAD would "
        "compare the generated files with themselves",
    )
    parser.add_argument("profiles", nargs="*", help="profiles to check (default: all)")
    args = parser.parse_args(argv)

    entries = generate.manifest()
    wanted = args.profiles or list(entries)
    unknown = [p for p in wanted if p not in entries]
    if unknown:
        print(f"verify: no such profile: {', '.join(unknown)}", file=sys.stderr)
        return 2

    tmp = pathlib.Path(tempfile.mkdtemp(prefix="rebrew-baseline-"))
    base = checkout(args.baseline, tmp / "tree")
    try:
        differ: list[tuple[str, list[str]]] = []
        acknowledged: list[tuple[str, str]] = []
        skipped = 0
        for profile in wanted:
            entry = entries[profile]
            host = pathlib.Path(str(entry["host_dir"]))
            old_dir, new_dir = base / host, REPO / host
            if not (old_dir / "Dockerfile").exists():
                skipped += 1  # new image, nothing to compare against
                continue
            if not (new_dir / "Dockerfile").exists():
                # a name typo or a missing generation would otherwise compare
                # two empty directories and call it equal
                print(f"  {profile}: no generated Dockerfile at {host}", file=sys.stderr)
                differ.append((profile, [f"missing {host}/Dockerfile"]))
                continue
            new_dir = unmirrored(new_dir, tmp / "unmirrored" / host)
            problems = (
                diff(old_dir, new_dir)
                + clause_diff(old_dir, new_dir)
                + wrapper_diff(old_dir, new_dir)
                + copy_sources(new_dir)
            )
            if not problems:
                continue
            if profile in QUALIFIED_REPAIRS:
                data = (new_dir / "Dockerfile").read_bytes() + wrapper_text(new_dir)[1].encode()
                if hashlib.sha256(data).hexdigest() == QUALIFIED_REPAIRS[profile]:
                    acknowledged.append((profile, "qualified compiler pipeline or access repair"))
                    continue
            if profile in ACKNOWLEDGED:
                why, expected, wrapper_sha256 = ACKNOWLEDGED[profile]
                if wrapper_sha256 is not None:
                    got = hashlib.sha256(wrapper_text(new_dir)[1].encode()).hexdigest()
                    if got != wrapper_sha256:
                        problems.append(
                            f"wrapper sha256 {got} is not the acknowledged {wrapper_sha256}"
                        )
                if all(any(text in problem for text in expected) for problem in problems):
                    acknowledged.append((profile, why))
                    continue
            differ.append((profile, problems))
        print(
            f"verify: {len(wanted) - skipped} compared, {skipped} new, "
            f"{len(acknowledged)} acknowledged, {len(differ)} differ"
        )
        for profile, why in acknowledged:
            print(f"  acknowledged: {profile}: {why}")
        for profile, problems in differ:
            print(f"  {profile}")
            for problem in problems:
                print(f"    {problem}")
        return 1 if differ else 0
    finally:
        discard(base, tmp)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
