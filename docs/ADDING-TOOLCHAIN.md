# Adding a toolchain

A toolchain is three things: a directory, a Dockerfile, and a manifest entry.
Nothing else; no compiler binaries live in this repo, every image downloads
its own sha256-verified source at build time.

```
<family>/<version>-<platform>/Dockerfile      the image recipe + entrypoint wrapper
sources.json                                  the pin, aliases and consumer fields
toolchains.json                               generated machine-readable catalog (make docs)
toolchains.json.sha256                        its sha256 for consumers (make docs)
docs/TOOLCHAINS.md                            generated human catalog (make docs)
```

`toolchains.json` is the release artifact two repositories read instead of
keeping a copy of `sources.json`:

- **rebrew** vendors it byte for byte, pinned by sha256
  (`src/rebrew/compiler/toolchain_data.py`), and reads each row's `id`,
  `image.tag` and `source` (`url`, `sha256`, `commit`); its tests hold its
  own registry's image tag, `withdrawn` and `bits` to the rows.
- **recompile** reads it from the checkout of this repository it runs with
  (`recompile/execution.py`): `schema_version`, `count` and each row's `id`
  and `image.tag`.

A change to one of those members needs a change in the reader that takes it.
No other repository reads the file (searched 2026-11-23: the backend and
compiler-detector do not). A row's `runtime` is the runner that executes a compile in the image as
built, by default: the recipe's `runner`, which must equal the `REBREW_RUNNER`
its `env` sets, if it sets one (`make test` holds the published `runtime`, the
recipe and the wrapper to one runner). The file also carries `flags_style`,
`arg_style`, `obj_ext` and `tool_root`
from the manifest beside the target and runtime class, which no reader takes
from it yet (rebrew's registry repeats them by hand), so every image must
still declare the consumer fields. A row that carries `withdrawn` is not to
be offered or run: its compiler is not what its id says.

Read [TOOLCHAINS.md](TOOLCHAINS.md) for what already exists, and the
[README](../README.md) for how consumers run the images.

## 1. Find the source and pin it

Prefer, in order:

1. **An already-pinned bundle.** Several families share one artifact
   (`files.decomp.dev/compilers_20251015.zip` carries all GameCube/Wii
   MWCC, ProDG and Xbox 360 MSVC trees; `mwccarm.zip` and `armcc.zip` carry
   whole version lines). Adding a version then costs one Dockerfile and no
   new hash.
2. **[decompme/compilers](https://github.com/decompme/compilers)**:
   `values.yaml` lists every preserved console compiler with its download
   URLs, and `platforms/<platform>/<id>/Dockerfile` shows the **exact
   subtree** each id maps to. Copy that mapping into the recipe's unpack step
   verbatim; do not guess it from the id (the ids use internal build numbers,
   the archives use marketing versions: `mwcc_20_87` is `mwccarm/1.2/sp4`).
3. **The vendor/community release asset** (GCC tarballs, LLVM prebuilts,
   `archaic-toolchains` repos, …).

**Know the traps in the big preservation repos.**  `decompals/IDO` is a ~1.5 GB
media archive of IRIX IDO installs, not a per-toolchain source: the IRIX trees
we actually pin come as individual tarballs from `LLONSIT/qemu-irix-helpers`
(`ido5.2.tar.xz`, `ido5.3_c++.tar.xz`, `ido6.0.tar.xz`, `ssb_ido5.3.tar`, …).
That archive was inventoried (38,464 entries) so nobody has to download it
again: its IDO 5.3 tree is byte-identical to what we ship (`driver`
`e197752a2c21`), its IRIX4 content is the already-documented 4.1.1 subtree, and
**no Pascal front end exists anywhere in it** (`pc`/`pascal` appear in no path
or product manifest), so it cannot unblock `ido5.3Pascal`/`ido7.1Pascal`.  The
only trees in it that we do not already ship are **IDO 5.1** (*Ansi C 3.17* +
*Development System 5.1*) and the **C++ Translator 4.0** cfront, both would
need the whole 1.5 GB archive as their pin, and neither backs a community id, so
they are deliberately unshipped.
`qemu-irix-helpers` also publishes near-duplicate containers of the same tree:
`ido6.0.tar.gz` is `ido6.0.tar.xz` minus the bundled emulator (207 shared files,
all byte-identical), so diff the file lists before picking one.

**Sweep the upstream release's asset list against our pins.**  A catalogued
id list is not the whole story: `decompme/compilers`' release holds assets the
catalogue never references.  Diffing `.../releases/expanded_assets/compilers`
against every URL in `sources.json` surfaced 22 unclaimed names, of which one
was a new toolchain (**Microsoft C 6.0**, now `msc/6.0-msdos`) and the rest
were alternate packagings of compilers we already ship.

Before adding a candidate, **check it against what we already ship**: hash the
compiler binary.  Preservation archives are often the same build under another
name: `bitch-code/Turbo-C-` is byte-identical to our `borland/3.1-win16`
(`tcc.exe` `2548e4ba9c88b280`), so it is not a gap; conversely
`earthsiege2/borland-cpp-ide` turned out to hold **Borland C++ 5.6**, a newer
build than the 5.5 we had, which is now `borland/5.6-win32`.  A duplicate
finding is worth recording in the PR/commit, not in the catalog: from this
repo's own sweeps: `n64_sn272_build0001` is byte-identical to
`n64_sn272_0001`, the `build0006cygnus` tarball's `cc1n64.exe`/`asn64.exe`
match `n64_sn272_0006`'s, and decomp.me's `msvc4.1` `cl.exe` matches
`archaic-msvc/msvc410`'s.  Two more from the MSVC sweeps: `widberg/msvc8.0`'s
`msvc8.0` commit is byte-identical to our tree (the *other* commit, `msvc8.0p`,
is a patched portable build and is shipped as `msvc/8.0-portable-win32`), and
`itsmattkc/MSVC600` looks like a third VC6 build but is
**byte-identical** to our `msvc-6.0-sp6` tree (`cl.exe` `1bf99f206271`,
`c1.dll` `fc6771ed7352`, `c1xx.dll` `ab4610ad56f7`, `c2.dll` `3f2b5f43e317`),
so it is a repack of SP6 rather than a new compiler and is not shipped a third
time.

Two traps found while unblocking the last DOS toolchains (2026):

- **DOSBox cannot run DJGPP `go32` binaries.**  PSY-Q 3.x's `CC1PSX.EXE` and
  Cygnus's `CPP/CC1/AS` are 1994 DOS-extended executables; under DOSBox 0.74-3
  *and* DOSBox-X they exit silently with no object (verified both).  They need
  dosemu2 with the dj64 DPMI host (the runtime `base-dosemu` builds) and
  dosemu2 drives the CPU through KVM, so those images run with
  `--device /dev/kvm` (the wrapper says so if the device is missing).
- **A recipe may fetch more than one file for one id.**  decomp.me's
  `icc5.0.1-010525z` entry lists Microsoft C 6.0 (for the linker) *and* the
  Intel tree; downloading only the first made an earlier round here record the
  id as "a plain MSVC 6.0 tree: contains no Intel compiler", which was wrong.

Then pin it by content:

```bash
git ls-remote <repo> refs/heads/<branch>      # → sources.json commit
curl -fsSL -o .scratch/artifact \
  "https://codeload.github.com/<owner>/<repo>/tar.gz/<commit>"   # → url
sha256sum .scratch/artifact                   # → sources.json sha256
```

Rules the contract tests enforce (`tests/test_image_contract.py`):

- `url` starts with `https://` and `sha256` is 64 hex chars.
- No pin names a moving reference: a GitHub archive is fetched as
  `codeload.github.com/<owner>/<repo>/tar.gz/<commit>` with that commit in
  `commit`, never `refs/heads/<branch>`, and no pin names a rolling release
  tag (`latest`, `main`, `master`, `main-release`). The sha256 would still
  refuse other bytes, but any push to the branch would make the released
  recipe unbuildable. A Launchpad PPA pool URL is moving the same way: the
  pool drops a build once a newer upload supersedes it. Seven pins are listed
  in the test (`_AWAITING_MIRROR`) as awaiting a dated mirror in
  `archaic-toolchains`; a new entry does not join them. Six are served only
  under a rolling release tag: `gcc-2.7.2-kmc` and `gcc-2.8.1-pm` (compiler
  and binutils each), `gcc-4.4.0-mips64-elf` and `gcc-egcs-1.1.2-4`. One is
  the binutils package of `ia16-gcc-6.3.0-20260612` in the
  `tkchia/build-ia16` PPA pool. While they wait, a cold build of these
  five entries depends on upstream still serving the bytes; the sha256
  refuses anything else. The archive of a commit names its top directory after
  the commit, so its sha256 differs from the branch archive of the same
  commit; the trees are identical. GitHub does not promise that an archive
  stays byte-stable for ever, but it does not change when the branch moves.
- The **same** url and sha256 strings appear inside the toolchain
  Dockerfile (`build.sh` checks this before building anything, and the test
  suite checks it on every run). A one-sided edit fails the build rather
  than fetching something the manifest does not pin.
- Prefer immutable URLs: commit-pinned codeload/raw URLs, dated release
  assets, tag-pinned release assets.
- **A source commit does not replace a byte checksum.** Keep the SHA-256
  pin for every download, including secondary SDKs and helpers. If archive
  bytes change, qualify the replacement and update its pin or use a qualified
  release asset; do not stream an unchecked download into `tar`. The PSY-Q
  4.5 recipe uses a SHA-256-verified SDK release asset. The generator refuses
  any download whose manifest entry has no checksum.

## 2. Name it

| Thing | Convention | Example |
| --- | --- | --- |
| directory | `<family>/<version>-<platform>` | `mwcc/2.4.7-92p1-wii` |
| manifest key | `<family>-<version>[-<variant>]` | `mwcc-2.4.7-92p1` |
| image tag | `rebrew/<family>:<version>-<platform>` | `rebrew/mwcc:2.4.7-92p1-wii` |

Platforms: `win16`, `win32`, `linux-x64`, `n64`, `ps1`, `ps2`, `gba`, `nds`,
`3ds`, `psp`, `gc`, `wii`, `wiiu`, `dreamcast`, `x360`, `switch`.

Add `aliases` for the names the community and older rebrew configs use
(decomp.me ids, pre-normalization names): `mwcc_233_163`, `ido7.1`,
`shc-v5.1r13`, `ee-gcc2.95.3-136`. `./build.sh <alias>` then resolves to the
same directory. Two rules apply, both enforced at startup: an alias may not
equal a profile name (that is a no-op; drop it) and may not map to two
different directories.

## 3. Describe the install, then generate it

You do not write the Dockerfile: you give the profile a `recipe` and render
it.  Find the closest existing image, read its recipe, and adjust.

```bash
$EDITOR sources.json      # add the profile with its `recipe`
make generate             # writes <host_dir>/Dockerfile and its wrapper
make test                 # fails if either differs from its rendering
```

Every profile also declares the consumer fields `flags_style` (`msvc` or
`posix`), `arg_style` (`msvc`, `posix`, `pipeline`, `dos`, `borland` or
`watcom`), `obj_ext` (the object extension the driver emits) and, when it is
known, `bits` (8, 16, 32 or 64) and `tool_root` (the container directory
holding the command-line tools).  They render into `toolchains.json`;
`make test` refuses a profile that omits `flags_style`, `arg_style` or
`obj_ext`.  Every row publishes the `arch` and `bits` of the objects its
compiler writes: `arch` comes from the platform (`toolchains.TARGETS`), and a
profile on a host platform (`linux`, `macos`) declares it in `sources.json`
(`ido-7.1-linux` writes MIPS, the Apple GCC profiles PowerPC); `make docs`
and `make test` refuse a profile with neither.

The recipe fields:

| Field | Meaning |
| --- | --- |
| `base` | the shared base to inherit: `base`, `base-noble` (glibc 2.39 helpers), `base-dosemu` (DOS + `/dev/kvm`) |
| `apt` | packages installed in one layer, with the list cleanup and the tarball hash checks |
| `fetch` | `{pin, as}`: which pin downloads to which path inside the image. Every pin must carry a sha256; generation refuses one that does not. |
| `patches` | names of files under `patches/`; generation copies each into the image directory and the Dockerfile puts it in `/tmp`, where a `script` step applies it with `patch --fuzz=0` |
| `steps` | the install operations, in order: `tar`, `unzip`, `7z`, `cp`, `mkdir`, `chmod`, `link`, `guard`, `check_run`, `script`, `rm` |
| `env` | image-level `ENV` (the wrapper's own environment goes in `wrapper`) |
| `root` | the install directory under `/opt` |
| `binary` | the driver inside it, relative, or an absolute path for a shared prefix such as `/opt/cross`; for a pipeline with no driver, its compiler stage (`CC1PSX.EXE`, `cc1n64.exe`). `make images` compares the directory holding it, so every recipe names one |
| `entrypoint` | the name it is installed as in `/usr/local/bin` |
| `runner` | `exec` (native), `wine`, `wibo`: picks `rebrew_exec` or `rebrew_run` |
| `wrapper` | how the entrypoint is generated (below) |
| `title`, `description` | the OCI labels; omitted, they fall back to the directory name, which is worse: write them |

The smallest complete example, an old GCC release asset:

```json
"recipe": {
  "base": "base",
  "apt": ["binutils-mipsel-linux-gnu"],
  "fetch": [{"pin": "primary", "as": "/tmp/gcc.tar.gz"}],
  "steps": [
    {"op": "tar", "from": "/tmp/gcc.tar.gz", "to": "/opt/cross", "compression": "z"},
    {"op": "link", "path": "/opt/cross/lib/gcc-lib/mips-sony-psx/2.7.2/as", "target": "/usr/bin/mipsel-linux-gnu-as"},
    {"op": "check_run", "cmd": ["/opt/cross/bin/gcc", "--version"]}
  ],
  "root": "cross",
  "binary": "bin/gcc",
  "entrypoint": "gcc",
  "runner": "exec",
  "wrapper": {"shape": "passthrough", "validate_source": true, "argv": []}
}
```

Wrapper shapes:

| `wrapper.shape` | What the generator writes |
| --- | --- |
| `passthrough` | `rebrew_exec` / `rebrew_run <binary> "$@"`, plus `rebrew_pick_source` when `validate_source` is set, the wrapper-scoped `env`, and with `source_suffixes` a refusal (exit 2) of a `-c` compile whose source has another suffix, for a driver that silently ignores it |
| `normalising` | the `-o`/`-c` argv rewriting the compilers need that name their own output object; `absolute_prefix` (`Z:`) goes in front of an absolute source or output path, for a Windows driver that reads a leading `/` as an option |
| `staged_object` | for a native compiler that writes side files beside its object (SDCC, GBDK's `lcc`): a `-c` call compiles into a scratch directory and publishes only the `obj_ext` object, atomically; a call without `-c` runs unchanged |
| `daze` | the DOS PSY-Q or Saturn stages under pinned Daze with the explicit Unicorn backend, isolated scratch files, stage watchdogs and atomic ELF output publication |
| `handwritten` | nothing at all: the file is edited by hand and `why` says what a shape would have to do to replace it.  `tests/test_generation.py` lists every one of them, so adding an exception is a deliberate edit to that list. |

Every generated file starts with `# Generated from sources.json by
generate.py`.  `make test` fails when one differs from its rendering, so a
hand edit is caught rather than silently overwritten: change the recipe and
re-run `make generate`.

Which helper the wrapper calls (all of them go through
`base/wrapper-common.sh`, so the timeout watchdog and `REBREW_RUNNER` handling
are shared):

| Compiler is | Use | Notes |
| --- | --- | --- |
| native Linux ELF | `rebrew_exec <driver> "$@"` | POSIX argv passes through |
| Windows PE | `rebrew_run <driver>.exe "$@"` | wine by default, `REBREW_RUNNER=wibo` |
| PE that only works under wibo | add `ENV REBREW_RUNNER=wibo` | decomp.me-packaged LMGR tools; see `mwccarm`, `mwccpsp`, `mwcps2` |
| 16-bit DOS | `rebrew_dosbox_*` | see `msvc/1.52-win16` |

Things that bite, learned the hard way:

- **Every instruction must come after `FROM`.** A shell block, `ENV` or
  `LABEL` that ends up above it fails with `no build stage in current
  context`: a header comment block before `FROM` is fine, instructions are
  not.
- **A generator must assert that nothing is left unrendered.** Two separate
  bulk runs shipped files whose placeholders were never substituted
  (`{cpp_flags}` reaching the container, `{{version}}` in a path) because the
  guard only looked for double braces, or only for `[a-z_]` names and not
  `cc1_flags`.  Match `\{[a-z0-9_]+\}` after rendering and fail loudly.
- **Generate Dockerfiles from a template file, not from nested shell/Python
  string escapes.** Line continuations (`\`) and `printf '%s\n'` are easy to
  mangle: a swallowed `\` silently splits a `RUN` in two and the next build
  dies with `unknown instruction`. After any bulk generation, build one
  representative image before building the rest (38 images were once
  generated before finding out the `ENV` was misplaced), and `docker build`
  each family's first member.
- **Docker tags allow only `[A-Za-z0-9_.-]`.** A version containing `+`
  (`ido5.3_c++`) produces `invalid reference format`; keep the community id as
  an *alias* and normalise the canonical name (`5.3-cxx`).
- **`rebrew_run`/`rebrew_exec` end with `exit`.** That is right for a
  one-command wrapper and fatal for a pipeline: in a multi-stage wrapper call
  each stage in a subshell (`( rebrew_run … ) || rebrew_die "stage failed"`),
  otherwise only the first stage ever runs and the wrapper still exits 0.
- **Install under `/opt/`** and drop back to `USER rebrew`; a contract test
  enforces both (plus the OCI labels and an absolute `/usr/local/bin`
  entrypoint).
- **Old GCC release assets are flat dumps** whose drivers were configured
  `--prefix=/opt/cross`. Recreate that tree (`/opt/cross/lib/gcc-lib/
  <machine>/<version>/` + `/opt/cross/bin`) or pass `-B`; the machine and
  version strings come from `gcc -v -c x.c` on the flat binary.
- **Prebuilt drivers can be 32-bit i386** (`ee-gcc`, `psp-gcc`).  The base
  image's i386 libs (installed for wine) let them run natively.
- **Cygwin-built PE tools need their `dll/` directory on `WINEPATH`.**
  `ee-gcc` 3.2 betas ship `cygwin1.dll`; without
  `WINEPATH=Z:\\opt\\<install>\\dll` the driver dies before it finds its
  assembler (same fix as the MinGW image).  These builds also cannot run
  under wibo: keep wine as their default.
- **The decomp.me id is not the upstream filename.** `ee-gcc2.9-991111b-r4`
  lives at `ee-gcc2.9-991111.tar.gz` (a *different* file from the
  `ee-gcc2.9-991111.tar.xz` build), and `mwcc_20_87` is `mwccarm/1.2/sp4`.
  Always take both the URL and the subtree from the catalog's Dockerfile,
  then confirm the download actually resolves (`curl -fsSL -o /dev/null`).
- **Baked flags need their separator.** A wrapper line built as
  `driver{{FLAGS}} "$@"` silently becomes `driver-B` when FLAGS is
  `-B /path`; keep the leading space with the flag string.  Smoke-testing
  catches it immediately (`failed to run command '/opt/.../ee-gcc-B'`).
- **PE tools may need a fixed env var or config file** before they will
  compile at all: `SN_NGC_PATH='Z:\opt\prodg-3.9.3'` (ProDG, Windows-style
  *directory*), `SHC_LIB`/`SHC_TMP` (SHC), `SN.INI` with drive-letter paths
  written into the working directory (PSY-Q `CCPSX.EXE`).
- Backslash-heavy wrapper lines belong in a **quoted heredoc**, not
  `echo`: `echo "tmpdir=Z:\\tmp"` turns `\t` into a tab and the compiler
  then fails on a mangled temp path.
- If the compiler emits something other than an object (assembly, a Hitachi
  ROF `.obj`, a Sony object), note it in the Dockerfile header and ship the
  converter in the image: the catalog's notes column is generated from
  those Dockerfile markers.

## 4. Document the provenance

Adding a source means documenting it: append its entry to `SOURCES` in
`catalog.py` (upstream key, what it hosts, licence class) and re-run
`make docs`.  `tests/test_catalog.py` fails when a pinned URL's upstream is
not listed, so an undocumented download cannot be merged: that is the whole
point of [`PROVENANCE.md`](PROVENANCE.md), which is generated from the same
manifest.

Check the licence class honestly: GPL for rebuilds of GPL toolchains
(`decompals`, `pret/agbcc`, in-image GNU GCC), proprietary for preserved
vendor binaries (Microsoft, Sony, Nintendo, Sega, SN Systems, SGI), and note
mixed bundles (the IRIX images combine a GPL emulator with proprietary IRIX
binaries).  If a toolchain cannot be shipped: a missing script in the asset,
a host-glibc mismatch, a pipeline our base image does not implement: add it
to `GAPS` with the concrete reason instead of leaving it silently absent.

Two provenance checks worth running before you trust a pin:

- **Sibling assets are not interchangeable.**  `qemu-irix-helpers` publishes
  `ido6.0.tar.gz` *and* `ido6.0.tar.xz`; the gz is the same 207-file tree
  (byte-identical, verified) **minus** `usr/bin/qemu-irix*`, `lib/rld` and
  `usr/lib/libc.so.1`.  Pinning the gz would ship a tree with no emulator.
  Diff the file lists of near-duplicate assets before choosing one.
- **Pick the driver that matches the language.**  An IDO tree ships several
  (`usr/lib/driver`, `usr/lib/CC`, `NCC`); `driver`/`cc` reject C++ sources
  outright, `CC`/`NCC` are the C++ entry points.  The entrypoint decides what
  the image *is*, so a C++ profile whose wrapper calls `driver` compiles C and
  silently cannot do the one thing its name promises.

## 5. Register it

The profile lives in `sources.json`: `family`, `host_dir`, `url`, `sha256`,
`commit`, optional `aliases`, the secondary pins
(`binutils_url`/`binutils_sha256`, `parser_url`/`parser_sha256`,
`helper_url`/`helper_sha256`, `sdk_url`/`sdk_sha256`/`sdk_commit`) and the
`recipe` from step 3.  A pin without a `sha256` is a manifest gap, not a
choice: `make pins` re-checks that every URL still resolves, and the image
contract test checks that every hash in the manifest reaches the Dockerfile.

Then render the image and the catalog:

```bash
make generate
make docs
```

## 6. Build, run, prove it

```bash
./build.sh <profile-or-alias>          # e.g. ./build.sh mwcc_233_163
mkdir -p .scratch/smoke && cd .scratch/smoke   # on disk, ignored by git
printf 'int f(void){return 42;}\n' > t.c
docker run --rm -v "$PWD":/work -w /work rebrew/<family>:<ver>-<platform> <flags>
file t.o                               # an object of the right target, or the documented artifact
```

Every image in this repo was smoke-tested that way before it landed: a
build that succeeds but produces no artifact is not done.  Three traps that
have produced false results here:

- **DOSBox artifacts are FAT-uppercased** (`f.obj` → `F.OBJ`).  A case-sensitive
  `[ -s f.o ]` check reports a pass or fail that has nothing to do with the
  run; check the exact name the flow documents.
- **Isolate the output artifact** before each run (`rm -f` it).  Sharing one
  scratch directory across images let a previous compiler's `t.obj` make a
  broken image look green.
- **Check the artifact has the symbol you asked for, not just that it exists.**
  A `cpp | cc1 | as | parser` pipeline reports the *last* stage's status, so a
  first stage that dies still exits 0 with a plausible, empty object.  The SN64
  C++ images were briefly that: `cpp -lang-c++` needs `cc1plus` (install `g++`,
  not just `cpp`), and without it every compile "succeeded" into a 444-byte
  object whose `.symtab` held nothing but a `FILE` symbol.

Then:

```bash
make lint && make test                 # analyzers + contract/catalog tests
make smoke                             # build+compile one image per runtime (needs Docker)
make pins                              # every pinned URL still resolves (needs network)
make images                            # built images carry their pin, one compiler per version
./build.sh this-is-not-a-toolchain     # exercises the manifest validation sweep
```

`tests/smoke.sh` covers one image per runtime class *and* every handwritten
wrapper (`delphi-1.0`, `gcc-2.7.2-snew`, `gcc-2.8.1-snew-cxx`, `psyq-4.6`,
plus the handwritten ones the runtime list already covers: `icc-5.0.1`,
`ido-4.1`, `saturn-cygnus`).  A new wrapper shape lands with its smoke case
in the same change: the shape that ships without one is the shape that
breaks silently, as the sn64 fetch RUNs did while every other gate stayed
green.  Non-C compilers need their own fixture: the harness compiles C by
default, so `delphi-1.0` carries a Pascal source (`run_case` special-cases
it) rather than failing on the fixture.  Its case also reads the NE module
name from four more builds: `hello.dpr` must produce module `HELLO`, and
`longername.dpr`, `a.b.dpr` and `a+b.dpr` (not 8.3) must fall back to `SRC`.

`build.sh` validation is bidirectional: a manifest entry without a
Dockerfile fails, and a Dockerfile without a manifest entry fails (its
download pins would otherwise go unverified).

A second sweep catches copy-paste provenance bugs: two profiles that pin the
*same* source when they claim to be different compilers (bundles like the
compilers zip are legitimately shared, so read the output rather than treating
it as an error).  This is how `msvc-7.0` was found to be pinning the 7.1 tree,
i.e. shipping the same compiler as `msvc-7.1` under a 7.0 name:

```bash
python3 - <<'EOF'
import json
groups = {}
for name, e in json.load(open("sources.json")).items():
    groups.setdefault((e["url"], e["sha256"]), []).append(name)
for names in groups.values():
    if len(names) > 1:
        print(len(names), names)
EOF
```

Fixing the pin does not fix an image already built under the tag: the
registry kept serving the 7.1 compiler as `rebrew/msvc:7.0-win32` for two
months after `msvc-7.0` moved to `msvc700`.  Run `make images` whenever
toolchains are renamed or re-pinned, and against the registry a service pulls
from (`make images REGISTRY=http://<host>:<port>`) before and after
publishing (nothing in CI can do it; it needs Docker or the registry).  It
fails on an image whose build history does not verify the sha256 of every
download its recipe fetches (`MISMATCH`, or `NO-SUMS` for a recipe that
verified nothing; a history that verifies the branch archive a commit archive
replaced, as `tools/migrate/commit-archives.json` records, prints
`ok (branch)` and passes), on byte-identical compiler binaries under two entries
(`SAME-COMPILER`, local images only) unless `same_compiler_as` or
`variant_of` ties them, whatever version they claim (an SP4 tag holding the
SP6 tree claims 6.0 like the tree it replaced); on a declaration whose
binaries differ (`DIFFERENT`); and on an image without the compiler directory
its recipe names (`NO-COMPILER`).  With local images it also compiles a
one-function source in each image, networkless, with the argument dialect's
default invocation, and fails an object whose machine or code width (COFF
machine, OMF USE16 or USE32 code segment, ELF machine and class, NE or PE
header, the sdcc port of an ASxxxx `.rel`, xo65, Z80RMF, Amiga hunk)
disagrees with the row's `arch` and `bits` (`WRONG-TARGET`; a `withdrawn`
row is reported, not failed): a 32-bit COFF or USE32 OMF object under an
`x86_16` row fails. Only `ia16-gcc-6.3.0-20260612` accepts ELF32 i386 as
evidence for `x86_16`. Its object format does not distinguish 16-bit and
32-bit code. An image that writes no
object that way, or one in a format the check cannot read (ACK's), prints
`no-object` or `unidentified`, and the summary counts both as `not checked`:
`make smoke` proves objects, this proves their target.  A new object format, or a row with a new `arch` and `bits`
pair, needs a probe in `tests/test_check_images.py` (`_PROBES`); `make test`
fails without one.  The compiler directory is the one holding
the recipe's `binary`, so every recipe names one, a pipeline its compiler
stage (`CC1PSX.EXE`, `cc1n64.exe`, `cc1`); `make test` refuses a recipe that
does not.  A registry answers the pin check only: it serves layers, not
files, and each entry installs under its own `/opt` root, so equal compilers
in two images are unequal layers.  Its
`absent` lines list every profile with no image under its **current** tag: a
rename that updates the manifest but leaves the old tag behind is invisible
otherwise, which is how `ido/5.3-linux` → `ido/5.3-n64` once ended up with a
manifest entry and no image.

## The manifest, field by field

| Field | Meaning |
| --- | --- |
| `family` | image namespace and directory prefix (`mwcc` → `rebrew/mwcc:…`) |
| `host_dir` | `<family>/<version>-<platform>`; the Dockerfile lives here |
| `url`, `sha256` | the primary pinned download, verified inside the build |
| `commit` | the full git commit the pin was taken from: the commit a GitHub archive URL names (`make test` checks they agree), the decompme/compilers commit whose `values.yaml` lists a decompme-catalogued asset (`0884197d...`), or a commit of the asset's upstream repository recorded with the pin; `""` when none was recorded.  Published as `source.commit`; it is provenance, not a second download reference |
| `recipe` | everything the Dockerfile is rendered from: base, apt, fetch, steps, env, root, binary, entrypoint, runner, wrapper, labels (see step 3) |
| `notes` | optional authored documentation for the image: the catalog's Notes column, verbatim.  It lives here, not in the recipe, because re-deriving a recipe rewrites it. Anything the image does not render belongs at the profile level. |
| `aliases` | extra names `build.sh` accepts for this profile |
| `withdrawn` | optional: why the image must not be built or offered under its id (its compiler is not what the id says).  The entry and its id stay, so records that name it resolve; `./build.sh <id>` refuses with this sentence, a full `./build.sh` skips it, and `toolchains.json` publishes it as the row's `withdrawn`, which a consumer must treat as not offered.  No double quote or backslash (`build.sh` reads it with `awk`) |
| `same_compiler_as` | optional: the profile whose compiler binaries this one ships byte for byte, so the two produce identical objects: two product versions (`msvc-1.52` names `msvc-1.5`, both C/C++ 8.00c), service packs that left the compiler alone (`msvc-6.0-sp1` and `-sp2` name `msvc-6.0`), or a second id for one archive (`msvc-7.0-rtm` names `msvc-7.0`).  Published in `toolchains.json`; `make images` fails if the binaries differ, and fails byte-identical binaries that no declaration ties |
| `*_url`/`*_sha256`/`*_commit` | additional pinned sources the image needs |

## Consumer registration and qualification

A manifest entry does not register a compiler in Rebrew. Add its canonical
`ToolchainSpec` in `rebrew/compiler/toolchain_data.py` with the exact image tag,
absolute entrypoint, target bits and input/output argument dialect. Multi-stage
wrappers accept one translation unit and use `arg_style="pipeline"`; that keeps
batch compilation from silently dropping sources. SDCC profiles use `.rel`.

Record a smoke fixture in `rebrew/toolchain_cli.py` only after two real compiles
agree. Mask documented timestamp fields, never code or arbitrary differing
bytes. Check optimized external calls, global data and the actual object
format as well as the simple hash probe. Native ASxxxx, xo65, z88dk, ACK and
Amiga Hunk objects need their own readers; producing an object does not prove
that Rebrew can match it. LLVM-MOS needs `-fno-lto` to emit MOS ELF and still
requires variable-width relocation support for matching.

`rebrew toolchain build` and `build.sh` build the selected profile's full local
base chain. Local DOSEMU runs require `/dev/kvm`; Recompile's container runners
do not expose host devices, so select the corresponding Daze profiles there.
The [2026-10-25 qualification](RELATED-WORK.md#ingestion-and-repairs--2026-10-25)
records the current tested coverage and remaining limits.
