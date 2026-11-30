# Generated from sources.json by generate.py — do not edit; run `make generate`.
# profile: watcom-10.5a-cxx

ARG BASE_IMAGE=rebrew/base:1.0

FROM ${BASE_IMAGE}

USER root

LABEL org.opencontainers.image.source="https://github.com/maci0/recompile-toolchains" \
      org.opencontainers.image.licenses="MIT" \
      org.opencontainers.image.title="rebrew Watcom C/C++ 10.5a (win32)" \
      org.opencontainers.image.description="Watcom C/C++ 10.5a (wcc386, PE/x86_32, wine/wibo) toolchain image"

ENV WATCOM=/opt/watcom-10.5a-cxx \
    INCLUDE=/opt/watcom-10.5a-cxx/h

RUN mkdir -p /opt/watcom-10.5a-cxx /tmp/watcom && curl -fsSL --retry 3 --retry-all-errors -o /tmp/watcom/watcom.tar.gz \
        "https://github.com/archaic-toolchains/watcom1x/releases/download/2026-11-10/wcc10.5a.tar.gz" \
    && echo "fd82fd36594f1f1333d2b8a4b87956c1dfaacd2c9b3535db556bcf482f81adab  /tmp/watcom/watcom.tar.gz" | sha256sum -c -

RUN tar xzf /tmp/watcom/watcom.tar.gz --no-same-owner -C /opt/watcom-10.5a-cxx \
    && rm -rf /tmp/watcom \
    && ls /opt/watcom-10.5a-cxx/binnt/wpp386.exe

COPY wpp386-wrapper.sh /usr/local/bin/wpp386
RUN chmod +x /usr/local/bin/wpp386

ENTRYPOINT ["/usr/local/bin/wpp386"]

USER rebrew
