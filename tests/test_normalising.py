"""The normalising wrapper keeps each flag whole."""

from __future__ import annotations

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

import generate


def _compile(profile: str, work: Path, args: list[str]) -> list[str]:
    """Run the profile's wrapper with a stub runner and return the runner's argv."""
    log = work / "argv"
    for name in ("wibo", "exec-stub"):
        stub = work / name
        stub.write_text('#!/bin/sh\nprintf "%s\\n" "$@" > "$ARGV_LOG"\n')
        stub.chmod(0o755)
    entry = generate.manifest()[profile]
    body = generate.render_wrapper(profile, entry)
    body = body.replace(
        "/usr/local/lib/rebrew/wrapper-common.sh", str(generate.REPO / "base/wrapper-common.sh")
    )
    # An `exec` profile runs the driver itself, so the stub takes its place.
    if generate.recipe(entry).get("runner") != "wibo":
        body = body.replace(generate.binary_path(entry), str(work / "exec-stub"))
    wrapper = work / "cc"
    wrapper.write_text(body)
    wrapper.chmod(0o755)
    env = dict(
        os.environ, PATH=f"{work}:{os.environ['PATH']}", REBREW_RUNNER="wibo", ARGV_LOG=str(log)
    )
    subprocess.run([str(wrapper), *args], cwd=work, env=env, check=True, timeout=10)  # noqa: S603
    return log.read_text().splitlines()


class TestNormalising(unittest.TestCase):
    def test_flags_with_spaces_and_globs_stay_whole(self) -> None:
        for profile in ("psp-gcc-1.3.1",):
            with self.subTest(profile=profile), tempfile.TemporaryDirectory() as directory:
                work = Path(directory)
                (work / "t.c").write_text("int x;\n")
                argv = _compile(profile, work, ["-DNAME=a b", "-D", "STAR=*", "-c", "t.c"])
                for flag in ("-DNAME=a b", "-D", "STAR=*"):
                    self.assertIn(flag, argv)


if __name__ == "__main__":
    unittest.main()
