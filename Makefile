# Static analysis and behavioral tests for this repo.  The analyzers read
# their settings from .shellcheckrc and pyproject.toml; `make lint` is the
# one entry point that must stay green before any push, `make test` pins the
# wrapper-common.sh runner/watchdog contract with stub runners and the
# generated toolchain catalog against the manifest.
#
# `make docs` regenerates docs/TOOLCHAINS.md, toolchains.json and
# toolchains.json.sha256 from sources.json + the Dockerfiles; `make test`
# fails when a committed copy is stale.
# Every .sh in the repo, tracked or not: a freshly added wrapper must be
# linted before it is committed, not after (git ls-files alone would skip it).
# --others --exclude-standard keeps the .gitignore'd trees out.
SHELL_SCRIPTS := $(shell git ls-files --cached --others --exclude-standard '*.sh')

.PHONY: lint test docs generate verify smoke pins images
lint:
	uv lock --check
	shellcheck $(SHELL_SCRIPTS)
	ruff check .
	ruff format --check .
	uv run --locked --group lint ty check

test:
	sh tests/run-wrapper-tests.sh
	uv run python -m unittest discover -s tests -p 'test_*.py'

docs:
	uv run python catalog.py
	uv run python toolchains.py

# Re-render every Dockerfile and wrapper from sources.json.  `make test` fails
# when the committed files differ from their rendering, so a hand edit to a
# generated file is caught rather than silently overwritten later.
generate:
	uv run python generate.py

# The migration's contract, re-checked: every image rendered from sources.json
# still does what the hand-written file it replaced did.  Two independent
# comparisons (classified semantics, and raw install clauses) against the last
# revision that held the hand-written files.  Slow (~30s) because it checks out
# that revision, so it is its own target rather than part of `make test`.
verify:
	uv run python tools/migrate/verify_migration.py --baseline 07a7268

# Docker-requiring check: builds one image per runtime class and compiles with
# it (see tests/smoke.sh).  Not part of `test` — it needs network for the first
# build of each image, and /dev/kvm for the dosemu2 family.
smoke:
	sh tests/smoke.sh

# Network check: every pinned download URL must still resolve (see
# tests/check_pins.py).  Scheduled in CI rather than run per-push, so a
# transient upstream outage cannot block a change.
pins:
	uv run python tests/check_pins.py

# Built-image check: every image the local engine holds (or, with
# REGISTRY=<url>, the registry) was built from its catalogue pin, and no two
# versions share one compiler (see tests/check_images.py).  Needs the images,
# so it is run before publishing rather than per push.
images:
	uv run python tests/check_images.py $(if $(REGISTRY),--registry $(REGISTRY))
