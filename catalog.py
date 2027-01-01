"""Generate ``docs/TOOLCHAINS.md``, the toolchain catalog.

The catalog is derived from the two things that actually build the images:
``sources.json`` (what is pinned, what names resolve to what) and each
``<family>/<version>-<platform>/Dockerfile`` (how the compiler is run and
which wrapper the image exposes).  Nothing here is hand-maintained, so the
document cannot drift away from the images; ``make docs`` regenerates it and
``tests/test_catalog.py`` fails when the committed copy is stale.

Usage:
    python catalog.py            # rewrite docs/TOOLCHAINS.md
    python catalog.py --check     # exit 1 when the committed copy differs
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from urllib.parse import urlsplit
import json

REPO = Path(__file__).resolve().parent
DOC = REPO / "docs" / "TOOLCHAINS.md"
PROVENANCE = REPO / "docs" / "PROVENANCE.md"

#: Image platform suffixes shared by the Markdown and machine-readable catalogs.
PLATFORMS = (
    "linux-x64",
    "linux-i386",
    "linux386",
    "android-x86",
    "dreamcast",
    "macos",
    "msdos",
    "switch",
    "win16",
    "win32",
    "x360",
    "wiiu",
    "sm83",
    "m68k",
    "atari",
    "amiga",
    "saturn",
    "ps1",
    "ps2",
    "psp",
    "n64",
    "nds",
    "3ds",
    "gba",
    "wii",
    "gc",
    "gb",
    "c64",
    "nes",
    "mos",
    "z80",
    "8051",
    "stm8",
    "elf",
    "linux",
)

#: Family → one-line description for the catalog heading.
FAMILIES = {
    "vbcc": "VBCC, VASM and VLINK for Amiga m68k",
    "sdcc": "Small Device C Compiler for 8-bit targets",
    "cc65": "cc65 C compiler for 6502 systems",
    "z88dk": "z88dk C toolchain for Z80 systems",
    "ack": "Amsterdam Compiler Kit",
    "ia16": "GCC for segmented 16-bit x86",
    "mintelf": "Atari MiNT ELF cross compilers",
    "retro68": "Classic Macintosh cross compilers with open interfaces",
    "quickc": "Microsoft QuickC for DOS",
    "devkitarm": "devkitPro ARM bare-metal toolchains",
    "devkita64": "devkitPro AArch64 bare-metal toolchains",
    "devkitppc": "devkitPro PowerPC bare-metal toolchains",
    "bootlin": "Bootlin Linux cross-toolchains with pinned sysroots",
    "djgpp": "Linux-hosted DJGPP GNU compilers for DOS",
    "gbdk": "GBDK-2020 compilers and libraries for 8-bit consoles",
    "llvm-mos": "LLVM-MOS 6502-family C/C++ cross-compilers",
    "pspdev": "PSPDEV homebrew SDK toolchains",
    "ps2dev": "PS2DEV homebrew EE and IOP SDK toolchains",
    "agbcc": "GBA decomp compilers (pret agbcc, the notyourav C++ fork, FE8J fork)",
    "agbccpp": "GBA decomp C++ compiler (notyourav/agbcc `cp` fork)",
    "armcc": "ARM Compiler for Nintendo 3DS",
    "borland": "Borland Turbo C/C++ (DOS and Win32)",
    "clang": "LLVM clang: native ELF hosts and the Switch decomp builds",
    "delphi": "Borland Delphi 1.0 (16-bit, DOSBox)",
    "ee-gcc": "Emotion Engine GCC for PlayStation 2",
    "gcc": "GNU/egcs and vendor GCC rebuilds (native and cross)",
    "ghs": "Green Hills C/C++ for Wii U",
    "icc": "Intel C++ Compiler for 32-bit Windows (i386 COFF)",
    "saturn": "Sega Saturn SH-2 toolchains (Cygnus 2.7-96Q3)",
    "ido": "SGI IDO MIPS compilers for N64 (recompiled and IRIX originals)",
    "iop-gcc": "I/O processor GCC for PlayStation 2",
    "mingw": "MinGW-w64 GCC cross compilers (i686 PE, wine)",
    "ndk": "Android NDK cross toolchains (i686-linux-android)",
    "msc": "Microsoft C (16-bit DOS)",
    "msvc": "Microsoft Visual C/C++ 1.0-12.0",
    "msvc-ppc": "Microsoft Visual C++ for Xbox 360 (PowerPC)",
    "mwcc": "CodeWarrior PowerPC compilers (GameCube / Wii)",
    "mwccarm": "CodeWarrior ARM compilers (Nintendo DS ARM9)",
    "mwccdc": "CodeWarrior SH-4 compilers for Dreamcast",
    "mwccps1": "CodeWarrior compilers for PlayStation (IDE plugins, driven by mwccwrap)",
    "mwccpsp": "CodeWarrior compilers for PSP",
    "mwcps2": "CodeWarrior compilers for PlayStation 2",
    "prodg": "SN Systems ProDG compilers (GameCube)",
    "psp-gcc": "Sony PSP allegrex GCC (decompme/compilers 1.3.1)",
    "psyq": "Sony PSY-Q SDK toolchains (PS1)",
    "pspsnc": "Sony PSP System Narrow compiler",
    "shc": "Hitachi SuperH C compiler (Dreamcast / Saturn)",
    "watcom": "Open Watcom C/C++ (32- and 16-bit)",
}

_ENTRYPOINT = re.compile(r'^ENTRYPOINT \["/usr/local/bin/([^"]+)"\]$', re.MULTILINE)

#: Every upstream a pinned download may come from, keyed by the part of the
#: URL that identifies it.  ``tests/test_catalog.py`` fails when a profile
#: pins a URL whose source is not listed here, so provenance (and the
#: licence class that goes with it) cannot be added silently.
SOURCES: dict[str, tuple[str, str]] = {
    "codeload.github.com/erique/vbcc_vasm_vlink": (
        "Commit-pinned mirror retaining original VBCC/VASM/VLINK source and Amiga target archives",
        "VBCC/VASM/VLINK component terms, including commercial-use and redistribution restrictions",
    ),
    "downloads.sourceforge.net/project/sdcc": (
        "SDCC versioned native Linux release",
        "GPL-2.0-or-later compiler; runtime exception and component terms",
    ),
    "codeload.github.com/cc65/cc65": (
        "cc65 V2.19 source release (tools identify as 2.18)",
        "zlib-style licence; component terms retained",
    ),
    "github.com/z88dk/z88dk": (
        "z88dk v2.4 complete source release",
        "Artistic-2.0, GPL and component licences retained",
    ),
    "codeload.github.com/davidgiven/ack": (
        "Commit-pinned Amsterdam Compiler Kit source",
        "BSD and component terms retained",
    ),
    "ppa.launchpadcontent.net/tkchia/build-ia16": (
        (
            "IA-16 binutils package from the PPA pool, which drops superseded "
            "builds; no dated mirror holds it yet"
        ),
        "GPL",
    ),
    "github.com/archaic-toolchains/ia16-gcc": (
        (
            "our copy of the IA-16 GCC, newlib and libi86 packages the "
            "`tkchia/build-ia16` PPA dropped"
        ),
        "GPL compiler; runtime exceptions and component terms",
    ),
    "tho-otto.de/download/mint": (
        "Dated Atari MiNT ELF GCC, binutils and mintlib archives",
        "GPL compiler/binutils; mintlib LGPL and component terms",
    ),
    "codeload.github.com/autc04/Retro68": (
        "Commit-pinned Retro68 source; Apple Universal Interfaces excluded",
        "GPL-3.0-or-later and component terms",
    ),
    "codeload.github.com/autc04/multiversal": (
        "Commit-pinned open Multiversal Interfaces",
        "MIT and component terms retained",
    ),
    "downloads.devkitpro.org/packages": (
        "Versioned devkitPro split GCC, binutils, newlib, CRT and rule packages",
        "GPL compiler/binutils; runtime exceptions and component terms",
    ),
    "codeload.github.com/grumpycoders/pcsx-redux": (
        "Source-built PSY-Q object converter supporting GPREL16_LE",
        "GPL-2.0-or-later converter; MIT support files",
    ),
    "codeload.github.com/serge1/ELFIO": ("Pinned ELFIO headers for the PSY-Q converter", "MIT"),
    "codeload.github.com/fmtlib/fmt": ("Pinned fmt headers for the PSY-Q converter", "MIT"),
    "codeload.github.com/Neargye/magic_enum": (
        "Pinned enum headers for the PSY-Q converter",
        "MIT",
    ),
    "codeload.github.com/Taywee/args": ("Pinned argument parser for the PSY-Q converter", "MIT"),
    "codeload.github.com/kyz/libmspack": (
        "Pinned SZDD/QBasic decompression frontend source",
        "LGPL-2.1 and component terms",
    ),
    "github.com/andrewwutw/build-djgpp": (
        "Linux-hosted DJGPP GCC and binutils cross-toolchain",
        "GPL compiler and binutils; bundled runtime component terms",
    ),
    "github.com/pspdev/pspdev": (
        "Dated PSP homebrew SDK bundle",
        "GPL compiler and binutils; SDK and library component terms",
    ),
    "github.com/ps2dev/ps2dev": (
        "PS2 homebrew EE and IOP SDK bundle",
        "GPL compiler and binutils; SDK and library component terms",
    ),
    "toolchains.bootlin.com": (
        "Versioned Buildroot cross-toolchain with sysroot, source and license references",
        "GCC/binutils GPL; libc and component terms retained",
    ),
    "github.com/llvm-mos/llvm-mos-sdk": (
        "LLVM-MOS compiler and target platform libraries",
        "LLVM Apache-2.0 WITH LLVM-exception and component terms",
    ),
    "github.com/gbdk-2020/gbdk-2020": (
        "GBDK-2020 with bundled SDCC and console libraries",
        "GPL-2.0 with linking exception; LCC driver and component terms",
    ),
    "github.com/mkst/daze": (
        "Daze 0.3.0 DOS runtime; release includes dependency notices and source references",
        "MIT source; GPL-2.0 release binaries with Unicorn and other dependencies",
    ),
    "codeload.github.com/mkst/maspsx": (
        "Commit-pinned Modern ASPSX compatibility layer for PS1 GCC assembly",
        "MIT",
    ),
    "github.com/archaic-msvc": (
        (
            "community-run preservation repos for the archived 32-bit Microsoft VC++ trees "
            "(`msvc1000` … `msvc900`, every service pack)"
        ),
        "proprietary",
    ),
    "github.com/archaic-toolchains": (
        (
            "our own preservation repos: reconstructed 16-bit MSVC / Turbo C / Delphi "
            "trees, the MSVC 4.0 and service-pack repos, Borland C++ 5.5, and the "
            "original QuickC 2.50 floppy media"
        ),
        "proprietary",
    ),
    "github.com/archaic-toolchains/watcom1x": (
        (
            "our copy of `OmniBlade/decomp.me` release `wcc10.5`: the DOS-era Watcom C/C++ "
            "10.5/10.5a/10.6/11.0 trees, and WinWorld's archive of the 10.5 CD"
        ),
        "proprietary",
    ),
    "github.com/archaic-toolchains/msvc600-win9x": (
        (
            "our copy of `OmniBlade/decomp.me` release `msvcwin9x`: the Visual C++ 6.0 and 6.0 SP3 "
            "Windows 9x repacks"
        ),
        "proprietary",
    ),
    "github.com/archaic-toolchains/msvc1200_u4": (
        (
            "our copy of `heinermann/compilers` release `msvc12`: the preserved Visual C++ 2013 "
            "Update 4 tools and runtime"
        ),
        "proprietary",
    ),
    "github.com/archaic-toolchains/irix-ido": (
        (
            "our copy of `LLONSIT/qemu-irix-helpers` at commit d577d165: the original IRIX IDO / "
            "MIPSpro trees, each with the static qemu-irix user-mode emulator"
        ),
        "mixed: GPL emulator, proprietary IRIX binaries",
    ),
    "github.com/davidly/dos_compilers": (
        "DOS compiler installations preserved by davidly/dos_compilers",
        "mixed: proprietary compilers and repository scripts",
    ),
    "archive.org/download/bcd50r1": (
        "Borland C++ Development Suite 5.0 R1 CD, preserved by the Internet Archive",
        "proprietary",
    ),
    "archive.org/download/bcd501r1c": (
        "Borland C++ Development Suite 5.01 R1C CD, preserved by the Internet Archive",
        "proprietary",
    ),
    "github.com/archaic-toolchains/borland-cpp-ide": (
        (
            "our copy of `earthsiege2/borland-cpp-ide` at commit 09bcecc8: an archive of abandoned "
            "Borland C++ installations (the Borland C++ 5.6 command-line tree is extracted from it "
            "here)"
        ),
        "proprietary",
    ),
    "github.com/archaic-toolchains/msvc800-portable": (
        ("our copy of `widberg/msvc8.0` at commit 52c8293f: portable (patched) MSVC 8.0 repacks"),
        "proprietary",
    ),
    "github.com/archaic-toolchains/saturn-cygnus": (
        (
            "our copy of `sozud/saturn-compilers` at commit af27f4aa: the Sega Saturn Cygnus "
            "2.7-96Q3 compiler and SDK media"
        ),
        "proprietary",
    ),
    "github.com/archaic-toolchains/psyq": (
        (
            "our copies of `mkst/esa` `psyq-binaries` (the PSY-Q SDK releases: CCPSX/CC1PSX/ASPSX) "
            "and of `FoxdieTeam/psyq_sdk` at commit 91719fa5 (the PSY-Q 4.5 headers and libraries)"
        ),
        "proprietary",
    ),
    "github.com/archaic-toolchains/sn64": (
        (
            "our copy of the `marijnvdwerf/sn64` release assets (the 2.8.1 cc1n64 / cc1pln64 / "
            "asn64)"
        ),
        "proprietary",
    ),
    "github.com/archaic-toolchains/icc501": (
        (
            "our copy of `bwrsandman/icc5.0.1.010525Z` release `v1`: the Intel C++ 5.0.1 (build "
            "010525Z) tree, extracted from the archive.org item `latest-versions-of-c`"
        ),
        "proprietary",
    ),
    "github.com/archaic-toolchains/vc6redist": (
        (
            "our copy of Microsoft's Visual C++ 6.0 redistributable from download.microsoft.com "
            "(native MSVCRT runtime for the tools)"
        ),
        "proprietary",
    ),
    "github.com/archaic-toolchains/decompdev-compilers": (
        (
            "our copies of the dated files.decomp.dev compiler bundles (the GameCube/Wii MWCC, "
            "ProDG and Xbox 360 MSVC trees), which that host rotates"
        ),
        "proprietary",
    ),
    "github.com/archaic-toolchains/decompme-compilers": (
        (
            "our copy of decomp.me's compiler release assets (`decompme/compilers`: the vendor "
            "MWCCARM/ARMCC/MWCPS2/MWCCCPSP/SHC/PSY-Q/IRIX tools (proprietary) plus the "
            "Apache-2.0/GPL Android NDK repacks and psyq-obj-parser)"
        ),
        "proprietary",
    ),
    "github.com/archaic-toolchains/dbalatoni13-compilers": (
        (
            "our copy of a dated `dbalatoni13/compilers` GameCube/Wii/PS2 bundle; pinned for "
            "`ProDG/3.9.3p`, a community patch of SN Systems ProDG 3.9.3"
        ),
        "proprietary",
    ),
    "github.com/archaic-toolchains/codewarrior-ps1": (
        (
            "our copies of the two 7z archives in the archive.org item "
            "`CodeWarriorForPlayStation`: raw disc images of Metrowerks CodeWarrior for "
            "PlayStation Release 4 and 5"
        ),
        "proprietary",
    ),
    "github.com/archaic-toolchains/codewarrior-dreamcast": (
        (
            "our copy of the archive.org item `dc-gcc-cw.tar`: Metrowerks CodeWarrior and GCC "
            "trees for Dreamcast from eight Sega SDK releases, in one tar.gz"
        ),
        "mixed: proprietary CodeWarrior, GPL GCC",
    ),
    "codeload.github.com/ThirstyWraith/mwccwrap": (
        (
            "source of `mwccwrap` (a fork of `encounter/mwccwrap`), the command-line host for "
            "CodeWarrior compiler plugins, built inside the image with `patches/mwccwrap.patch`"
        ),
        "MIT",
    ),
    "github.com/archaic-toolchains/xbox360-msvc-4609": (
        (
            "our copies of the nine Xbox 360 compiler 14.00.4609 files in the archive.org item "
            "`compiler-msvc-ppc-14.00.4609-xbox360`; the uploader names the source only as a "
            "public community compiler bundle"
        ),
        "proprietary",
    ),
    "github.com/archaic-toolchains/msvc210": (
        "our copy of `archaic-msvc/msvc210` at commit 58f5f596: Visual C++ 2.1",
        "proprietary",
    ),
    "gcc.gnu.org/pub/gcc/old-releases/egcs": (
        "EGCS release tarballs, compiled inside the image",
        "GPL",
    ),
    "github.com/decompals": (
        (
            "decompals rebuilds: `ido-static-recomp` (IDO for Linux), `old-gcc` "
            "(PS1/N64 GCC), `mips-gcc-2.7.2`, `mips-binutils-2.6`"
        ),
        "GPL (rebuilds of GPL toolchains)",
    ),
    "github.com/sozud/saturn-compiler-repro": (
        "Native Linux reproductions of the Sega Saturn Cygnus 2.7-96Q3 compiler",
        "GPL compiler sources; AGPL-3.0 reproduction tooling",
    ),
    "github.com/archaic-toolchains/dosemu2-noble": (
        (
            "our copies of the `dosemu2/ppa` and `stsp-0/dj64` PPA builds: "
            "`dosemu2` (x86 virtualisation for DOS), `fdpp`/`libfdpp35`/"
            "`libfdldr35` (the FreeDOS++ kernel), `comcom64`/`comcom32`, and the "
            "dj64 DPMI host (`dj64`, `djstub`, `libdjstub64-0`, `libdjdev64-0`) "
            "that lets DJGPP `go32` binaries run under dosemu2: the DOS runtime the "
            "16-bit toolchains run on"
        ),
        "GPL",
    ),
    "github.com/pmret": (
        ("`gcc-papermario` / `binutils-papermario`: N64 rebuilds for the Paper Mario decomp"),
        "GPL",
    ),
    "github.com/Mr-Wiseguy": (
        "`Mr-Wiseguy/pcsx-redux` N64 release assets (cc1n64.exe, asn64.exe)",
        "GPL",
    ),
    "github.com/RocketRet": (
        "`RocketRet/modern-asn64`: the Python assembler driver used by the SNEW build",
        "MIT",
    ),
    "github.com/devwizard64": (
        "`devwizard64/gcc4.4.0-mips64-elf`: a prebuilt mips64-elf GCC 4.4.0 tree",
        "GPL",
    ),
    "github.com/ChrisNonyminus": (
        (
            "`ChrisNonyminus/powerpc-darwin-cross`: Apple cc1/cc1plus cross builds "
            "(powerpc-apple-darwin)"
        ),
        "GPL (Apple GCC sources)",
    ),
    "github.com/AngheloAlf": (
        "`AngheloAlf/egcs_1.1.2-4`: the N64 EGCS tree (mips-linux-gcc driver)",
        "GPL",
    ),
    "github.com/pret": ("`pret/agbcc`: the GBA compiler rebuild", "GPL"),
    "github.com/notyourav": ("`notyourav/agbcc`: the agbcc C++ frontend fork", "GPL"),
    "github.com/laqieer": ("`laqieer/agbcc`: the FE8J agbcc fork", "GPL"),
    "github.com/SBird1337": ("`SBird1337/camelot-gcc`: Camelot GCC 2.96 (GBA)", "GPL"),
    "github.com/niXman": ("`niXman/mingw-builds-binaries`: prebuilt MinGW-w64", "GPL"),
    "github.com/open-watcom": (
        "Open Watcom v2 release snapshots",
        "Sybase Open Watcom licence",
    ),
    "github.com/OmniBlade": (
        (
            "`OmniBlade/decomp.me` preservation releases: the DOS-era Watcom C/C++ "
            "10.5/10.5a/10.6/11.0 trees (and the `msvcwin9x` repacks)"
        ),
        "proprietary",
    ),
    "github.com/llvm": ("LLVM/Clang GitHub release assets", "Apache-2.0 with LLVM exception"),
    "releases.llvm.org": (
        (
            "LLVM's own release host, for the prebuilt clang tarballs that the "
            "3.9.1/4.0.1/8.0.0/9.0.0 GitHub releases do not carry"
        ),
        "Apache-2.0 with LLVM exception",
    ),
    "ftp.gnu.org": ("GNU GCC release tarballs, compiled inside the image", "GPL"),
    "snapshot.debian.org/archive/debian": (
        (
            "Debian's snapshot archive: the pinned `libtinfo5` runtime package the "
            "prebuilt clang trees link against, from a dated snapshot that keeps "
            "serving it after the live pool deletes it"
        ),
        "MIT-style (ncurses); the .deb is taken unmodified",
    ),
    "gist.githubusercontent.com/masonc15": (
        "Revision-pinned rof2elf.py fork with Saturn SH-2 0xff section padding support",
        "No licence declared in the gist; fork of the existing Mc-muffin converter",
    ),
    "gist.githubusercontent.com": (
        (
            "revision-pinned converter scripts: `Mc-muffin`'s `rof2elf.py` (SHC "
            "ROF → ELF) and `ChrisNonyminus`'s `convert_gas_syntax.py` (Apple cc1 "
            "assembler → GNU as)"
        ),
        "No declared licence verified; do not infer MIT from public availability",
    ),
}

#: Community (decomp.me) IDs that resolve to images here, with the evidence.
#: Only rows whose equivalence was *verified* get an alias in ``sources.json``;
#: the rest explain why a same-version id is nevertheless a different build.
#: (decompme id, our profile, status, evidence)
EQUIVALENCES: tuple[tuple[str, str, str, str], ...] = (
    (
        "msvc8.0sp1",
        "msvc-8.0-sp1",
        "verified alias",
        (
            "Drahsid/ffxiv_msvc8.0sp1@0d6f444c and archaic-msvc/msvc800_sp1@4b1bafba "
            "have identical cl.exe, c1.dll, c1xx.dll and c2.dll Git blobs"
        ),
    ),
    (
        "msvc6.3",
        "msvc-6.0-sp3",
        "verified alias",
        "`c1xx.dll` `28c355499c` and `c2.dll` `a0cc45f83f`, identical in both trees",
    ),
    (
        "msvc6.4",
        "msvc-6.0-sp4",
        "verified alias",
        "`c1xx.dll` `71718c2ba1` and `c2.dll` `5649bd68ed`, identical in both trees",
    ),
    (
        "msvc6.5",
        "msvc-6.0-sp5",
        "verified alias",
        "`c1xx.dll` `f014b3bee6` and `c2.dll` `d50100ac23`, identical in both trees",
    ),
    (
        "msvc6.5pp",
        "msvc-6.0-sp5-pp",
        "verified alias",
        "`c1xx.dll` `f014b3bee6` and `c2.dll` `6c8e3988a5`, identical in both trees",
    ),
    (
        "msvc6.6",
        "msvc-6.0-sp6",
        "verified alias",
        "`c1xx.dll` `ab4610ad56` and `c2.dll` `3f2b5f43e3`, identical in both trees",
    ),
    (
        "msvc6.0",
        "msvc-6.0-win9x",
        "verified alias (distinct build)",
        (
            "the win9x repack decomp.me serves under this ID, shipped here as its own "
            "image because its front ends differ from `msvc-6.0`'s "
            "(`c1xx.dll` `71554a7688` vs `f3f0245453`), with the same banner 12.00.8168"
        ),
    ),
    (
        "bcc2.0",
        "borland-2.0-decompme",
        "verified alias (distinct build)",
        (
            "the decomp.me repack itself, shipped alongside `borland-2.0` (our "
            "`archaic-toolchains/tc20` media, different binaries)"
        ),
    ),
    (
        "bcc3.1",
        "borland-3.1-decompme",
        "verified alias (distinct build)",
        (
            "the decomp.me repack itself, shipped alongside `borland-3.1` (our "
            "`archaic-toolchains/tc31` media, different binaries)"
        ),
    ),
    (
        "msvc4.1",
        "msvc-4.1",
        "covered from `archaic-msvc`",
        (
            "decomp.me's 4.1 asset and the `archaic-msvc/msvc410` tree carry the same "
            "`cl.exe` (`899f0f597f`), so the ID needs no second image"
        ),
    ),
    (
        "msvc4.0",
        "msvc-4.0",
        "verified alias",
        (
            "decomp.me serves `itsmattkc/MSVC400@821e942f` for this ID; our "
            "`archaic-toolchains/msvc400` tree has the same compilers "
            "(`cl.exe` `f097e736bb04`, `c1.exe` `7a7c14aff963`, `c1xx.exe` "
            "`3376b1dfaff0`)"
        ),
    ),
    (
        "msvc4.2",
        "msvc-4.2",
        "verified alias",
        (
            "decomp.me serves `itsmattkc/MSVC420@df2c13aa`; byte-identical to the "
            "`archaic-msvc/msvc420` (`cl.exe` `c5bf7ad84482`, `c1.exe` `c5a62937d806`, "
            "`c1xx.exe` `9e0782ec157b`)"
        ),
    ),
    (
        "msvc7.1",
        "msvc-7.1",
        "verified alias",
        (
            "decomp.me serves OmniBlade's win9x repack (`msvc7.0.tar.gz`) under this "
            "ID; the `archaic-msvc/msvc710` `Vc7/bin` carries the same compiler "
            "(`cl.exe` `2ecf86a3edfd`, `c1.dll` `11f452af93f8`, `c1xx.dll` "
            "`353f3d5dcd05`, `c2.dll` `bcd28f39b179`); only stray `.config`/`.sql` "
            "files differ"
        ),
    ),
    (
        "msvc7.0",
        "msvc-7.0",
        "covered from `archaic-msvc`",
        (
            "we ship the RTM tree as `msvc-7.0` (`archaic-msvc/msvc700`, "
            "13.00.9466) and SP1 as `msvc-7.0-sp1`; `msvc-7.0-rtm` pins the same "
            "tarball byte-for-byte as its own `7.0-rtm-win32` image.  Note: this "
            "profile used to point at the *7.1* tree (13.10.3077), the same "
            "compiler as `msvc-7.1`"
        ),
    ),
    (
        "msvc8.0p",
        "msvc-8.0-portable",
        "verified alias (distinct build)",
        (
            "the portable repack decomp.me serves for this ID: same banner "
            "(14.00.50727.42) as `msvc-8.0` but patched binaries "
            "(`cl.exe` `6e7de73a82ac` vs `3cbf4306526c`).  The repack's other commit "
            "(`msvc8.0`, d6c4aa20) *is* byte-identical to ours and is not shipped twice"
        ),
    ),
    (
        "ido5.3_c++_irix",
        "ido-5.3-cxx",
        "verified alias",
        (
            "decomp.me declares this as `base_compiler=IDO53_CXX`, so it is the same "
            "`ido5.3_c++.tar.xz` tree behind the same `usr/lib/CC` driver under "
            "qemu-irix; only the platform label differs from `ido5.3_c++`"
        ),
    ),
    (
        "ido5.3_cfront",
        "ido-5.3-cxx",
        "verified alias",
        "same CC, cfront and QEMU SHA-256 hashes; a C++ probe emitted identical MIPS objects",
    ),
    (
        "ido5.3_cfront_irix",
        "ido-5.3-cxx",
        "verified alias",
        "decomp.me uses the same IDO53_CFRONT package on IRIX",
    ),
    (
        "ido6.2_irix",
        "ido-6.2",
        "verified alias",
        "decomp.me sets base_compiler=IDO62 and uses the same v1.5 IDO 6.2 package",
    ),
    (
        "ido6.0_irix",
        "ido-6.0",
        "verified alias",
        ("`base_compiler=IDO60`: same `ido6.0.tar.xz` tree, same `usr/lib/driver` under qemu-irix"),
    ),
    (
        "ido7.1_irix",
        "ido-7.1",
        "verified alias",
        (
            "`base_compiler=IDO71`: the same `ido-7.1-recomp-linux.tar.gz` recomp tree "
            "and the same `cc` driver"
        ),
    ),
    (
        "ido7.1_c++",
        "ido-7.1-cxx",
        "verified alias",
        (
            "the same `ido-7.1-recomp-linux.tar.gz` tree, entered through `NCC` "
            "(drags in `acpp` + `edgcpfe`); it is a separate image because the `cc` "
            "entrypoint of `ido-7.1` rejects C++ sources outright"
        ),
    ),
    (
        "mips_pro_744_irix",
        "ido-mipspro-744",
        "verified alias",
        (
            "`base_compiler=MIPS_PRO_744`: same `mipspro7.4.4.tar.xz` tree, same "
            "`usr/lib/driver` under qemu-irix"
        ),
    ),
    (
        "ido5.3_asm_irix",
        "ido-5.3-irix",
        "verified alias",
        (
            "IDO 5.3 with the assembler dialect selected (`.s` input); the driver is "
            "the same `cc`, the ID only switches decomp.me's language flag"
        ),
    ),
    (
        "ido5.3_irix",
        "ido-5.3-irix",
        "equivalent (different artifact)",
        (
            "decomp.me runs its *static recompilation* of 5.3 on the IRIX platform "
            "here; we ship the genuine IRIX `cc` from `ssb_ido5.3.tar` instead "
            "(`cc` `e197752a2c21`, byte-identical to the `ido_root.tar.xz` tree), so "
            "the compiler is the same one with better provenance"
        ),
    ),
    (
        "ssb_ido5.3",
        "ido-5.3-irix",
        "equivalent (same tree)",
        (
            "the smash-brothers decomp ID names the `ssb_ido5.3.tar` asset we pin; the "
            "`usr/irix4` sub-tree of that archive is the part that does not run here"
        ),
    ),
    (
        "gcc2.7.2sn0001-cxx",
        "gcc-2.7.2-sn0001-cxx",
        "verified alias",
        (
            "same `n64_sn272_0001.tar.gz` tree as `gcc2.7.2sn0001` with the C++ cpp "
            "defines and `cc1pln64.exe`; the C image's pipeline feeds `cpp -lang-c` "
            "into `cc1n64.exe`, which yields an empty object for C++ input"
        ),
    ),
    (
        "gcc2.7.2sn0006-cxx",
        "gcc-2.7.2-sn0006-cxx",
        "verified alias",
        (
            "same `n64_sn272_0006.tar.gz` tree as `gcc2.7.2sn0006`, C++ front end and "
            "defines; the C image cannot serve C++ at all"
        ),
    ),
    (
        "gcc2.8.1sn-cxx",
        "gcc-2.8.1-sn-cxx",
        "verified alias",
        (
            "the `marijnvdwerf/sn64` 2.8.1 assets as `gcc2.8.1sn` plus the "
            "`cc1pln64.exe` front end that the C profile does not install"
        ),
    ),
    (
        "gcc2.8.1snew-cxx",
        "gcc-2.8.1-snew-cxx",
        "verified alias",
        (
            "the same 2.8.1 front ends with `modern-asn64.py` as the assembler; "
            "decomp.me's `gcc2.8.1snew-cxx` reuses the 2.8.1 asset rather than our "
            "`gcc2.7.2snew` tree"
        ),
    ),
    (
        "gcc-5026-cpp",
        "gcc-4.0.0-5026",
        "verified alias (same image)",
        (
            "the C image already selects `cc1plus` for `.cpp`/`.cc`/`.C` sources: "
            "its wrapper carries exactly decomp.me's `GCC_CC1PLUS_ALT` pipeline, and "
            "C++ compiles to a PowerPC object in both"
        ),
    ),
    (
        "gcc-5363-cpp",
        "gcc-4.0.1-5363",
        "verified alias (same image)",
        "same tree and same `cc1plus` route as the C image, as for `gcc-5026-cpp`",
    ),
    (
        "gcc-5370-cpp",
        "gcc-4.0.1-5370",
        "verified alias (same image)",
        (
            "this tree keeps `cc1plus` under `powerpc-darwin-cross/bin/`, which is "
            "where the C image's wrapper looks, exactly decomp.me's `GCC_CC1PLUS`"
        ),
    ),
    (
        "wpp10.0a",
        "watcom-10.0a-cxx",
        "verified alias",
        (
            "the same `wcc10.0a.tar.gz` media as `wcc10.0a` entered through "
            "`binnt/wpp386.exe`; decomp.me's `WATCOM_CXX` differs from `WATCOM_CC` in "
            "that one binary, which an alias cannot express"
        ),
    ),
    (
        "wpp10.5",
        "watcom-10.5-cxx",
        "verified alias",
        "the `wcc10.5.tar.gz` media, C++ driver (`wpp386.exe`) instead of `wcc386.exe`",
    ),
    (
        "wpp10.5a",
        "watcom-10.5a-cxx",
        "verified alias",
        "the `wcc10.5a.tar.gz` media, C++ driver (`wpp386.exe`) instead of `wcc386.exe`",
    ),
    (
        "wpp10.6",
        "watcom-10.6-cxx",
        "verified alias",
        "the `wcc10.6.tar.gz` media, C++ driver (`wpp386.exe`) instead of `wcc386.exe`",
    ),
    (
        "wpp11.0",
        "watcom-11.0-cxx",
        "verified alias",
        "the `wcc11.0.tar.gz` media, C++ driver (`wpp386.exe`) instead of `wcc386.exe`",
    ),
    (
        "old_agbcc",
        "agbcc-old-gba",
        "verified alias",
        (
            "the `pret/agbcc` release asset as `agbcc`, entered through the tree's "
            "`bin/old_agbcc`; decomp.me declares it `base_compiler=AGBCC`"
        ),
    ),
    (
        "agbcc_arm",
        "agbcc-arm-gba",
        "verified alias",
        (
            "the same asset entered through `bin/agbcc_arm`, which emits ARM-mode code "
            "where `agbcc` emits Thumb (`for ARM/elf` vs `for Thumb/elf` in its banner), "
            "also `base_compiler=AGBCC` upstream"
        ),
    ),
    (
        "psyq3.3",
        "psyq-3.3",
        "verified alias",
        (
            "the `mkst/esa` psyq3.3 asset driven by decomp.me's PSYQ_MSDOS_CC recipe; "
            "that recipe needs DOSEMU, which Debian dropped, so this image runs the "
            "same CC1PSX/ASPSX stages under dosemu2 + dj64 (see base-dosemu)"
        ),
    ),
    (
        "psyq3.5",
        "psyq-3.5",
        "verified alias",
        "the `mkst/esa` psyq3.5 asset, same DOS pipeline as `psyq3.3`",
    ),
    (
        "psyq3.6",
        "psyq-3.6",
        "verified alias",
        "the `mkst/esa` psyq3.6 asset, same DOS pipeline as `psyq3.3`",
    ),
    (
        "psyq_263_221",
        "psyq-2.6.3-221",
        "verified alias",
        (
            "decomp.me's own repack of PSY-Q 2.6.3 (CC1PSX + ASPSX + the parser) under "
            "the dosemu2 pipeline; the asset already carries psyq-obj-parser"
        ),
    ),
    (
        "cygnus-2.7-96Q3",
        "saturn-cygnus-2.7-96Q3",
        "verified alias",
        (
            "the `sozud/saturn-compilers` `cygnus-2.7-96Q3-bin` subtree (CPP/CC1/AS) "
            "under dosemu2; the final coff-sh -> elf32-sh conversion uses "
            "`sh-elf-objcopy` as in decomp.me's recipe, because the archive's own DOS "
            "OBJCOPY.EXE exits 1 under the emulator"
        ),
    ),
    (
        "icc5.0.1-010525z",
        "icc-5.0.1-010525z",
        "verified alias",
        (
            "decomp.me's two-file recipe for this ID is Microsoft C 6.0 (linker) plus "
            "`bwrsandman/icc5.0.1.010525Z`; an earlier round here downloaded only the "
            "first file and mis-filed the ID as *not an Intel compiler*.  Compiling "
            "(`/c`) needs just the Intel tree, whose `icl.exe` reports Version 5.0.1 "
            "Build 010525Z"
        ),
    ),
    (
        "ido4.1",
        "ido-4.1",
        "verified alias",
        (
            "decomp.me's `ido4.1` recipe (bundled `qemu-irix-4.0` running the IRIX "
            "`cc` with `-EL`, then the asset's own `ecoff_tool.py`).  It was blocked "
            "here until the image moved to a GLIBC_2.38+ base: Ubuntu noble's 2.39 "
            "loads that emulator where bookworm's 2.36 aborted"
        ),
    ),
    (
        "psp-gcc-1.3.1",
        "psp-gcc-1.3.1",
        "covered by the profile key",
        (
            "the asset's split layout (driver in `psp/bin`, internals in `lib/gcc-lib`) "
            "reassembled under the prefix the driver hard-codes, `/usr/local/psp/devkit`. "
            "An earlier round recorded it as blocked because `as`/`ld` looked empty, but "
            "they are real 32-bit i386 binaries; what is missing is the "
            "`pspspecs`/`pspfixup`/`psplibgen` trio that only matters for linking"
        ),
    ),
)

#: Ids catalogued upstream but deliberately not shipped here, with the concrete
#: reason: either a provenance problem (an asset that cannot produce a working
#: image) or a catalogued entry that is not a compiler at all.  Neither is
#: simply missing work.
GAPS: tuple[tuple[str, str], ...] = (
    (
        "IDO IRIX4-flavoured trees (`ido7.1_irix4`, `ido7.1_irix4_c++`)",
        (
            "these are not vendor toolchains but decomp.me's own `cc-irix4` driver "
            "stitching three trees together (the 4.1 front end, the 5.3 `c++` cfront "
            "and the 7.1 backend, the latter two from archives we do pin).  The "
            "GLIBC_2.38 obstacle is gone (`ido/4.1-n64` runs the bundled "
            "`qemu-irix-4.0` on the Ubuntu-noble base), so what remains is that no "
            "vendor ID maps to this franken-driver; the plain `ido7.1_irix` ID *is* "
            "shipped as the static recomp"
        ),
    ),
    (
        "IDO Pascal IDs (`ido5.3Pascal`, `ido7.1Pascal`)",
        (
            "decomp.me reuses the C recomp assets and only flips a language flag; "
            "neither `ido-5.3-recomp-linux.tar.gz` nor `ido-7.1-recomp-linux.tar.gz` "
            "contains a Pascal front end (`pc`), so there is no artifact to ship"
        ),
    ),
    (
        "`wibo_dlls`",
        (
            "not a compiler: decomp.me's dated `msvcrt_*.zip` DLL bundle that its "
            "wibo-backed Windows toolchains mount at run time.  Our images get the "
            "same effect from the shared base image's wine/wibo prefix"
        ),
    ),
    (
        "`dummy_longrunning`",
        "not a compiler: decomp.me's job-timeout fixture (`sleep 3600`)",
    ),
    (
        "psp-gcc 1.7.1 (`psp-gcc-1.7.1`)",
        (
            "its asset ships **0-byte** `psp/bin/{ar,as,g++,ld,nm,ranlib,strip}` "
            "(re-verified 2026-09-15: tarball sha256 "
            "`55d4267b1d74855157501d5fd61ed31b68d961a737306b5831b582a2d58f3484`, "
            "7,412,657 bytes; only `gcc`/`c++` and `cc1`/`cc1plus` are real "
            "32-bit ELF), and none of the `pspspecs`/`pspfixup`/`psplibgen` "
            "scripts the driver hard-codes, so the driver's cc1 runs and then "
            'fails with "cannot exec `/usr/local/psp/devkit/bin/as`: Exec '
            'format error".  `psp-gcc-1.3.1` from the same release series carries '
            "real 32-bit binutils and *is* shipped; note that decomp.me's own "
            "compiler list serves only 1.3.1 as well"
        ),
    ),
)


#: Manifest keys that may hold a pinned download URL.
URL_KEYS = ("url", "binutils_url", "parser_url", "helper_url", "sdk_url")


def urls_of(entry: dict[str, object]) -> list[str]:
    """Every download URL a profile pins, primary and secondary alike."""
    found = [u for key in URL_KEYS if (u := _text(entry, key))]
    extra = entry.get("extra_pins", [])
    if isinstance(extra, list):
        for pin in extra:
            if isinstance(pin, dict):
                found.extend(u for key in ("url",) if (u := _text(pin, key)))
    return found


def source_of(url: str) -> str:
    """The ``SOURCES`` key a pinned URL belongs to (``""`` when unknown).

    The *longest* matching key wins, not the first in insertion order: keys are
    host prefixes, so a more specific one (``host/org/repo``) must beat the
    generic host (``host``) regardless of how the table is written.
    """
    parsed = urlsplit(url)
    upstream = (parsed.hostname or "") + parsed.path
    candidates = [upstream]
    # GitHub source archives and raw files keep the repository's attribution.
    if parsed.hostname in ("codeload.github.com", "raw.githubusercontent.com"):
        candidates.append("github.com" + parsed.path)
    return max(
        (key for key in SOURCES if any(c == key or c.startswith(key + "/") for c in candidates)),
        key=len,
        default="",
    )


def manifest() -> dict[str, dict[str, object]]:
    """The parsed ``sources.json`` keyed by profile name."""
    text = (REPO / "sources.json").read_text(encoding="utf-8")
    data: dict[str, dict[str, object]] = json.loads(text)
    return data


def _text(entry: dict[str, object], key: str) -> str:
    value = entry.get(key, "")
    return value if isinstance(value, str) else ""


def _aliases(entry: dict[str, object]) -> list[str]:
    value = entry.get("aliases", [])
    return [str(a) for a in value] if isinstance(value, list) else []


def platform_for(host_dir: str) -> str:
    version_arch = host_dir.split("/", 1)[1] if "/" in host_dir else host_dir
    return next((p for p in PLATFORMS if version_arch.endswith(p)), "host")


def _platform(host_dir: str) -> str:
    # The MOS artifact uses a common platform for the object format.
    for target in ("c64", "nes"):
        if host_dir.endswith(f"-{target}-mos"):
            return target
    return platform_for(host_dir)


#: How each recipe's runner is described in the catalog.  This used to be
#: sniffed out of the rendered Dockerfile, which read `?` for every image with
#: an external wrapper and quietly disagreed with the manifest; the recipe
#: carries the answer, and a contract test keeps the two in step.
_RUNTIME = {
    "exec": "native",
    "wine": "wine, wibo via `REBREW_RUNNER=wibo`",
    "wibo": "wibo (default), wine via `REBREW_RUNNER=wine`",
    "dosbox": "DOSBox",
    "dosemu2": "dosemu2 (needs `--device /dev/kvm`)",
    "daze": "Daze 0.3.0 (Unicorn, no KVM required)",
}


def _runtime(entry: dict[str, object]) -> str:
    """How the image executes its compiler, from the recipe it declares."""
    recipe = entry.get("recipe")
    runner = _text(recipe, "runner") if isinstance(recipe, dict) else ""
    return _RUNTIME.get(runner, "?")


def _notes(entry: dict[str, object]) -> str:
    """Per-image caveats a consumer has to know before invoking it.

    The structural ones are computed from the manifest (a variant relation, a
    second pinned source); the rest are the image's own `recipe.notes`.  They
    used to be sniffed out of the rendered Dockerfile and its wrapper, which
    meant the docs could disagree with the manifest, and did: the runtime
    column read `?` for every externally-wrapped image, and `runner` was wrong
    on 151 profiles while the docs looked fine.
    """
    notes: list[str] = []
    withdrawn = _text(entry, "withdrawn")
    if withdrawn:
        notes.append(f"**withdrawn, not built or offered**: {withdrawn}")
    base = _text(entry, "variant_of")
    if base:
        notes.append(f"the same build as `{base}`, with a different front end or target flag")
    same = _text(entry, "same_compiler_as")
    if same:
        notes.append(f"the same compiler binaries as `{same}`: identical objects")
    for field, what in (
        ("binutils_url", "binutils"),
        ("parser_url", "obj parser"),
        ("helper_url", "converter script"),
        ("sdk_url", "SDK headers/libs"),
    ):
        if _text(entry, field):
            notes.append(f"pins a second source ({what})")
    declared = entry.get("notes")
    if isinstance(declared, list):
        notes += [str(note) for note in declared]
    return "; ".join(notes) or "none"


def _pin(entry: dict[str, object]) -> str:
    url = _text(entry, "url")
    sha = _text(entry, "sha256")
    commit = _text(entry, "commit")
    name = url.split("?")[0].rstrip("/").split("/")[-1] or url
    if commit and name == commit:
        # A GitHub archive of a commit: name the repository, not the commit twice.
        name = url.split("/tar.gz/")[0].rsplit("/", 1)[-1]
    pin = f"`{name}` `{sha[:12]}`"
    return f"{pin} @ `{commit[:12]}`" if commit else pin


def render(entries: dict[str, dict[str, object]]) -> str:
    """The full markdown catalog for the given manifest."""
    rows: dict[str, list[tuple[str, dict[str, object]]]] = {}
    for profile, entry in entries.items():
        family = _text(entry, "family") or profile.split("-")[0]
        rows.setdefault(family, []).append((profile, entry))

    out: list[str] = [
        "<!-- Generated by catalog.py; do not edit by hand. -->",
        "<!-- Regenerate with `make docs`. -->",
        "",
        "# Toolchain catalog",
        "",
        f"{len(entries)} toolchains, each a recipe for one self-contained image.  This file",
        "is generated from `sources.json` and the toolchain Dockerfiles; see",
        "[ADDING-TOOLCHAIN.md](ADDING-TOOLCHAIN.md) to add another, and the",
        "[README](../README.md) for how to run the images.",
        "",
        "An entry says how to build an image, not that one is published: a",
        "deployment runs the toolchains whose images its runtime holds, and",
        "`make images` lists which those are (`absent` for the rest).  Nor does",
        "an entry say that its recipe was built for this release: `make test`",
        "checks that every recipe renders with its pins, `make pins` that every",
        "pinned URL resolves and `make verify` that every migrated recipe still",
        "installs what its hand-written one did, but only `make smoke` builds",
        "images (one per runtime class), and the release notes name the images",
        "rebuilt for it.",
        "",
        "Every tag is `rebrew/<family>:<version>-<platform>` (`PREFIX=` re-tags the",
        "whole set).  The runtime column says how the image executes its compiler;",
        "the notes column flags the toolchains whose output needs a second step.",
        "",
        "## At a glance",
        "",
        "| Platform | Toolchains |",
        "| --- | --- |",
    ]
    by_platform: dict[str, int] = {}
    for entry in entries.values():
        platform = _platform(_text(entry, "host_dir"))
        by_platform[platform] = by_platform.get(platform, 0) + 1
    for platform, count in sorted(by_platform.items()):
        out.append(f"| {platform} | {count} |")

    for family in sorted(rows):
        out += [
            "",
            f"## {family}",
            "",
            FAMILIES.get(family, ""),
            "",
            "| Image tag | Platform | Entrypoint | Runtime | Aliases | Pinned source | Notes |",
            "| --- | --- | --- | --- | --- | --- | --- |",
        ]
        family_rows: list[tuple[str, dict[str, object]]] = rows[family]
        for _, entry in sorted(family_rows, key=lambda item: _text(item[1], "host_dir")):
            host_dir = _text(entry, "host_dir")
            version_arch = host_dir.split("/", 1)[1] if "/" in host_dir else host_dir
            dockerfile = (REPO / host_dir / "Dockerfile").read_text(encoding="utf-8")
            match = _ENTRYPOINT.search(dockerfile)
            entrypoint = f"`{match.group(1)}`" if match else "none"
            aliases = ", ".join(f"`{a}`" for a in _aliases(entry)) or "none"
            out.append(
                f"| `rebrew/{family}:{version_arch}` | {_platform(host_dir)} | {entrypoint} "
                f"| {_runtime(entry)} | {aliases} | {_pin(entry)} "
                f"| {_notes(entry)} |"
            )
    out.append("")
    return "\n".join(out)


def provenance(entries: dict[str, dict[str, object]]) -> str:
    """Render ``docs/PROVENANCE.md``: where every pinned download comes from."""
    per_source: dict[str, list[str]] = {}
    for profile, entry in entries.items():
        for url in urls_of(entry):
            per_source.setdefault(source_of(url), []).append(profile)

    out: list[str] = [
        "<!-- Generated by catalog.py; do not edit by hand. -->",
        "<!-- Regenerate with `make docs`. -->",
        "",
        "# Provenance",
        "",
        "Every image here is built from a sha256-pinned download; no compiler",
        "binary is redistributed from this repository. The chain is:",
        "",
        "1. the original vendor media (CDs, floppies, SDK releases) is preserved",
        "   in archival repos;",
        "2. those trees are packaged as release assets or dated bundles, and",
        "   `sources.json` pins each one by `url` + `sha256` (a GitHub archive",
        "   is fetched by the `commit` it records, never by branch);",
        "3. the Dockerfile re-verifies that hash during the build, so an image",
        "   either matches the manifest it was built from or fails to build;",
        "4. `make images` checks that an image already built under a tag still",
        "   verified the hash the manifest pins today (a re-pin does not rebuild",
        "   the images built before it).",
        "",
        "Three kinds of upstream are involved: **preservation repos** (our own",
        "`archaic-toolchains`, the community's `archaic-msvc`), **community rebuild repos**",
        "(`decompals`, `decompme/compilers`, `pret/agbcc`, …), and **vendor",
        "hosts** (`releases.llvm.org`, `ftp.gnu.org`).  The table below is",
        "generated from the manifest; `make test` fails if a pinned URL is not",
        "listed here, so a new upstream cannot arrive undocumented.",
        "",
        "| Upstream | What it hosts | Licence class | Toolchains |",
        "| --- | --- | --- | --- |",
    ]
    for key in sorted(per_source, key=lambda k: (-len(per_source[k]), k)):
        label, licence = SOURCES.get(key, ("**UNDOCUMENTED: add to `SOURCES`**", "unknown"))
        profiles = sorted(set(per_source[key]))
        out.append(f"| `{key or '?'}` | {label} | {licence} | {len(profiles)} |")

    # Upstreams that no *profile* pins belong to the shared bases, whose pins
    # live in base-basename*/Dockerfile rather than in sources.json.  They are
    # real runtime dependencies of whole families (the DOS images run on
    # dosemu2 + dj64), so they are rendered here instead of sitting in SOURCES
    # as unreachable data.
    shared = [key for key in sorted(SOURCES) if key not in per_source]
    if shared:
        out += [
            "",
            "## Shared bases",
            "",
            "These upstreams are not pinned by any profile; they are what the",
            "shared base images install, and each base Dockerfile carries the",
            "sha256-pinned package list.  The bases' OS images are pinned by",
            "digest, and their distribution packages come at exact versions",
            "from snapshot.debian.org and snapshot.ubuntu.com at the timestamps",
            "the base Dockerfiles name, which a toolchain image's own packages",
            "also read:",
            "",
        ]
        for key in shared:
            label, licence = SOURCES[key]
            out.append(f"- `{key}` hosts {label} ({licence})")

    out += [
        "",
        "## Image repairs",
        "",
        "- The pinned `borland-3.1-decompme` archive installs its compiler tree",
        "  with mode 0700. The build makes it readable and traversable so uid 1000",
        "  can stage it. A local rebuilt image compiled a C fixture to OMF and",
        "  rejected malformed C with exit 1 and no object.",
        "- The pinned x86-64 QEMU binary in `ido-4.1` mishandles IRIX syscall",
        "  1007 (`wait`). Linux returned status 0x100 for a failed `accom`, but",
        "  the emulator left the guest's `v1` at zero. The driver stored that",
        "  zero in its status pointer and proceeded to assembly. The build",
        "  verifies both emulator digests around a 26-byte patch at 0x6ee11.",
        "  At that offset the wait has succeeded and its PID is saved. The",
        "  patch loads the host wait status from `-0x1330(%rbp)`, calls",
        "  `host_to_target_waitstatus` (0x63d77), loads the guest CPU state",
        "  from `-0x1758(%rbp)`, copies `eax` to its `v1` slot (offset 12),",
        "  and jumps to the existing return path (0x6ef41). The valid fixture",
        "  produced identical ECOFF bytes and the invalid one exited 1 without",
        "  an object. The patch touches only the emulator executable.",
        "- The DOS PSY-Q 2.6.3 and 3.x wrappers check each dosemu2 stage's",
        "  status before continuing. On malformed C, the PSY-Q 3.3 compiler",
        "  returned 33 while still leaving assembly. The wrapper had passed it",
        "  to the assembler and converter, producing an object after rejection.",
        "- The DOS Saturn Cygnus wrapper checks the host preprocessor and each",
        "  dosemu2 stage's exit status. It drops GNU cpp's line-zero markers",
        "  because the DOS preprocessor rewrites them as invalid line -1",
        "  directives. Previously the wrapper assembled partial output after",
        "  CC1 returned 33. The native profile already stopped on CC1 failure.",
        "- An older MSVC 6.0 SP5 image returned 1 when its shared watchdog",
        "  killed the Wine runner. The shared wrapper now preserves 124.",
        "  Smoke checks the installed watchdog in the SP5 and SP6 images",
        "  with a delayed runner and an empty output directory.",
        "- The SN64 GCC 2.8.1 SNEW C++ wrapper piped the host cpp into",
        "  cc1pln64 under dash, which has no pipefail, so only cc1pln64's",
        "  status counted. An #error line or a missing include exited 0 with",
        "  an object. It now preprocesses to a file and stops when cpp fails.",
        "  Smoke compiles an #error and a missing-include fixture for every C",
        "  profile; the IDO 5.3 and 7.1 profiles only warn on #error and get the include.",
        "- EE-GCC 2.9-990721 is withdrawn. Its own cc1, run directly on a",
        "  missing include, printed the error and exited 0; the driver also",
        "  exited 0 and assembled an object. The same holds for #error. The",
        "  wrapper passes the status through, so the loss is in the vendor cc1.",
        "- The EE-GCC 2.9-991111b-r4 archive installs its assembler, linker",
        "  and libraries as root:root 0750 and 0640, so the image user could",
        "  not run the assembler and every valid compile failed. The recipe",
        "  makes the tree readable and traversable by every user, as for",
        "  Borland 3.1. Smoke then gives one MIPS ELF object for valid C.",
        "- A scan of /opt and /usr/local in every catalogue image held locally",
        "  found world-writable vendor trees in GCC 3.1 1041, GCC 3.2 RH8,",
        "  GCC 4.0.1 5370 and MSVC 6.0 Win9x, and an empty 0666 ee/bin/a.out",
        "  in EE-GCC 2.9-991111b-r4. Those recipes now drop group and other",
        "  write after extraction, and the r4 recipe removes the a.out.",
        "- MSVC 7.1, 8.0, 8.0 SP1 and 8.0 portable cl.exe print a fatal error",
        "  under Wine and then segfault (exit 139) or spin until the watchdog.",
        "  Their wrappers run cl through rebrew_run_fatal: after a fatal error",
        "  line the compiler gets 5 s, then the watchdog's timeout is sent TERM,",
        "  and a stop or a crash answers cl's fatal status 2. On the exact",
        "  production images: #error and the missing include answer 2 within",
        "  9 s, valid C still compiles, and a stand-in spinning runner stops",
        "  with 2 in 7 s.",
        "- The Watcom 10.0a archive installs every file, wcc386.exe and",
        "  wpp386.exe included, as root 0400, so Wine in the image user's",
        "  session could not open the compiler and every compile failed with",
        "  'File not found'. Both 10.0a recipes make the tree readable and",
        "  traversable by every user. Smoke then gives one OMF object for",
        "  valid C and C++ and rejects the malformed and preprocessor cases.",
        "- SDCC 4.6.0 (8051, SM83, STM8, Z80) and GBDK 4.5.0's lcc write",
        "  .asm, .lst and .sym beside the -o object, so a valid compile left",
        "  four files where callers expect one. Their wrappers now compile",
        "  with -c into a scratch directory and publish only the object",
        "  under the -o name (the STM8 port writes .rel whatever -o names);",
        "  a call without -c (a link) runs unchanged. Smoke then finds",
        "  exactly the object for valid C.",
        "- The IDO 5.2, IDO 5.3 C++, IDO 6.0 and MIPSpro 7.4.4 archives",
        "  install directories such as usr/ and usr/lib/ as root 0700, so the",
        "  image user could not run qemu-irix (exit 126) or, for IDO 5.3 C++,",
        "  reach the driver (exit 1, no message). The recipes make each tree",
        "  readable and traversable by every user. Smoke then gives one MIPS",
        "  ELF object for valid source. IDO 5.2, 6.0 and MIPSpro 7.4.4 warn",
        "  on #error (cfe Warning 605) and compile, as IDO 5.3 and 7.1 do;",
        "  smoke checks only the missing include for them.",
        "- The IDO 5.3 C++ driver compiles .C, .cc, .c, .cxx and .c++ sources",
        "  and exits 0 with no object for any other suffix (.cpp, .CC, .cp, .i",
        "  and .ii measured on the image), valid or malformed. Its wrapper",
        "  refuses such a -c compile with 2 and names the accepted suffixes.",
        "",
        "## Community ID mappings",
        "",
        "decomp.me names some of these compilers differently.  Where the images",
        "are provably the same compiler, the community ID is registered as an",
        "alias (`./build.sh msvc6.5` builds `msvc/6.0-sp5-win32`); where only the",
        "version matches, the row says so.",
        "",
        "| Community ID | Image here | Status | Evidence |",
        "| --- | --- | --- | --- |",
    ]
    for community, profile, status, evidence in EQUIVALENCES:
        entry = entries.get(profile, {})
        host_dir = _text(entry, "host_dir") if isinstance(entry, dict) else ""
        target = f"`{host_dir}`" if host_dir else profile
        out.append(f"| `{community}` | {target} | {status} | {evidence} |")

    out += [
        "",
        "## Licensing",
        "",
        "- The **build glue** in this repository (Dockerfiles, wrappers, the base",
        "  image, `sources.json`, the generators) is MIT.",
        "- The **GCC-derived console compilers** (IDO recompilations, `old-gcc`,",
        "  `agbcc` and its forks, Camelot GCC, the papermario rebuilds, MinGW-w64,",
        "  and the in-image GNU GCC builds) are GPL, fetched from their rebuild",
        "  repos at build time.",
        "- The **vendor compilers** (Microsoft, Borland, Watcom, Sony, Nintendo,",
        "  Sega, SN Systems, Silicon Graphics, Intel) are proprietary and are",
        "  fetched from the preservation repos named above; obtaining or using",
        "  them is at your own discretion.",
        "- The **IRIX IDO/MIPSpro images** combine a GPL emulator (`qemu-irix`,",
        "  vendored in the same bundle) with proprietary IRIX binaries.",
        "",
        "Per-profile pins (URL, sha256, commit) are in the",
        "[toolchain catalog](TOOLCHAINS.md) and in [`sources.json`](../sources.json).",
        "",
        "## Catalogued but not shipped",
        "",
        "These upstream entries exist but do not currently produce a working",
        "image here, each because of a provenance or asset problem:",
        "",
        "| Toolchain | Why it is not shipped |",
        "| --- | --- |",
    ]
    for name, reason in GAPS:
        out.append(f"| {name} | {reason} |")
    out.append("")
    return "\n".join(out)


def main(argv: list[str]) -> int:
    """Write the catalog, or (``--check``) verify the committed copy."""
    if set(argv) - {"--check"}:
        print("usage: catalog.py [--check]", file=sys.stderr)
        return 2
    entries = manifest()
    rendered = render(entries)
    rendered_provenance = provenance(entries)
    if "--check" in argv:
        stale = []
        for path, expected in ((DOC, rendered), (PROVENANCE, rendered_provenance)):
            current = path.read_text(encoding="utf-8") if path.exists() else ""
            if current != expected:
                stale.append(str(path.relative_to(REPO)))
        if stale:
            print(f"stale: {', '.join(stale)}; run `make docs`", file=sys.stderr)
            return 1
        print("docs are up to date")
        return 0
    for path, text in ((DOC, rendered), (PROVENANCE, rendered_provenance)):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        print(f"wrote {path.relative_to(REPO)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
