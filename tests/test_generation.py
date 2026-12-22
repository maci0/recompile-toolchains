"""Every image is rendered from the manifest, and the exceptions are declared.

``generate.py`` renders each toolchain's Dockerfile — and its wrapper, unless
that wrapper is declared hand-written — from ``sources.json``.  These tests are
the gate that keeps the two in step: a hand-edited Dockerfile fails here
instead of drifting until the next rebuild produces a different image than the
one in the tree, and a wrapper that generation cannot express yet has to say so
in the manifest with a reason, so the exception list cannot grow quietly.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path
from typing import cast

import generate  # repo root is on sys.path under `python -m unittest discover`

_REPO = Path(__file__).resolve().parents[1]

#: The wrappers that are still hand-written, each declaring a reason in the
#: manifest (``wrapper.shape == "handwritten"``).  This list is the point: a
#: new exception is a deliberate edit here, in the same change that adds it,
#: and the reasons behind the clusters are the queue of shapes still to
#: implement (DOSBox harness, dosemu2 pipeline, compiler pipeline, per-family
#: argv normalisation).  The three msvc entries that used `export NAME=value`
#: on one line were the first to leave this list, once the classifier learned
#: that spelling.
_HANDWRITTEN = (
    "delphi-1.0",
    "gcc-2.7.2-snew",
    "gcc-2.8.1-snew-cxx",
    "icc-5.0.1-010525z",
    "ido-4.1",
    "saturn-cygnus-2.7-96Q3",
    "saturn-cygnus-2.7-96Q3-native",
    "saturn-cygnus-2.7-96Q3-native64",
    "shc-5.0r32-sh2",
)

_REQUIRED_RECIPE_KEYS = ("base", "fetch", "steps", "root", "entrypoint", "wrapper")


class TestGeneration(unittest.TestCase):
    def test_oci_source_names_this_repository(self) -> None:
        source = 'org.opencontainers.image.source="https://github.com/maci0/recompile-toolchains"'
        for path, text in generate.render_all(generate.manifest()).items():
            if path.name == "Dockerfile":
                self.assertIn(source, text, str(path))
        for base in generate.BASES:
            self.assertIn(source, (_REPO / base / "Dockerfile").read_text())

    def test_generated_files_are_current(self) -> None:
        """A Dockerfile or wrapper that differs from its rendering is stale."""
        rendered = generate.render_all(generate.manifest())
        stale = sorted(
            str(path.relative_to(_REPO))
            for path, text in rendered.items()
            if not path.exists() or path.read_text(encoding="utf-8") != text
        )
        self.assertEqual(stale, [], "run `make generate` to re-render these")

    def test_patches_are_shipped_and_applied(self) -> None:
        """Each image directory gets a copy of the patches its recipe applies."""
        rendered = generate.render_all(generate.manifest())
        used: set[str] = set()
        for profile, entry in generate.manifest().items():
            host = _REPO / str(entry["host_dir"])
            for name in generate.patch_names(entry):
                used.add(name)
                self.assertEqual(rendered[host / name], (_REPO / "patches" / name).read_text())
                dockerfile = rendered[host / "Dockerfile"]
                self.assertIn(f"COPY {name} /tmp/", dockerfile, profile)
                self.assertIn(f"--fuzz=0 < /tmp/{name}", dockerfile, profile)
        self.assertEqual(sorted(used), sorted(p.name for p in (_REPO / "patches").iterdir()))

    def test_tar_extraction_does_not_preserve_publisher_user_ids(self) -> None:
        for path, text in generate.render_all(generate.manifest()).items():
            if path.name == "Dockerfile":
                for line in text.splitlines():
                    if re.search(r"(?<![\w./-])tar\s", line):
                        self.assertIn(" --no-same-owner", line, str(path))
        for line in (_REPO / "base" / "Dockerfile").read_text().splitlines():
            if "tar -x" in line:
                self.assertIn(" --no-same-owner", line)

    def test_papermario_keeps_helpers_and_deterministic_pipe(self) -> None:
        entry = generate.manifest()["gcc-2.8.1-pm"]
        wrapper = generate.render_wrapper("gcc-2.8.1-pm", entry)
        self.assertIn("-B /opt/gcc-2.8.1-pm/ -pipe", wrapper)

    def test_https_fetch_transport_keeps_hash_verification(self) -> None:
        import copy

        entry = copy.deepcopy(generate.manifest()["devkitarm-16.1.0-1"])
        dockerfile = generate.render_dockerfile("devkitarm-16.1.0-1", entry)
        self.assertIn("urllib.request.urlopen", dockerfile)
        self.assertIn(str(entry["sha256"]), dockerfile)
        self.assertIn("sha256sum -c -", dockerfile)
        fetches = cast("list[dict[str, object]]", generate.recipe(entry)["fetch"])
        fetches[0]["transport"] = "unknown"
        with self.assertRaises(ValueError):
            generate.render_dockerfile("devkitarm-16.1.0-1", entry)

    def test_handwritten_wrappers_are_the_declared_ones(self) -> None:
        entries = generate.manifest()
        declared = {p for p, e in entries.items() if generate.handwritten_wrapper(e)}
        self.assertEqual(sorted(declared), list(_HANDWRITTEN))
        for profile in declared:
            why = generate.handwritten_wrapper(entries[profile])
            self.assertTrue(why and why != "no reason given", f"{profile}: no reason given")

    def test_generated_wrappers_are_marked_and_handwritten_ones_are_not(self) -> None:
        for profile, entry in generate.manifest().items():
            wrapper = _REPO / str(entry["host_dir"]) / generate.wrapper_filename(entry)
            text = wrapper.read_text(encoding="utf-8")
            if generate.handwritten_wrapper(entry):
                self.assertNotIn(generate.MARKER, text, f"{profile}: generated but declared")
            else:
                self.assertIn(generate.MARKER, text, f"{profile}: not generated, not declared")

    def test_no_orphaned_wrapper_files(self) -> None:
        """A wrapper file the recipe does not name is dead weight from the
        migration: it is not COPYed, so nothing keeps it in step."""
        for profile, entry in generate.manifest().items():
            directory = _REPO / str(entry["host_dir"])
            wanted = generate.wrapper_filename(entry)
            # every script in the directory is the entrypoint wrapper: the
            # names are not uniform (two DOSBox images ship `tc20-run.sh`)
            present = sorted(f.name for f in directory.glob("*.sh"))
            self.assertEqual(present, [wanted], f"{profile}: orphaned wrapper file")

    def test_no_comment_inside_a_continued_instruction(self) -> None:
        r"""A comment line in the middle of a `RUN … \` continuation is not a
        comment: Docker joins the lines first, so everything after the `#` on
        that command is lost — which is how the `cp` of MSPDB60.DLL, needed by
        the MSVC 6.0 wrappers, silently left three images."""
        for profile, entry in generate.manifest().items():
            lines = (_REPO / str(entry["host_dir"]) / "Dockerfile").read_text().splitlines()
            continued = False
            for number, line in enumerate(lines, start=1):
                if continued:
                    self.assertFalse(
                        line.lstrip().startswith("#"),
                        f"{profile}: comment inside a continued instruction at line {number}",
                    )
                continued = line.rstrip().endswith("\\")

    def test_every_profile_has_a_complete_recipe(self) -> None:
        for profile, entry in generate.manifest().items():
            recipe = generate.recipe(entry)
            for key in _REQUIRED_RECIPE_KEYS:
                self.assertIn(key, recipe, f"{profile}: recipe is missing {key}")
            self.assertTrue(recipe["base"] in generate.BASES, f"{profile}: unknown base")


if __name__ == "__main__":
    unittest.main()
