"""A compiler that silently ignores some source suffixes is refused them before it runs."""

from __future__ import annotations

import copy
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

import generate

_ACCEPTED = "accepts .C, .cc, .c, .cxx and .c++ sources"


class TestSourceSuffixes(unittest.TestCase):
    def test_ido_53_cxx_refuses_a_suffix_its_driver_ignores(self) -> None:
        # Measured on the image: .cpp, .CC, .cp, .i and .ii exit 0 with no object.
        with tempfile.TemporaryDirectory() as directory:
            tools = Path(directory) / "tools"
            work = Path(directory) / "work"
            tools.mkdir()
            work.mkdir()
            runner = tools / "qemu-irix"
            runner.write_text('#!/bin/sh\nprintf "%s\\n" "$@" > "$RUN_LOG"\n')
            runner.chmod(0o755)
            entry = copy.deepcopy(generate.manifest()["ido-5.3-cxx"])
            generate.recipe(entry)["binary"] = str(runner)
            body = generate.render_wrapper("ido-5.3-cxx", entry).replace(
                "/usr/local/lib/rebrew/wrapper-common.sh",
                str(generate.REPO / "base/wrapper-common.sh"),
            )
            wrapper = tools / "cc"
            wrapper.write_text(body)
            wrapper.chmod(0o755)
            log = tools / "args"
            for name in ("t.cpp", "t.CC", "t.cc", "t.o"):
                (work / name).write_text("int f(int x) { return x + 1; }\n")

            def run(*args: str) -> subprocess.CompletedProcess[str]:
                log.unlink(missing_ok=True)
                return subprocess.run(  # noqa: S603 (generated wrapper, stub runner)
                    [str(wrapper), *args],
                    cwd=work,
                    env=dict(os.environ, RUN_LOG=str(log)),
                    capture_output=True,
                    text=True,
                    timeout=10,
                    check=False,
                )

            for source in ("t.cpp", "t.CC"):
                with self.subTest(source=source):
                    refused = run("-c", source, "-o", "t.o")
                    self.assertEqual(refused.returncode, 2, refused.stderr)
                    self.assertIn(f"rebrew: {source}: ido-5.3-cxx {_ACCEPTED}", refused.stderr)
                    self.assertFalse(log.exists(), "the compiler ran")
            for args in (["-c", "t.cc", "-o", "t.o"], ["-o", "t.o", "-G", "0", "-c", "t.cc"]):
                with self.subTest(args=args):
                    compiled = run(*args)
                    self.assertEqual(compiled.returncode, 0, compiled.stderr)
                    self.assertEqual(log.read_text().splitlines()[-len(args) :], args)
            linked = run("t.cpp", "-o", "a.out")
            self.assertEqual(linked.returncode, 0, linked.stderr)
            self.assertTrue(log.exists(), "a call without -c runs unchanged")


if __name__ == "__main__":
    unittest.main()
