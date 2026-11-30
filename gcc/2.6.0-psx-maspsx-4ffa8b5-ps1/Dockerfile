# Generated from sources.json by generate.py — do not edit; run `make generate`.
# profile: gcc-2.6.0-psx-maspsx-4ffa8b5

ARG BASE_IMAGE=rebrew/base:1.0

FROM ${BASE_IMAGE}

USER root

LABEL org.opencontainers.image.source="https://github.com/maci0/recompile-toolchains" \
      org.opencontainers.image.licenses="MIT" \
      org.opencontainers.image.title="rebrew GCC 2.6.0-psx (PS1) + maspsx 4ffa8b5" \
      org.opencontainers.image.description="GCC 2.6.0-psx (psx flavour, decompals/old-gcc prebuilt, native x86_64) toolchain image with maspsx 4ffa8b5"

RUN apt-get update \
    && apt-get install -y --no-install-recommends binutils-mipsel-linux-gnu python3 \
    && rm -rf /var/lib/apt/lists/*

RUN curl -fsSL --retry 3 --retry-all-errors -o /tmp/gcc.tar.gz \
        "https://github.com/decompals/old-gcc/releases/download/0.17/gcc-2.6.0-psx.tar.gz" \
    && echo "358dac949f0f566af9c6af93bba0d4ac04d56ca9df80c58bd66d81bbb50deceb  /tmp/gcc.tar.gz" | sha256sum -c -

RUN curl -fsSL --retry 3 --retry-all-errors -o /tmp/maspsx.tar.gz \
        "https://codeload.github.com/mkst/maspsx/tar.gz/4ffa8b5106f9780d5d4aa7609f184949433ddbbc" \
    && echo "c9d007c88bd2ac7f63ba65e8b7b07732a2b06034eba55b41c3ccfaacc926f464  /tmp/maspsx.tar.gz" | sha256sum -c -

RUN rm -rf /var/lib/apt/lists/* \
    && mkdir -p /opt/gcc-2.6.0-psx /opt/cross/bin /opt/cross/lib/gcc-lib/mips-sony-psx/2.6.0 \
    && tar xzf /tmp/gcc.tar.gz --no-same-owner -C /opt/gcc-2.6.0-psx \
    && rm /tmp/gcc.tar.gz \
    && chmod +x /opt/gcc-2.6.0-psx/gcc \
    && cp /opt/gcc-2.6.0-psx/cc1 /opt/gcc-2.6.0-psx/cc1plus /opt/gcc-2.6.0-psx/cpp /opt/cross/lib/gcc-lib/mips-sony-psx/2.6.0/ \
    && cp /opt/gcc-2.6.0-psx/gcc /opt/cross/bin/gcc \
    && cp /opt/gcc-2.6.0-psx/g++ /opt/cross/bin/g++ \
    && mkdir -p /opt/maspsx \
    && tar xzf /tmp/maspsx.tar.gz --no-same-owner --strip-components=1 -C /opt/maspsx \
    && rm /tmp/maspsx.tar.gz \
    && printf '%s\n' '#!/bin/sh' 'exec python3 /opt/maspsx/maspsx.py --run-assembler "$@"' > /opt/cross/lib/gcc-lib/mips-sony-psx/2.6.0/as \
    && chmod +x /opt/cross/lib/gcc-lib/mips-sony-psx/2.6.0/as \
    && ln -s /usr/bin/mipsel-linux-gnu-ld /opt/cross/lib/gcc-lib/mips-sony-psx/2.6.0/ld \
    && /opt/cross/bin/gcc --version

COPY gcc-wrapper.sh /usr/local/bin/gcc
RUN chmod +x /usr/local/bin/gcc

ENTRYPOINT ["/usr/local/bin/gcc"]

USER rebrew
