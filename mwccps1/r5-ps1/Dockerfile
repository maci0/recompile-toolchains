# Generated from sources.json by generate.py — do not edit; run `make generate`.
# profile: mwccps1-r5

ARG BASE_IMAGE=rebrew/base:1.0

FROM ${BASE_IMAGE}

USER root

LABEL org.opencontainers.image.source="https://github.com/maci0/recompile-toolchains" \
      org.opencontainers.image.licenses="MIT" \
      org.opencontainers.image.title="rebrew CodeWarrior R5 (PS1)" \
      org.opencontainers.image.description="CodeWarrior for PlayStation Release 5 (cc_mips 2.1.87.0, PE/x86_32) toolchain image"

ENV REBREW_RUNNER=wibo \
    MWCIncludes=

RUN curl -fsSL --retry 3 --retry-all-errors -o /tmp/cw.7z \
        "https://github.com/archaic-toolchains/codewarrior-ps1/releases/download/2026-12-23/CodeWarrior-for-PlayStation-Release-5.7z" \
    && echo "080e14bdfe4666789531c5db5ecae6b3ea656e82d29d4bf6eb976e317428268f  /tmp/cw.7z" | sha256sum -c -

RUN curl -fsSL --retry 3 --retry-all-errors -o /tmp/mwccwrap.tar.gz \
        "https://codeload.github.com/ThirstyWraith/mwccwrap/tar.gz/1c58d68350d57f25bcca3280c4452c44801b47eb" \
    && echo "85f70090263c43ee28c65e00062908d8517091a269c44f496884aa62a1a6711d  /tmp/mwccwrap.tar.gz" | sha256sum -c -

COPY mwccwrap.patch /tmp/

RUN mkdir -p /opt/mwccps1-r5 /tmp/cw /tmp/mwccwrap \
    && apt-get update && apt-get install -y --no-install-recommends gcc-mingw-w64-i686-win32 make patch p7zip-full \
    && 7z x -y -o/tmp/cw /tmp/cw.7z >/dev/null \
    && perl -e 'binmode STDIN; binmode STDOUT; while (read(STDIN, $s, 2352) == 2352) { print substr($s, ord(substr($s, 15, 1)) == 1 ? 16 : 24, 2048) }' < "/tmp/cw/CodeWarrior for PlayStation Release 5.iso" > /tmp/cw.iso \
    && 7z e -y -o/opt/mwccps1-r5 /tmp/cw.iso "CodeWarrior for PlayStation/bin/Plugins/Compiler/cc_mips.dll" "CodeWarrior for PlayStation/CW Release Notes/Licenses/CW License Agreement.txt" >/dev/null \
    && echo "d5451a45ab2ed27fdf5832ea641071b62f25157e3ff84e551f9202b4165d7bf8  /opt/mwccps1-r5/cc_mips.dll" | sha256sum -c - \
    && tar xzf /tmp/mwccwrap.tar.gz --no-same-owner --strip-components=1 -C /tmp/mwccwrap \
    && patch -d /tmp/mwccwrap -p1 --fuzz=0 < /tmp/mwccwrap.patch \
    && make -C /tmp/mwccwrap CC=i686-w64-mingw32-gcc-win32 \
    && cp -a /tmp/mwccwrap/mwccwrap.exe /tmp/mwccwrap/PluginLib2.dll /tmp/mwccwrap/PluginLib3.dll /tmp/mwccwrap/ASINTPPC.DLL /opt/mwccps1-r5/ \
    && cp -a /tmp/mwccwrap/LICENSE /opt/mwccps1-r5/mwccwrap-LICENSE \
    && apt-get purge -y --auto-remove gcc-mingw-w64-i686-win32 make patch p7zip-full \
    && rm -rf /var/lib/apt/lists/* /tmp/cw /tmp/cw.7z /tmp/cw.iso /tmp/mwccwrap /tmp/mwccwrap.tar.gz /tmp/mwccwrap.patch \
    && ls /opt/mwccps1-r5/cc_mips.dll /opt/mwccps1-r5/mwccwrap.exe

COPY mwccps1-wrapper.sh /usr/local/bin/mwccps1
RUN chmod +x /usr/local/bin/mwccps1

ENTRYPOINT ["/usr/local/bin/mwccps1"]

USER rebrew
