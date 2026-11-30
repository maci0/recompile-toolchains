# Generated from sources.json by generate.py — do not edit; run `make generate`.
# profile: watcom-11.0-cxx

ARG BASE_IMAGE=rebrew/base:1.0

FROM ${BASE_IMAGE}

USER root

LABEL org.opencontainers.image.source="https://github.com/maci0/recompile-toolchains" \
      org.opencontainers.image.licenses="MIT" \
      org.opencontainers.image.title="rebrew Watcom C/C++ 11.0 (win32)" \
      org.opencontainers.image.description="Watcom C/C++ 11.0 (wcc386, PE/x86_32, wine/wibo) toolchain image"

ENV WATCOM=/opt/watcom-11.0-cxx \
    INCLUDE=/opt/watcom-11.0-cxx/h

RUN mkdir -p /opt/watcom-11.0-cxx /tmp/watcom && curl -fsSL --retry 3 --retry-all-errors -o /tmp/watcom/watcom.tar.gz \
        "https://github.com/archaic-toolchains/watcom1x/releases/download/2026-11-10/wcc11.0.tar.gz" \
    && echo "6ecbf03ad4d71285f5813c34a4f551720eec0dfb09996a7dda7cb591963df325  /tmp/watcom/watcom.tar.gz" | sha256sum -c -

RUN tar xzf /tmp/watcom/watcom.tar.gz --no-same-owner -C /opt/watcom-11.0-cxx \
    && rm -rf /tmp/watcom \
    && ls /opt/watcom-11.0-cxx/binnt/wpp386.exe

COPY wpp386-wrapper.sh /usr/local/bin/wpp386
RUN chmod +x /usr/local/bin/wpp386

ENTRYPOINT ["/usr/local/bin/wpp386"]

USER rebrew
