"""Qualified migration repairs still reject an unreviewed recipe or wrapper edit."""

from __future__ import annotations

import hashlib
import importlib
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

migration = importlib.import_module("tools.migrate.verify_migration")


class TestMigration(unittest.TestCase):
    def test_only_the_known_source_label_move_is_acknowledged(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            old, new = root / "old", root / "new"
            old.mkdir()
            new.mkdir()
            label = 'LABEL org.opencontainers.image.source="https://github.com/maci0/{}"\n'
            (old / "Dockerfile").write_text(label.format("rebrew"))
            (new / "Dockerfile").write_text(label.format("recompile-toolchains"))
            self.assertEqual(migration.diff(old, migration.unmirrored(new, root / "compared")), [])
            (new / "Dockerfile").write_text(label.format("unreviewed"))
            self.assertTrue(migration.diff(old, migration.unmirrored(new, root / "changed")))

    def test_install_steps_after_inline_wrapper_are_compared(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            old, new = Path(temporary) / "old", Path(temporary) / "new"
            old.mkdir()
            new.mkdir()
            recipe = (
                "RUN printf '%s\\n' '#!/bin/sh' 'exec cc' > /usr/local/bin/cc "
                "&& chmod +x /usr/local/bin/cc && touch /opt/before\n"
                'ENTRYPOINT ["/usr/local/bin/cc"]\n'
            )
            (old / "Dockerfile").write_text(recipe)
            (new / "Dockerfile").write_text(recipe)
            self.assertEqual(migration.clause_diff(old, new), [])
            (new / "Dockerfile").write_text(recipe.replace("/opt/before", "/opt/after"))
            self.assertTrue(
                migration.diff(old, new)
                + migration.clause_diff(old, new)
                + migration.wrapper_diff(old, new)
            )

    def test_complete_entrypoint_command_is_compared(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            old, new = Path(temporary) / "old", Path(temporary) / "new"
            old.mkdir()
            new.mkdir()
            recipe = 'ENTRYPOINT ["/usr/local/bin/cc"]\n'
            (old / "Dockerfile").write_text(recipe)
            (new / "Dockerfile").write_text(recipe)
            self.assertEqual(migration.diff(old, new), [])
            for changed in (
                'ENTRYPOINT ["/usr/local/bin/cc", "--unreviewed"]\n',
                'ENTRYPOINT ["/usr/local/bin/other/cc"]\n',
            ):
                with self.subTest(changed=changed):
                    (new / "Dockerfile").write_text(changed)
                    self.assertTrue(migration.diff(old, new))

    def test_printf_configuration_is_compared_as_an_install_step(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            old, new = Path(temporary) / "old", Path(temporary) / "new"
            old.mkdir()
            new.mkdir()
            for quote in ("'", '"'):
                with self.subTest(quote=quote):
                    recipe = f"RUN printf {quote}%s{quote} {quote}before{quote} > /tmp/config\n"
                    (old / "Dockerfile").write_text(recipe)
                    (new / "Dockerfile").write_text(recipe.replace("before", "after"))
                    self.assertTrue(migration.clause_diff(old, new))
                    self.assertEqual(migration.wrapper_text(old), ("", "\n"))

    def test_base_image_and_from_changes_are_reported(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            old, new = Path(temporary) / "old", Path(temporary) / "new"
            old.mkdir()
            new.mkdir()
            recipe = "ARG BASE_IMAGE=rebrew/base:1.0\nFROM ${BASE_IMAGE}\n"
            (old / "Dockerfile").write_text(recipe)
            (new / "Dockerfile").write_text(recipe)
            self.assertEqual(migration.diff(old, new), [])
            for changed in (
                recipe.replace("FROM ${BASE_IMAGE}", "FROM scratch"),
                recipe.replace("base:1.0", "base:unreviewed"),
                recipe.replace("base:1.0", "base:1.0@sha256:" + "a" * 64),
            ):
                with self.subTest(changed=changed):
                    (new / "Dockerfile").write_text(changed)
                    self.assertTrue(migration.diff(old, new))

    def test_complete_environment_values_are_compared(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            old, new = Path(temporary) / "old", Path(temporary) / "new"
            old.mkdir()
            new.mkdir()
            for recipe in (
                'ENV NOTE="same before" OTHER=kept\n',
                "ENV NOTE='same before' OTHER=kept\n",
                "ENV NOTE=same\\ before OTHER=kept\n",
                "ENV note=before OTHER=kept\n",
                "ENV NOTE same before\n",
            ):
                with self.subTest(recipe=recipe):
                    (old / "Dockerfile").write_text(recipe)
                    (new / "Dockerfile").write_text(recipe)
                    self.assertEqual(migration.diff(old, new), [])
                    (new / "Dockerfile").write_text(recipe.replace("before", "after"))
                    self.assertTrue(migration.diff(old, new))
            (new / "Dockerfile").write_text('ENV MESSAGE="OTHER=quoted words" EMPTY= LAST=kept\n')
            self.assertEqual(
                migration.semantics(new)["env"],
                {"MESSAGE": '"OTHER=quoted words"', "EMPTY": "", "LAST": "kept"},
            )

    def test_install_and_inline_wrapper_argument_spacing_is_significant(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            old, new = Path(temporary) / "old", Path(temporary) / "new"
            old.mkdir()
            new.mkdir()
            for recipe in (
                'RUN touch "/tmp/a b"\n',
                (
                    "RUN printf '%s\\n' '#!/bin/sh' 'exec cc \"-DVALUE=a b\" \"$@\"' "
                    "> /usr/local/bin/cc\n"
                ),
            ):
                with self.subTest(recipe=recipe):
                    (old / "Dockerfile").write_text(recipe)
                    (new / "Dockerfile").write_text(recipe.replace("a b", "a  b"))
                    self.assertTrue(
                        migration.clause_diff(old, new) + migration.wrapper_diff(old, new)
                    )

    def test_wrapper_quoted_argument_spacing_is_significant(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            old, new = Path(temporary) / "old", Path(temporary) / "new"
            for directory in (old, new):
                directory.mkdir()
                (directory / "Dockerfile").write_text(
                    'FROM scratch\nCOPY cc.sh /usr/local/bin/cc\nENTRYPOINT ["/usr/local/bin/cc"]\n'
                )
                (directory / "cc.sh").write_text('#!/bin/sh\nexec cc "-DVALUE=a b" "$@"\n')
            self.assertEqual(migration.wrapper_diff(old, new), [])
            (old / "cc.sh").write_text('#!/bin/sh\n#   compiler argv\nexec cc "-DVALUE=a b" "$@"\n')
            (new / "cc.sh").write_text('#!/bin/sh\n# compiler argv\nexec cc "-DVALUE=a b" "$@"\n')
            self.assertEqual(migration.wrapper_diff(old, new), [])
            (new / "cc.sh").write_text('#!/bin/sh\n# compiler argv\nexec cc "-DVALUE=a  b" "$@"\n')
            self.assertTrue(migration.wrapper_diff(old, new))

    def test_archive_ownership_normalization_preserves_other_flags(self) -> None:
        clauses = migration.install_clauses
        self.assertEqual(clauses("RUN tar xzf input --no-same-owner"), clauses("RUN tar xzf input"))
        self.assertNotEqual(
            clauses("RUN tar xzf input --strip-components=1"), clauses("RUN tar xzf input")
        )

    def test_user_and_workdir_changes_are_reported(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            old, new = root / "old", root / "new"
            old.mkdir()
            new.mkdir()
            for instruction, before, after, field in (
                ("USER", "builder", "root", "user"),
                ("WORKDIR", "/work", "/other", "workdir"),
            ):
                with self.subTest(instruction=instruction):
                    (old / "Dockerfile").write_text(f"FROM scratch\n{instruction} {before}\n")
                    (new / "Dockerfile").write_text(f"FROM scratch\n{instruction} {after}\n")
                    self.assertEqual(
                        migration.diff(old, new), [f"{field}: {before!r} -> {after!r}"]
                    )
                    (new / "Dockerfile").write_text("FROM scratch\n")
                    self.assertTrue(migration.diff(old, new))
                    self.assertEqual(migration.diff(old, old), [])

    def test_checksum_changes_are_reported(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            old, new = Path(temporary) / "old", Path(temporary) / "new"
            old.mkdir()
            new.mkdir()
            check = f'RUN echo "{"a" * 64}  /tmp/compiler" | sha256sum -c -\n'
            (old / "Dockerfile").write_text(check)
            for changed in (check.replace("a" * 64, "b" * 64), check.split(" | ")[0], ""):
                with self.subTest(changed=changed):
                    (new / "Dockerfile").write_text(changed)
                    self.assertTrue(migration.clause_diff(old, new))

    def test_checksum_may_move_before_but_not_after_use(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            old, new = Path(temporary) / "old", Path(temporary) / "new"
            old.mkdir()
            new.mkdir()
            check = f'RUN echo "{"a" * 64}  /tmp/compiler" | sha256sum -c -\n'
            extract = "RUN tar xzf /tmp/compiler -C /opt/compiler\n"
            (old / "Dockerfile").write_text("RUN mkdir -p /opt/compiler\n" + check + extract)
            (new / "Dockerfile").write_text(check + "RUN mkdir -p /opt/compiler\n" + extract)
            self.assertEqual(migration.clause_diff(old, new), [])
            for use in (
                extract,
                "RUN apt-get install -y --no-install-recommends /tmp/compiler\n",
                "RUN cp /tmp/compiler /opt/compiler\n",
            ):
                with self.subTest(use=use):
                    (old / "Dockerfile").write_text("RUN mkdir -p /opt/compiler\n" + check + use)
                    (new / "Dockerfile").write_text("RUN mkdir -p /opt/compiler\n" + use + check)
                    self.assertIn(
                        "checksum follows use: /tmp/compiler", migration.clause_diff(old, new)
                    )

    def test_qualified_repair_rejects_later_edits(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            old, new = root / "old" / "tool", root / "new" / "tool"
            for directory, compiler in [(old, "old"), (new, "fixed")]:
                directory.mkdir(parents=True)
                (directory / "Dockerfile").write_text(
                    'FROM scratch\nCOPY cc.sh /usr/local/bin/cc\nENTRYPOINT ["/usr/local/bin/cc"]\n'
                )
                (directory / "cc.sh").write_text(f'#!/bin/sh\nexec {compiler} "$@"\n')
            data = (new / "Dockerfile").read_bytes() + (new / "cc.sh").read_bytes()
            qualified = {"test": hashlib.sha256(data).hexdigest()}
            with (
                patch.object(migration, "REPO", new.parent),
                patch.object(migration, "checkout", return_value=old.parent),
                patch.object(migration, "discard"),
                patch.object(
                    migration.generate, "manifest", return_value={"test": {"host_dir": "tool"}}
                ),
                patch.object(migration, "QUALIFIED_REPAIRS", qualified),
                redirect_stdout(StringIO()),
            ):
                self.assertEqual(migration.main(["--baseline", "test"]), 0)
                acknowledged = (new / "cc.sh").read_text()
                (new / "cc.sh").write_text('#!/bin/sh\nexec unreviewed "$@"\n')
                self.assertEqual(migration.main(["--baseline", "test"]), 1)
                (new / "aaa.sh").write_text(acknowledged)
                self.assertEqual(migration.main(["--baseline", "test"]), 1)

    def test_wrapper_reader_follows_the_final_entrypoint_copy(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for name in ("aaa", "first", "last"):
                (root / f"{name}.sh").write_text(f"#!/bin/sh\nexec {name}\n")
            (root / "Dockerfile").write_text(
                "FROM scratch\nCOPY first.sh /usr/local/bin/cc\n"
                'COPY last.sh /usr/local/bin/cc\nENTRYPOINT ["/usr/local/bin/cc"]\n'
            )
            self.assertEqual(migration.wrapper_text(root), ("last.sh", "#!/bin/sh\nexec last\n"))

    def test_instruction_case_preserves_arguments_and_copy_checks(self) -> None:
        self.assertEqual(
            migration.instructions("from scratch\nrUn echo KeepCase\n"),
            ["FROM scratch", "RUN echo KeepCase"],
        )
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "Dockerfile").write_text("from scratch\ncopy absent.sh /usr/local/bin/cc\n")
            self.assertEqual(migration.copy_sources(root), ["COPY absent.sh has no such file"])

    def test_lowercase_run_and_copy_changes_are_reported(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            old, new = root / "old" / "tool", root / "new" / "tool"
            recipe = (
                'FROM scratch\nCOPY cc.sh /usr/local/bin/cc\nENTRYPOINT ["/usr/local/bin/cc"]\n'
            )
            for directory in (old, new):
                directory.mkdir(parents=True)
                (directory / "Dockerfile").write_text(recipe)
                (directory / "cc.sh").write_text("#!/bin/sh\nexec original\n")
            (new / "zzz.sh").write_text("#!/bin/sh\nexec unreviewed\n")
            with (
                patch.object(migration, "REPO", new.parent),
                patch.object(migration, "checkout", return_value=old.parent),
                patch.object(migration, "discard"),
                patch.object(
                    migration.generate, "manifest", return_value={"test": {"host_dir": "tool"}}
                ),
                redirect_stdout(StringIO()),
            ):
                self.assertEqual(migration.main(["--baseline", "test"]), 0)
                for instruction in (
                    "rUn touch /tmp/unreviewed\n",
                    "cOpY zzz.sh /usr/local/bin/cc\n",
                ):
                    with self.subTest(instruction=instruction):
                        (new / "Dockerfile").write_text(recipe + instruction)
                        self.assertEqual(migration.main(["--baseline", "test"]), 1)

    def test_a_mirror_url_reads_as_its_upstream(self) -> None:
        upstream = "https://upstream.example/cc.tar.gz"
        mirror = "https://github.com/archaic-toolchains/cc/releases/download/2026-11-10/cc.tar.gz"
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            old, new = root / "old" / "tool", root / "new" / "tool"
            for directory, url in [(old, upstream), (new, mirror)]:
                directory.mkdir(parents=True)
                (directory / "Dockerfile").write_text(
                    f'FROM scratch\nRUN curl -fsSL -o /tmp/cc.tar.gz "{url}"\n'
                    'ENTRYPOINT ["/usr/local/bin/cc"]\n'
                )
            with (
                patch.object(migration, "REPO", new.parent),
                patch.object(migration, "checkout", return_value=old.parent),
                patch.object(migration, "discard"),
                patch.object(
                    migration.generate, "manifest", return_value={"test": {"host_dir": "tool"}}
                ),
                redirect_stdout(StringIO()),
            ):
                with patch.object(migration, "MIRRORS", {mirror: upstream}):
                    self.assertEqual(migration.main(["--baseline", "test"]), 0)
                with patch.object(migration, "MIRRORS", {}):
                    self.assertEqual(migration.main(["--baseline", "test"]), 1)

    def test_a_commit_archive_reads_as_the_branch_archive_it_replaced(self) -> None:
        branch = "https://codeload.github.com/o/cc/tar.gz/refs/heads/main"
        commit = "https://codeload.github.com/o/cc/tar.gz/" + "a" * 40
        archive = {"branch": branch, "branch_sha256": "b" * 64, "sha256": "c" * 64}
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            old, new = root / "old" / "tool", root / "new" / "tool"
            for directory, url, sha in [(old, branch, "b" * 64), (new, commit, "c" * 64)]:
                directory.mkdir(parents=True)
                (directory / "Dockerfile").write_text(
                    f'FROM scratch\nRUN curl -fsSL -o /tmp/cc.tar.gz "{url}" '
                    f'&& echo "{sha}  /tmp/cc.tar.gz" | sha256sum -c -\n'
                    'ENTRYPOINT ["/usr/local/bin/cc"]\n'
                )
            with (
                patch.object(migration, "REPO", new.parent),
                patch.object(migration, "checkout", return_value=old.parent),
                patch.object(migration, "discard"),
                patch.object(
                    migration.generate, "manifest", return_value={"test": {"host_dir": "tool"}}
                ),
                patch.object(migration, "MIRRORS", {}),
                redirect_stdout(StringIO()),
            ):
                with patch.object(migration, "COMMIT_ARCHIVES", {commit: archive}):
                    self.assertEqual(migration.main(["--baseline", "test"]), 0)
                # The sha256 alone moved: still a difference.
                moved = {commit: {**archive, "sha256": "d" * 64}}
                with patch.object(migration, "COMMIT_ARCHIVES", moved):
                    self.assertEqual(migration.main(["--baseline", "test"]), 1)
                with patch.object(migration, "COMMIT_ARCHIVES", {}):
                    self.assertEqual(migration.main(["--baseline", "test"]), 1)
