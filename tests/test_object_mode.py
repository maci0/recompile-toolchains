"""The ELF adapter preserves raw calls and publishes only successful outputs."""

from __future__ import annotations

import copy
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

import generate


class TestObjectMode(unittest.TestCase):
    def test_psyq_preprocesses_with_caller_flags(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            tools = {
                "wibo": '#!/bin/sh\nexec "$@"\n',
                "unix2dos": "#!/bin/sh\ncat\n",
                "CC1PSX.EXE": "#!/bin/sh\ncat > out.s\n",
                "ASPSX.EXE": "#!/bin/sh\ncp out.s out.bj\n",
                "psyq-obj-parser": '#!/bin/sh\ncp -- "$1" "$3"\n',
            }
            for name, script in tools.items():
                tool = work / name
                tool.write_text(script)
                tool.chmod(0o755)
            profile = "psyq-4.0"
            body = generate.render_wrapper(profile, generate.manifest()[profile])
            body = body.replace(
                "/usr/local/lib/rebrew/wrapper-common.sh",
                str(generate.REPO / "base/wrapper-common.sh"),
            )
            wrapper = work / "cc"
            wrapper.write_text(body)
            wrapper.chmod(0o755)
            (work / "headers with spaces").mkdir()
            (work / "headers with spaces" / "values.h").write_text("#define VALUE 2\n")
            (work / "input.c").write_text(
                "#if SELECTED\n#include <values.h>\nint selected = VALUE;\n"
                "#else\nint fallback;\n#endif\n"
            )
            env = dict(
                os.environ,
                PATH=f"{work}:{os.environ['PATH']}",
                PSYQ_ROOT=str(work),
                REBREW_RUNNER="wibo",
                REBREW_RUNNER_TIMEOUT="1",
            )
            env.pop("SOURCE_DATE_EPOCH", None)

            def run(*flags: str) -> subprocess.CompletedProcess[str]:
                return subprocess.run(  # noqa: S603 (generated wrapper, stub SDK)
                    [str(wrapper), *flags, "-c", "input.c", "-o", "output.o"],
                    cwd=work,
                    env=env,
                    capture_output=True,
                    text=True,
                    timeout=10,
                    check=False,
                )

            output = work / "output.o"
            with self.subTest("macro and relative include path"):
                result = run("-D", "SELECTED=1", "-I", "headers with spaces")
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(output.read_text(), "int selected = 2;\n")
            with self.subTest("missing header preserves previous output"):
                output.write_text("previous output\n")
                (work / "input.c").write_text('#include "missing.h"\n')
                result = run()
                self.assertNotEqual(result.returncode, 0, result.stderr)
                self.assertEqual(output.read_text(), "previous output\n")
            with self.subTest("compiler timeout preserves status and output"):
                (work / "input.c").write_text("int fixture;\n")
                (work / "CC1PSX.EXE").write_text("#!/bin/sh\nexec sleep 10\n")
                result = run()
                self.assertEqual(result.returncode, 124, result.stderr)
                self.assertIn("REBREW_RUNNER_TIMEOUT", result.stderr)
                self.assertEqual(output.read_text(), "previous output\n")

    def test_raw_compile_and_failed_publish(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            compiler = work / "compiler"
            compiler.write_text(
                '#!/bin/sh\nprintf "%s\\n" "$@" > "$CC_LOG"\n'
                '[ "${CC_FAIL:-0}" = 0 ] || exit 7\n'
                'while [ "$#" -gt 0 ]; do\n'
                '  if [ "$1" = -o ]; then printf "assembly\\n" > "$2"; exit; fi\n'
                "  shift\ndone\n"
            )
            compiler.chmod(0o755)
            assembler = work / "arm-none-eabi-as"
            assembler.write_text(
                '#!/bin/sh\nwhile [ "$#" -gt 0 ]; do\n'
                '  if [ "$1" = -o ]; then printf "ELF object\\n" > "$2"; exit; fi\n'
                "  shift\ndone\n"
            )
            assembler.chmod(0o755)
            entry = copy.deepcopy(generate.manifest()["agbcc"])
            rec = generate.recipe(entry)
            rec["binary"] = str(compiler)
            wrapper = work / "cc"
            body = generate.render_wrapper("agbcc", entry)
            common = generate.REPO / "base/wrapper-common.sh"
            body = body.replace("/usr/local/lib/rebrew/wrapper-common.sh", str(common))
            wrapper.write_text(body)
            wrapper.chmod(0o755)
            source = work / "source with spaces.c"
            source.write_text('#include "offset.h"\nint add(int a,int b){return a+b+OFFSET;}\n')
            headers = work / "headers"
            headers.mkdir()
            (headers / "offset.h").write_text("#define OFFSET 2\n")
            output = work / "output with spaces.o"
            log = work / "args"
            env = dict(os.environ, PATH=f"{work}:{os.environ['PATH']}", CC_LOG=str(log))

            def run(*args: str, fail: bool = False) -> subprocess.CompletedProcess[str]:
                return subprocess.run(  # noqa: S603 (generated wrapper in isolated test directory)
                    [str(wrapper), *args],
                    cwd=work,
                    env=env | {"CC_FAIL": str(int(fail))},
                    capture_output=True,
                    text=True,
                    timeout=10,
                    check=False,
                )

            raw = run(str(source), "-o", str(output))
            self.assertEqual(raw.returncode, 0, raw.stderr)
            self.assertEqual(output.read_bytes(), b"assembly\n")
            self.assertEqual(log.read_text().splitlines(), [str(source), "-o", str(output)])
            compiled = run("-c", "-Iheaders", str(source), "-o", str(output))
            self.assertEqual(compiled.returncode, 0, compiled.stderr)
            self.assertEqual(output.read_bytes(), b"ELF object\n")
            failed = run("-c", "-Iheaders", str(source), "-o", str(output), fail=True)
            self.assertEqual(failed.returncode, 7)
            self.assertEqual(output.read_bytes(), b"ELF object\n")
            before = source.read_bytes()
            self.assertNotEqual(
                run("-c", "-Iheaders", str(source), "-o", str(source)).returncode, 0
            )
            self.assertEqual(source.read_bytes(), before)
            self.assertNotEqual(run("-c", str(source), "-o").returncode, 0)
            self.assertEqual(list(work.glob("*.tmp.*")), [])
            output_directory = work / "objects"
            output_directory.mkdir()
            link = work / "objects-link"
            link.symlink_to(output_directory, target_is_directory=True)
            for destination in (output_directory, link):
                with self.subTest(destination=destination.name):
                    result = run("-c", "-Iheaders", str(source), "-o", str(destination))
                    self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
                    self.assertEqual(list(output_directory.iterdir()), [])

    def test_staged_object_leaves_only_the_object(self) -> None:
        # SDCC and GBDK's lcc write .asm, .lst and .sym beside the -o object, and
        # SDCC's STM8 port writes the object as .rel whatever -o's extension is.
        compiler_script = (
            '#!/bin/sh\nprintf "%s\\n" "$@" > "$CC_LOG"\nout=""\n'
            'while [ "$#" -gt 0 ]; do\n'
            '  if [ "$1" = -o ]; then out="$2"; shift; fi\n'
            "  shift\ndone\n"
            '[ -n "$out" ] || out=linked.ihx\n'
            'for side in asm lst sym; do printf "%s\\n" "$side" > "${out%.*}.$side"; done\n'
            '[ "${CC_FAIL:-0}" = 0 ] || exit 1\n'
            'printf "object\\n" > "${out%.*}$OBJ_EXT"\n'
        )
        for profile, extension, argv in (
            ("sdcc-4.6.0-z80", ".rel", ["-mz80"]),
            ("gbdk-4.5.0-sm83", ".o", []),
        ):
            with self.subTest(profile=profile):
                self._check_staged(compiler_script, profile, extension, argv)

    def _check_staged(
        self, compiler_script: str, profile: str, extension: str, argv: list[str]
    ) -> None:
        with tempfile.TemporaryDirectory() as directory:
            tools = Path(directory) / "tools"
            work = Path(directory) / "work"
            tools.mkdir()
            work.mkdir()
            compiler = tools / "compiler"
            compiler.write_text(compiler_script)
            compiler.chmod(0o755)
            entry = copy.deepcopy(generate.manifest()[profile])
            generate.recipe(entry)["binary"] = str(compiler)
            body = generate.render_wrapper(profile, entry).replace(
                "/usr/local/lib/rebrew/wrapper-common.sh",
                str(generate.REPO / "base/wrapper-common.sh"),
            )
            wrapper = tools / "cc"
            wrapper.write_text(body)
            wrapper.chmod(0o755)
            (work / "t.c").write_text("int f(int x) { return x + 1; }\n")
            log = tools / "args"

            def run(*args: str, fail: bool = False) -> subprocess.CompletedProcess[str]:
                return subprocess.run(  # noqa: S603 (generated wrapper, stub compiler)
                    [str(wrapper), *args],
                    cwd=work,
                    env=dict(
                        os.environ, CC_LOG=str(log), CC_FAIL=str(int(fail)), OBJ_EXT=extension
                    ),
                    capture_output=True,
                    text=True,
                    timeout=10,
                    check=False,
                )

            def names() -> list[str]:
                return sorted(path.name for path in work.iterdir())

            compiled = run("-c", "t.c", "-o", "t.obj")
            self.assertEqual(compiled.returncode, 0, compiled.stderr)
            self.assertEqual(names(), ["t.c", "t.obj"])
            self.assertEqual((work / "t.obj").read_text(), "object\n")
            (work / "t.obj").unlink()
            defaulted = run("-c", "t.c")
            self.assertEqual(defaulted.returncode, 0, defaulted.stderr)
            self.assertEqual(names(), sorted(["t.c", "t" + extension]))
            (work / ("t" + extension)).write_text("previous\n")
            failed = run("-c", "t.c", "-o", "t" + extension, fail=True)
            self.assertEqual(failed.returncode, 1, failed.stderr)
            self.assertEqual(names(), sorted(["t.c", "t" + extension]))
            self.assertEqual((work / ("t" + extension)).read_text(), "previous\n")
            self.assertNotEqual(run("-c", "t.c", "-o", "t.c").returncode, 0)
            self.assertEqual((work / "t.c").read_text(), "int f(int x) { return x + 1; }\n")
            (work / "objects").mkdir()
            self.assertNotEqual(run("-c", "t.c", "-o", "objects").returncode, 0)
            self.assertEqual(list((work / "objects").iterdir()), [])
            (work / "objects").rmdir()
            self.assertNotEqual(run("-c", "t.c", "-o").returncode, 0)
            self.assertEqual(names(), sorted(["t.c", "t" + extension]))
            linked = run("t.c", "--out-fmt-ihx")
            self.assertEqual(linked.returncode, 0, linked.stderr)
            self.assertEqual(log.read_text().splitlines(), [*argv, "t.c", "--out-fmt-ihx"])

    def test_daze_refuses_directory_outputs(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            tools = {
                "daze": (
                    '#!/bin/sh\nwhile [ "$#" -gt 0 ]; do\n'
                    '  if [ "$1" = -o ]; then printf "stage\\n" > "${2#D:/}"; exit; fi\n'
                    "  shift\ndone\nexit 2\n"
                ),
                "unix2dos": '#!/bin/sh\ncp -- "$3" "$4"\n',
                "convert": '#!/bin/sh\ncp -- "$1" "$3"\n',
            }
            for name, script in tools.items():
                tool = work / name
                tool.write_text(script)
                tool.chmod(0o755)
            profile = "psyq-3.3-daze-0.3.0"
            entry = generate.manifest()[profile]
            body = generate.render_wrapper(profile, entry)
            body = body.replace(
                "/usr/local/lib/rebrew/wrapper-common.sh",
                str(generate.REPO / "base/wrapper-common.sh"),
            )
            body = body.replace("/usr/local/bin/daze", str(work / "daze"))
            body = body.replace(
                f"/opt/{generate.install_root(entry)}/psyq-obj-parser", str(work / "convert")
            )
            wrapper = work / "cc"
            wrapper.write_text(body)
            wrapper.chmod(0o755)
            source = work / "input.c"
            source.write_text("int x;\n")
            output_directory = work / "objects"
            output_directory.mkdir()
            link = work / "objects-link"
            link.symlink_to(output_directory, target_is_directory=True)
            for destination in (work / "result.o", output_directory, link):
                with self.subTest(destination=destination.name):
                    result = subprocess.run(  # noqa: S603 (generated wrapper, stub tools)
                        [str(wrapper), "-c", str(source), "-o", str(destination)],
                        cwd=work,
                        env=dict(os.environ, PATH=f"{work}:{os.environ['PATH']}"),
                        capture_output=True,
                        text=True,
                        timeout=10,
                        check=False,
                    )
                    if destination.name == "result.o":
                        self.assertEqual(result.returncode, 0, result.stderr)
                        self.assertEqual(destination.read_bytes(), b"stage\n")
                    else:
                        self.assertNotEqual(result.returncode, 0, result.stderr)
                        self.assertEqual(list(output_directory.iterdir()), [])
            self.assertEqual(list(work.glob("*.tmp.*")), [])


if __name__ == "__main__":
    unittest.main()
