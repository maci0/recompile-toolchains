# Rejection smoke coverage for 1.19.6

Every count below comes from one table, `catalogue-table-1196.tsv` (one row per `sources.json` profile, 335 rows,
column `result`), read at 05:01 UTC on 2026-12-02, before this commit. It is the 1.19.5 release audit's catalogue
table as completed at 05:23 UTC on 2026-12-01, every profile audited, with 11 rows replaced. The replacements come
from the same audit run at 05:00 UTC on 2026-12-02 on the images of the 11 profiles this release fixes, each built at
its fix commit (`19ec965`, `d0c4e31`, `e735b26`).

A pass means valid source gave exactly the expected artifact, and malformed source exited nonzero below 124 with no
artifact. The audit compiles C++ profiles from `t.cpp`.

## Catalogue table

335 rows: 333 offered profiles, and `msvc-9.0-sp1` and `ee-gcc-2.9-990721`, both withdrawn.

- 329 pass. 319 are the 1.19.5 audit's results on images built before this release. 10 are profiles this release
  fixes, on their rebuilt images: `watcom-10.0a`, `watcom-10.0a-cxx`, `sdcc-4.6.0-8051`, `sdcc-4.6.0-sm83`,
  `sdcc-4.6.0-stm8`, `sdcc-4.6.0-z80`, `gbdk-4.5.0-sm83`, `ido-5.2`, `ido-6.0`, `ido-mipspro-744`.
- 1 fails and ships known and failing: `ido-5.3-cxx`. Its vendor driver compiles `.C` and `.cc` sources only and
  exits 0 with no artifact for `t.cpp`, valid or malformed (`FAIL false success`). From `t.cc`, smoke gives one MIPS
  ELF object and rejects malformed source. Recompile answers a compile that exits 0 with no artifact
  `missing_artifact`.
- 3 have no image (`unavailable`): the `gcc-16.2.0` and `retro68-16.0.0-0cbd3cb-m68k` source builds exceeded the
  audit's 900 s cap, and the pinned `ia16-gcc-6.3.0-20260612` package URL returned 404, each on both attempts.

## Preprocessor fixtures

On the 10 rebuilt images that pass, the `preprocess` column (a valid function after an `#error` line, and after
`#include "rebrew-smoke-absent.h"`):

- 7 reject both.
- 3 print `cfe: Warning 605` for `#error` and compile, and reject the missing include: `ido-5.2`, `ido-6.0`,
  `ido-mipspro-744`. This is the IDO front end's own behavior, as for IDO 5.3 and 7.1. Smoke names them and checks
  only the include for them.

The 319 rows carried over keep the 1.19.5 measurements ([1.19.5 coverage](REJECTION-SMOKE-1.19.5.md)).

## MSVC 7.1 and 8.0

These compilers crash or hang under Wine after a fatal preprocessor error (D2-recompile8-057). The table's results
for them come from the 1.19.5 audit, before this release's wrapper. This release's wrapper answers the compiler's own
status 2 instead. That evidence is the 057 entry in [provenance](PROVENANCE.md), not this table.

## Production

None of the 11 profiles is in the production runtime inventory. Of the four D2-recompile8-057 profiles, `msvc-7.1`,
`msvc-8.0` and `msvc-8.0-sp1` are. The images running there predate this release, and no 1.19.6 image is published.
