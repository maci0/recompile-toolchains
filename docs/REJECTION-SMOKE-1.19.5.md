# Rejection smoke coverage for 1.19.5

Every count below comes from a table of the release audit, read at 02:49 UTC on 2026-12-01, before this commit:

- `catalogue-table.tsv`: one row per `sources.json` profile, 335 rows, column `result`.
- `production-table.tsv`: the 51 images of the production runtime inventory, columns `basis`, `result` and `watchdog`.
- `production-targets.tsv`: the same 51 images, column `check` (the object target against the row's architecture).
- `preprocess-audit/results.tsv`: the two preprocessor fixtures on the exact image of each of the 188 catalogue rows that passed (Delphi, a Pascal compiler, excluded), column `verdict`.

A pass means valid C gave exactly the expected artifact, and malformed C exited nonzero below 124 with no artifact.

## Catalogue table

335 rows: 333 offered profiles, `msvc-9.0-sp1` (withdrawn before this release) and `ee-gcc-2.9-990721` (withdrawn in this release).

- 188 pass, listed below. `ee-gcc-2.9-991111b-r4` passes on its image rebuilt with this release's recipe.
- 2 fail on valid input and ship known and failing:
  - `gbdk-4.5.0-sm83`: valid C leaves `t.asm`, `t.lst` and `t.sym` beside `t.o`, because `sdcc -c` keeps them. Malformed C exits 1 with no artifact.
  - `ido-5.3-cxx`: valid C++ exits 1 with no artifact and no log output. Its `/usr/lib` and `/usr/include` are root-only (0700).
- 3 cannot run (`unavailable rejection runtime`) and ship known and failing: `ido-5.2`, `ido-6.0` and `ido-mipspro-744` exit 126 on valid and malformed input, because the runtime user may not execute `qemu-irix` in their root-only (0700) trees.
- 2 have no image (`unavailable`): the `gcc-16.2.0` build exceeded the audit's 900 s cap on both attempts, and the pinned `ia16-gcc-6.3.0-20260612` package URL returned 404 on both attempts.
- 138 have no result yet: 137 `pending build` and 1 `pending smoke` (`mintelf-gcc-15.2.0`).

The seven known-failing or imageless profiles are offered by Recompile `0ba912df` (Rebrew 6.93.1's registry, not withdrawn, image-backed), and none is in the production runtime inventory, so a compile on any of them is refused `400 compiler_not_installed`.

## Preprocessor fixtures

Smoke now compiles a valid function after an `#error` line and after `#include "rebrew-smoke-absent.h"` for every C profile, and requires a nonzero status below 124 with no artifact. On the 188 passing catalogue images (`preprocess-audit/results.tsv`, `verdict`):

- 177 reject both.
- 5 print `cfe: Warning 605` for `#error` and compile, which is the IDO front end's own behavior, and reject the missing include: `ido-5.3`, `ido-5.3-irix`, `ido-5.3-linux`, `ido-7.1`, `ido-7.1-linux`. Smoke names them and checks only the include for them.
- 2 accept both: `ee-gcc-2.9-990721`, whose own `cc1` exits 0 after printing either error (withdrawn in this release), and `gcc-2.8.1-snew-cxx`, whose table image predates this release's wrapper fix; the rebuilt image rejects both.
- 4 crash on `#error` (exit 139, `timeout: the monitored command dumped core`): `msvc-7.1`, `msvc-8.0`, `msvc-8.0-portable`, `msvc-8.0-sp1`. The compiler first reports `fatal error C1189` and writes no artifact; Wine then segfaults. On the missing include, `msvc-7.1` and `msvc-8.0` report `fatal error C1034` and Wine then runs until the 45 s watchdog of the audit kills it. Malformed C (a non-fatal error) exits normally on all four.

## Production table

All 51 rows were tested by the exact runtime image ID (`basis` is `same runtime ID` on every row, GCC 14.2.0 included). All 51 pass. In `production-targets.tsv`, 50 match their target. The withdrawn MSVC 9.0 SP1 image `f67a1c0dcabd` emitted Itanium COFF for its x86 row. No image preserves the watchdog's 124: 47 return 1 and 4 do not enforce the cap. These images are older than the wrappers of this release; the rollout replaces them.

## 1.19.4

`v1.19.4` was tagged at `30b5e078` and its images were not published. Its `smoke` workflow failed on the tagged commit (CI run 46517005222: `psyq-3.3` and `saturn-cygnus-2.7-96Q3` exited 0 with an object on malformed C), which this release fixes.

## Profiles that pass

| Family | Profiles |
| --- | --- |
| ack | `ack-6.2-7afa32a-linux386` |
| agbcc | `agbcc`, `agbcc-arm-gba`, `agbcc-fe8j`, `agbcc-old-gba` |
| agbccpp | `agbccpp` |
| armcc | `armcc-4.0-771`, `armcc-4.0-821`, `armcc-4.0-865`, `armcc-4.0-902`, `armcc-4.1-1049`, `armcc-4.1-1440`, `armcc-4.1-1454`, `armcc-4.1-561`, `armcc-4.1-713`, `armcc-4.1-791`, `armcc-4.1-844`, `armcc-4.1-894`, `armcc-4.1-921`, `armcc-5.04-82` |
| bootlin | `bootlin-m68k-glibc-2026.08-1` |
| borland | `borland-2.0`, `borland-2.0-decompme`, `borland-3.1`, `borland-3.1-decompme`, `borland-5.5`, `borland-5.6` |
| cc65 | `cc65-2.19-c64` |
| clang | `clang-16.0.4`, `clang-18.1.8`, `clang-23.1.4`, `clang-3.9.1`, `clang-4.0.1`, `clang-8.0.0`, `clang-9.0.0` |
| delphi | `delphi-1.0` |
| devkita64 | `devkita64-16.1.0-1` |
| devkitarm | `devkitarm-16.1.0-1` |
| devkitppc | `devkitppc-16.2.0-1` |
| djgpp | `djgpp-12.2.0` |
| ee-gcc | `ee-gcc-2.9-991111`, `ee-gcc-2.9-991111-01`, `ee-gcc-2.9-991111-01-dtls13010`, `ee-gcc-2.9-991111a`, `ee-gcc-2.9-991111b-r4`, `ee-gcc-2.95.2-273a`, `ee-gcc-2.95.2-274`, `ee-gcc-2.95.3-107`, `ee-gcc-2.95.3-114`, `ee-gcc-2.95.3-136`, `ee-gcc-2.96`, `ee-gcc-3.2-030210-beta2`, `ee-gcc-3.2-030926`, `ee-gcc-3.2-040921` |
| gcc | `gcc-12.3.0`, `gcc-14.2.0`, `gcc-2.5.7-mipsel`, `gcc-2.5.7-mipsel-maspsx-4ffa8b5`, `gcc-2.5.7-psx`, `gcc-2.5.7-psx-maspsx-4ffa8b5`, `gcc-2.6.0-mipsel`, `gcc-2.6.0-mipsel-maspsx-4ffa8b5`, `gcc-2.6.0-psx`, `gcc-2.6.0-psx-maspsx-4ffa8b5`, `gcc-2.6.3-mipsel`, `gcc-2.6.3-mipsel-maspsx-4ffa8b5`, `gcc-2.6.3-ps1`, `gcc-2.6.3-ps1-maspsx-4ffa8b5`, `gcc-2.7.0-mipsel`, `gcc-2.7.0-mipsel-maspsx-4ffa8b5`, `gcc-2.7.1-mipsel`, `gcc-2.7.1-mipsel-maspsx-4ffa8b5`, `gcc-2.7.2-cdk`, `gcc-2.7.2-cdk-maspsx-4ffa8b5`, `gcc-2.7.2-kmc`, `gcc-2.7.2-mipsel`, `gcc-2.7.2-mipsel-maspsx-4ffa8b5`, `gcc-2.7.2-psx`, `gcc-2.7.2-psx-maspsx-4ffa8b5`, `gcc-2.7.2-sn0001`, `gcc-2.7.2-sn0001-cxx`, `gcc-2.7.2-sn0004`, `gcc-2.7.2-sn0006`, `gcc-2.7.2-sn0006-cxx`, `gcc-2.7.2-snew`, `gcc-2.7.2.1-mipsel`, `gcc-2.7.2.1-mipsel-maspsx-4ffa8b5`, `gcc-2.7.2.2-mipsel`, `gcc-2.7.2.2-mipsel-maspsx-4ffa8b5`, `gcc-2.7.2.3-mipsel`, `gcc-2.7.2.3-mipsel-maspsx-4ffa8b5`, `gcc-2.8.0-mipsel`, `gcc-2.8.0-mipsel-maspsx-4ffa8b5`, `gcc-2.8.0-psx`, `gcc-2.8.0-psx-maspsx-4ffa8b5`, `gcc-2.8.1-mipsel`, `gcc-2.8.1-mipsel-maspsx-4ffa8b5`, `gcc-2.8.1-pm`, `gcc-2.8.1-psx`, `gcc-2.8.1-psx-maspsx-4ffa8b5`, `gcc-2.8.1-sn`, `gcc-2.8.1-sn-cxx`, `gcc-2.8.1-snew-cxx`, `gcc-2.91.66-mipsel`, `gcc-2.91.66-mipsel-maspsx-4ffa8b5`, `gcc-2.91.66-psx`, `gcc-2.91.66-psx-maspsx-4ffa8b5`, `gcc-2.95.2-mipsel`, `gcc-2.95.2-mipsel-maspsx-4ffa8b5`, `gcc-2.95.2-ps1`, `gcc-2.95.2-ps1-maspsx-4ffa8b5`, `gcc-2.96`, `gcc-3.1-1041`, `gcc-3.2-rh8`, `gcc-4.0.0-5026`, `gcc-4.0.1-5363`, `gcc-4.0.1-5370`, `gcc-4.4.0-mips64-elf`, `gcc-egcs-1.1.2-4`, `gcc-egcs-1.1.2-4c` |
| ghs | `ghs-5.3.22` |
| icc | `icc-5.0.1-010525z` |
| ido | `ido-4.1`, `ido-5.3`, `ido-5.3-irix`, `ido-5.3-linux`, `ido-7.1`, `ido-7.1-cxx`, `ido-7.1-linux` |
| iop-gcc | `iop-gcc-2.8.1`, `iop-gcc-2.95.2-102` |
| llvm-mos | `llvm-mos-23.3.0-c64`, `llvm-mos-23.3.0-nes` |
| mingw | `mingw-14.2.0`, `mingw-16.2.0` |
| msc | `msc-5.1`, `msc-6.0` |
| msvc | `msvc-1.0`, `msvc-1.5`, `msvc-1.52`, `msvc-10.0`, `msvc-10.0-sp1`, `msvc-11.0`, `msvc-12.0-u4`, `msvc-2.0`, `msvc-4.0`, `msvc-4.1`, `msvc-4.2`, `msvc-5.0`, `msvc-5.0-sp1`, `msvc-5.0-sp2`, `msvc-5.0-sp3`, `msvc-6.0`, `msvc-6.0-sp1`, `msvc-6.0-sp2`, `msvc-6.0-sp3`, `msvc-6.0-sp4`, `msvc-6.0-sp5`, `msvc-6.0-sp5-crt`, `msvc-6.0-sp5-pp`, `msvc-6.0-sp6`, `msvc-6.0-win9x`, `msvc-7.0`, `msvc-7.0-rtm`, `msvc-7.0-sp1`, `msvc-7.1`, `msvc-7.1-sp1`, `msvc-8.0`, `msvc-8.0-portable`, `msvc-8.0-sp1`, `msvc-9.0` |
| psp-gcc | `psp-gcc-1.3.1` |
| psyq | `psyq-2.6.3-221`, `psyq-3.3`, `psyq-3.3-daze-0.3.0`, `psyq-3.5`, `psyq-3.6`, `psyq-4.0`, `psyq-4.1`, `psyq-4.3`, `psyq-4.4`, `psyq-4.6` |
| quickc | `quickc-2.50` |
| saturn | `saturn-cygnus-2.7-96Q3`, `saturn-cygnus-2.7-96Q3-native` |
| shc | `shc-5.0r32-sh2` |
| watcom | `watcom-2.0-win16`, `watcom-2.0-win32` |
