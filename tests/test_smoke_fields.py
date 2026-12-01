"""tests/manifest_field.sh reads sources.json line by line for tests/smoke.sh.

A wrong read sends smoke to the wrong image tag (`host_dir`), the wrong
invocation (`arg_style`) or the wrong seccomp choice (`runner`), so every
profile's value is compared with a JSON parse of the same file.
"""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

_REPO = Path(__file__).resolve().parents[1]
_SCRIPT = _REPO / "tests" / "manifest_field.sh"
#: A wedged awk must fail the test, not hang it.
_TIMEOUT_SECONDS = 30


def _field(profile: str, key: str) -> str:
    done = subprocess.run(  # noqa: S603 - fixed script, arguments from sources.json
        ["sh", str(_SCRIPT), profile, key],  # noqa: S607 - sh from PATH, as make runs it
        capture_output=True,
        text=True,
        check=True,
        timeout=_TIMEOUT_SECONDS,
    )
    return done.stdout.removesuffix("\n")


def _runner(entry: dict[str, object]) -> str:
    recipe = entry.get("recipe")
    if not isinstance(recipe, dict):
        return ""
    env = recipe.get("env")
    selected = env.get("REBREW_RUNNER") if isinstance(env, dict) else None
    return str(selected or recipe.get("runner", ""))


class TestManifestField(unittest.TestCase):
    def test_every_profile_reads_as_the_json_parse(self) -> None:
        manifest = json.loads((_REPO / "sources.json").read_text(encoding="utf-8"))
        for profile, entry in manifest.items():
            with self.subTest(profile=profile):
                self.assertEqual(_field(profile, "host_dir"), entry["host_dir"])
                self.assertEqual(_field(profile, "arg_style"), entry.get("arg_style", ""))
                self.assertEqual(_field(profile, "runner"), _runner(entry))
                self.assertEqual(_field(profile, "log"), entry["recipe"]["wrapper"].get("log", ""))

    def test_the_recipe_env_selects_the_runner(self) -> None:
        # psyq-4.0's recipe sets REBREW_RUNNER=wibo; psyq-4.6 runs the default wine.
        self.assertEqual(_field("psyq-4.0", "runner"), "wibo")
        self.assertEqual(_field("psyq-4.6", "runner"), "wine")

    def test_an_unknown_profile_or_field_reads_empty(self) -> None:
        self.assertEqual(_field("not-a-profile", "host_dir"), "")
        self.assertEqual(_field("msvc-6.0", "not-a-field"), "")
        # A field of a later entry is not read into an earlier one.
        self.assertEqual(_field("msvc-6.0", "withdrawn"), "")


