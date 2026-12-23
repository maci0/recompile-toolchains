# Generated from sources.json by generate.py — do not edit; run `make generate`.
# profile: mwccdc-r1-fc4

ARG BASE_IMAGE=rebrew/base:1.0

FROM ${BASE_IMAGE}

USER root

LABEL org.opencontainers.image.source="https://github.com/maci0/recompile-toolchains" \
      org.opencontainers.image.licenses="MIT" \
      org.opencontainers.image.title="rebrew CodeWarrior R1 FC4 (Dreamcast)" \
      org.opencontainers.image.description="CodeWarrior for Dreamcast R1 FC4 (PE/x86_32) toolchain image"

ENV REBREW_RUNNER=wibo \
    MWCIncludes=

RUN curl -fsSL --retry 3 --retry-all-errors -o /tmp/cw.tar.gz \
        "https://github.com/archaic-toolchains/codewarrior-dreamcast/releases/download/2026-12-23/DC-GCC-CW.tar.gz" \
    && echo "c2f66e10758f5be47606d6d6a081d737b3d183ab9dfb166e01bc2b00792b135d  /tmp/cw.tar.gz" | sha256sum -c -

RUN curl -fsSL --retry 3 --retry-all-errors -o /tmp/mwccwrap.tar.gz \
        "https://codeload.github.com/ThirstyWraith/mwccwrap/tar.gz/1c58d68350d57f25bcca3280c4452c44801b47eb" \
    && echo "85f70090263c43ee28c65e00062908d8517091a269c44f496884aa62a1a6711d  /tmp/mwccwrap.tar.gz" | sha256sum -c -

COPY mwccwrap.patch /tmp/

RUN mkdir -p /opt/mwccdc-r1-fc4 /tmp/cw /tmp/mwccwrap \
    && tar xzf /tmp/cw.tar.gz --no-same-owner -C /tmp/cw "CodeWarrior/Katana9/Bin/Plugins/Compiler/MW C-C++ SH.dll" "CodeWarrior/Katana9/CW Release Notes/Licenses/CW License Agreement.txt" \
    && cp -a "/tmp/cw/CodeWarrior/Katana9/Bin/Plugins/Compiler/MW C-C++ SH.dll" /opt/mwccdc-r1-fc4/mwcc_sh.dll \
    && cp -a "/tmp/cw/CodeWarrior/Katana9/CW Release Notes/Licenses/CW License Agreement.txt" /opt/mwccdc-r1-fc4/license.txt \
    && apt-get update && apt-get install -y --no-install-recommends gcc-mingw-w64-i686-win32 make patch \
    && tar xzf /tmp/mwccwrap.tar.gz --no-same-owner --strip-components=1 -C /tmp/mwccwrap \
    && patch -d /tmp/mwccwrap -p1 --fuzz=0 < /tmp/mwccwrap.patch \
    && make -C /tmp/mwccwrap CC=i686-w64-mingw32-gcc-win32 \
    && cp -a /tmp/mwccwrap/mwccwrap.exe /tmp/mwccwrap/PluginLib2.dll /tmp/mwccwrap/PluginLib3.dll /tmp/mwccwrap/ASINTPPC.DLL /opt/mwccdc-r1-fc4/ \
    && cp -a /tmp/mwccwrap/LICENSE /opt/mwccdc-r1-fc4/mwccwrap-LICENSE \
    && apt-get purge -y --auto-remove gcc-mingw-w64-i686-win32 make patch \
    && rm -rf /var/lib/apt/lists/* /tmp/cw /tmp/cw.tar.gz /tmp/mwccwrap /tmp/mwccwrap.tar.gz /tmp/mwccwrap.patch \
    && ls /opt/mwccdc-r1-fc4/mwcc_sh.dll /opt/mwccdc-r1-fc4/mwccwrap.exe

COPY mwccdc-wrapper.sh /usr/local/bin/mwccdc
RUN chmod +x /usr/local/bin/mwccdc

ENTRYPOINT ["/usr/local/bin/mwccdc"]

USER rebrew
