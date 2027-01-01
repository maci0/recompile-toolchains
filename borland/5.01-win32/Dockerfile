# Generated from sources.json by generate.py — do not edit; run `make generate`.
# profile: borland-5.01

ARG BASE_IMAGE=rebrew/base:1.0

FROM ${BASE_IMAGE}

USER root

LABEL org.opencontainers.image.source="https://github.com/maci0/recompile-toolchains" \
      org.opencontainers.image.licenses="MIT" \
      org.opencontainers.image.title="rebrew Borland C++ 5.01 (win32, wine)" \
      org.opencontainers.image.description="Borland C++ 5.01 (win32, wine) toolchain image"

RUN apt-get update \
    && apt-get install -y --no-install-recommends libarchive-tools \
    && rm -rf /var/lib/apt/lists/*

RUN curl -fsSL --retry 3 --retry-all-errors -o /tmp/BCD501_R1C.ISO \
        "https://archive.org/download/borlandcppdevsuite5.01/BCD501_R1C.ISO" \
    && echo "bf55d0e6f0d4e4ed6772c2571ac7c7a2c7dfd54563132ee5d400409fa64d3228  /tmp/BCD501_R1C.ISO" | sha256sum -c -

RUN mkdir -p /opt/bcc501 \
    && bsdtar -xf /tmp/BCD501_R1C.ISO --no-same-owner -C /opt/bcc501 --strip-components 1 BC5/BIN BC5/INCLUDE BC5/LIB \
    && rm /tmp/BCD501_R1C.ISO /opt/bcc501/BIN/BCC32.CFG \
    && chmod -R a+rX /opt/bcc501 \
    && ls /opt/bcc501/BIN/BCC32.EXE

COPY bcc-wrapper.sh /usr/local/bin/bcc
RUN chmod +x /usr/local/bin/bcc

ENTRYPOINT ["/usr/local/bin/bcc"]

USER rebrew