class TestSmoke(unittest.TestCase):
    def run_smoke(
        self, profile: str, *, fault: str = "", built: bool = False, passes: bool = False
    ) -> tuple[str, list[str]]:
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            docker = work / "docker"
            docker.write_text(
                """#!/bin/sh
printf '%s\n' "$*" >> "$DOCKER_LOG"
[ "$1" = run ] || exit 0
while [ "$#" -gt 0 ]; do
    case "$1" in
        --entrypoint) exit 124 ;;
        -v)
            mount="${2%:/work}"
            case "$*" in
                *' /c t.c') artifact=t.obj ;;
                *) artifact=t.o ;;
            esac
            case "$mount" in
                */hung)
                    printf '%s\n' 'smoke: compiler wait fixture' 'REBREW_RUNNER_TIMEOUT' >&2
                    case "$SMOKE_FAULT" in
                        timeout-status) exit 1 ;;
                        timeout-artifact) touch "$mount/$artifact" ;;
                    esac
                    exit 124 ;;
                */fatal-spin)
                    [ "$SMOKE_FAULT" = fatal-status ] && exit 124
                    exit 2 ;;
            esac
            if grep -q '^#' "$mount/t.c"; then
                case "$SMOKE_FAULT" in
                    cpp-accepted) printf 'fixture\n' > "$mount/$artifact"; exit 0 ;;
                    error-accepted)
                        if grep -q '^#error' "$mount/t.c"; then
                            printf 'fixture\n' > "$mount/$artifact"
                            exit 0
                        fi ;;
                    cpp-leaked) touch "$mount/$artifact" ;;
                esac
                exit 1
            fi
            if grep -Fq '(x + )' "$mount/t.c"; then
                case "$SMOKE_FAULT" in
                    accepted) exit 0 ;;
                    leaked) touch "$mount/$artifact" ;;
                    unavailable) exit 127 ;;
                esac
                exit 1
            fi
            printf 'fixture\n' > "$mount/$artifact"
            if [ "$SMOKE_FAULT" = extra ]; then
                touch "$mount/extra.o"
            fi
            exit ;;
    esac
    shift
done
"""
            )
            magic = work / "file"
            magic.write_text("#!/bin/sh\necho COFF\n")
            docker.chmod(0o755)
            magic.chmod(0o755)
            log = work / "docker.log"
            result = subprocess.run(  # noqa: S603 - real smoke command with fixture Docker
                ["sh", "tests/smoke.sh", profile],  # noqa: S607
                cwd=_REPO,
                env=dict(
                    os.environ,
                    PATH=f"{work}:{os.environ['PATH']}",
                    PREFIX="fixture",
                    DOCKER_LOG=str(log),
                    REBREW_SMOKE_BUILT=str(int(built)),
                    SMOKE_FAULT=fault,
                ),
                capture_output=True,
                text=True,
                check=False,
                timeout=_TIMEOUT_SECONDS,
            )
            output = result.stdout + result.stderr
            self.assertEqual(result.returncode, int(bool(fault) and not passes), output)
            return output, log.read_text().splitlines() if log.exists() else []

    def test_smoke_runs_and_probes_the_tag_it_builds(self) -> None:
        _, calls = self.run_smoke("msvc-6.0-sp6")
        tag = "fixture/msvc:6.0-sp6-win32"
        self.assertTrue(any(f"-t {tag} " in call for call in calls), calls)
        self.assertEqual(len([call for call in calls if call.startswith("run ")]), 6, calls)
        for call in calls:
            if call.startswith("run "):
                self.assertIn(f" {tag} ", call)

    def test_prebuilt_smoke_does_not_rebuild_or_pull(self) -> None:
        _, calls = self.run_smoke("ido-4.1", built=True)
        self.assertEqual(len(calls), 4, calls)
        for call in calls:
            self.assertTrue(call.startswith("run "), call)
            self.assertIn("--pull=never", call)

    def test_smoke_requires_a_fast_2_after_a_fatal_error_spin(self) -> None:
        output, _ = self.run_smoke("msvc-8.0", built=True)
        self.assertIn("compiler spinning after a fatal error stopped with 2", output)
        output, _ = self.run_smoke("msvc-8.0", fault="fatal-status", built=True)
        self.assertIn("msvc-8.0: compiler spinning after a fatal error exited 124", output)

    def test_smoke_rejects_incorrect_watchdog_status_or_output(self) -> None:
        for fault, status in (("timeout-status", 1), ("timeout-artifact", 124)):
            with self.subTest(fault=fault):
                output, _ = self.run_smoke("msvc-6.0-sp6", fault=fault, built=True)
                self.assertIn(f"msvc-6.0-sp6: hung compiler exited {status}", output)

    def test_smoke_rejects_incorrect_exit_or_output(self) -> None:
        for fault, expected in (
            ("accepted", "invalid source exited 0"),
            ("leaked", "invalid source exited 1"),
            ("unavailable", "invalid source exited 127"),
            ("extra", "expected exactly t.o"),
        ):
            with self.subTest(fault=fault):
                output, _ = self.run_smoke("ido-4.1", fault=fault, built=True)
                self.assertIn(expected, output)

    def test_smoke_rejects_lost_preprocessor_status(self) -> None:
        for profile in ("gcc-2.8.1-sn", "ido-4.1"):
            for fault, expected in (
                ("cpp-accepted", "failed #error preprocessing exited 0"),
                ("cpp-leaked", "failed #error preprocessing exited 1, outputs ["),
                ("error-accepted", "failed #error preprocessing exited 0"),
            ):
                with self.subTest(profile=profile, fault=fault):
                    output, _ = self.run_smoke(profile, fault=fault, built=True)
                    self.assertIn(expected, output)

    def test_listed_compiler_that_warns_on_error_still_needs_the_include(self) -> None:
        _, calls = self.run_smoke("ido-7.1", fault="error-accepted", built=True, passes=True)
        self.assertEqual(len(calls), 3, calls)
        output, _ = self.run_smoke("ido-7.1", fault="cpp-accepted", built=True)
        self.assertIn("failed #include preprocessing exited 0", output)

    def test_explicit_dosemu_profile_requires_kvm(self) -> None:
        output, calls = self.run_smoke("psyq-3.3")
        if Path("/dev/kvm").exists():
            runs = [call for call in calls if call.startswith("run ")]
            self.assertEqual(len(runs), 4, calls)
            for run in runs:
                self.assertIn(" --device /dev/kvm ", run)
        else:
            self.assertIn("skipping psyq-3.3: no /dev/kvm", output)
            self.assertEqual(calls, [])


if __name__ == "__main__":
    unittest.main()
