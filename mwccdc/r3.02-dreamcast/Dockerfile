# Generated from sources.json by generate.py — do not edit; run `make generate`.
# profile: mwccdc-r3.02

ARG BASE_IMAGE=rebrew/base:1.0

FROM ${BASE_IMAGE}

USER root

LABEL org.opencontainers.image.source="https://github.com/maci0/recompile-toolchains" \
      org.opencontainers.image.licenses="MIT" \
      org.opencontainers.image.title="rebrew CodeWarrior R3.02 (Dreamcast)" \
      org.opencontainers.image.description="CodeWarrior for Dreamcast R3.02 (mwshc, PE/x86_32) toolchain image"

ENV REBREW_RUNNER=wibo

RUN curl -fsSL --retry 3 --retry-all-errors -o /tmp/cw.tar.gz \
        "https://github.com/archaic-toolchains/codewarrior-dreamcast/releases/download/2026-12-23/DC-GCC-CW.tar.gz" \
    && echo "c2f66e10758f5be47606d6d6a081d737b3d183ab9dfb166e01bc2b00792b135d  /tmp/cw.tar.gz" | sha256sum -c -

RUN mkdir -p /opt/mwccdc-r3.02 /tmp/cw \
    && tar xzf /tmp/cw.tar.gz --no-same-owner -C /tmp/cw CodeWarrior/SDK2.00/Tools/Command_Line_Tools/mwshc.exe CodeWarrior/SDK2.00/Tools/Command_Line_Tools/lmgr326b.dll CodeWarrior/SDK2.00/Tools/Command_Line_Tools/license.dat "CodeWarrior/SDK2.00/CW_Release_Notes/Licenses/CW_License_Agreement.txt" \
    && cp -a /tmp/cw/CodeWarrior/SDK2.00/Tools/Command_Line_Tools/mwshc.exe /tmp/cw/CodeWarrior/SDK2.00/Tools/Command_Line_Tools/lmgr326b.dll /tmp/cw/CodeWarrior/SDK2.00/Tools/Command_Line_Tools/license.dat /opt/mwccdc-r3.02/ \
    && cp -a "/tmp/cw/CodeWarrior/SDK2.00/CW_Release_Notes/Licenses/CW_License_Agreement.txt" /opt/mwccdc-r3.02/license.txt \
    && rm -rf /tmp/cw /tmp/cw.tar.gz \
    && ls /opt/mwccdc-r3.02/mwshc.exe /opt/mwccdc-r3.02/lmgr326b.dll /opt/mwccdc-r3.02/license.dat

COPY mwccdc-wrapper.sh /usr/local/bin/mwccdc
RUN chmod +x /usr/local/bin/mwccdc

ENTRYPOINT ["/usr/local/bin/mwccdc"]

USER rebrew
