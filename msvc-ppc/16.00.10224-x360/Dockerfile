# Generated from sources.json by generate.py — do not edit; run `make generate`.
# profile: msvc-ppc-16.00.10224

ARG BASE_IMAGE=rebrew/base:1.0

FROM ${BASE_IMAGE}

USER root

LABEL org.opencontainers.image.source="https://github.com/maci0/recompile-toolchains" \
      org.opencontainers.image.licenses="MIT" \
      org.opencontainers.image.title="rebrew MSVC PPC 16.00.10224 (Xbox 360)" \
      org.opencontainers.image.description="MSVC for Xbox 360 (PowerPC, 16.00.10224.00, PE/x86_32) toolchain image"

RUN apt-get update \
    && apt-get install -y --no-install-recommends unzip \
    && rm -rf /var/lib/apt/lists/*

RUN curl -fsSL --retry 3 --retry-all-errors -o /tmp/compilers.zip \
        "https://github.com/archaic-toolchains/decompdev-compilers/releases/download/2026-12-23/compilers_20260305.zip" \
    && echo "5aeceac95730b4dd5972cd59ace037e3c929eee5a0f01c672a4a68f0fc195c33  /tmp/compilers.zip" | sha256sum -c -

RUN rm -rf /var/lib/apt/lists/* \
    && mkdir -p /opt/msvc-ppc-16.00.10224 \
    && unzip -q /tmp/compilers.zip 'X360/16.00.10224.00/*' -d /tmp/x360 \
    && cp -a /tmp/x360/X360/16.00.10224.00/. /opt/msvc-ppc-16.00.10224/ \
    && rm -rf /tmp/x360 /tmp/compilers.zip \
    && ls /opt/msvc-ppc-16.00.10224/cl.exe

COPY cl-wrapper.sh /usr/local/bin/cl
RUN chmod +x /usr/local/bin/cl

ENTRYPOINT ["/usr/local/bin/cl"]

USER rebrew
