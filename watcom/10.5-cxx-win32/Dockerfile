# Generated from sources.json by generate.py — do not edit; run `make generate`.
# profile: watcom-10.5-cxx

ARG BASE_IMAGE=rebrew/base:1.0

FROM ${BASE_IMAGE}

USER root

LABEL org.opencontainers.image.source="https://github.com/maci0/recompile-toolchains" \
      org.opencontainers.image.licenses="MIT" \
      org.opencontainers.image.title="rebrew Watcom C/C++ 10.5 (win32)" \
      org.opencontainers.image.description="Watcom C/C++ 10.5 (wcc386, PE/x86_32, wine/wibo) toolchain image"

ENV WATCOM=/opt/watcom-10.5-cxx \
    INCLUDE=/opt/watcom-10.5-cxx/h

RUN mkdir -p /opt/watcom-10.5-cxx /tmp/watcom && curl -fsSL --retry 3 --retry-all-errors -o /tmp/watcom/watcom.tar.gz \
        "https://github.com/archaic-toolchains/watcom1x/releases/download/2026-11-10/wcc10.5.tar.gz" \
    && echo "70acc3b4b4729e44c149b53553a3c35aa4070ed34d6790b034273506d5c5b3fb  /tmp/watcom/watcom.tar.gz" | sha256sum -c -

RUN tar xzf /tmp/watcom/watcom.tar.gz --no-same-owner -C /opt/watcom-10.5-cxx \
    && rm -rf /tmp/watcom \
    && ls /opt/watcom-10.5-cxx/binnt/wpp386.exe

COPY wpp386-wrapper.sh /usr/local/bin/wpp386
RUN chmod +x /usr/local/bin/wpp386

ENTRYPOINT ["/usr/local/bin/wpp386"]

USER rebrew
