# Generated from sources.json by generate.py — do not edit; run `make generate`.
# profile: gcc-2.8.1-psx

ARG BASE_IMAGE=rebrew/base:1.0

FROM ${BASE_IMAGE}

USER root

LABEL org.opencontainers.image.source="https://github.com/maci0/recompile-toolchains" \
      org.opencontainers.image.licenses="MIT" \
      org.opencontainers.image.title="rebrew GCC 2.8.1-psx (PS1)" \
      org.opencontainers.image.description="GCC 2.8.1-psx (psx flavour, decompals/old-gcc prebuilt, native x86_64) toolchain image"

RUN apt-get update \
    && apt-get install -y --no-install-recommends binutils-mipsel-linux-gnu \
    && rm -rf /var/lib/apt/lists/*

RUN curl -fsSL --retry 3 --retry-all-errors -o /tmp/gcc.tar.gz \
        "https://github.com/decompals/old-gcc/releases/download/0.17/gcc-2.8.1-psx.tar.gz" \
    && echo "f6f6e883942d4d3289d048236c672e71ed410e546aaae8ff655952f1567e1be0  /tmp/gcc.tar.gz" | sha256sum -c -

RUN rm -rf /var/lib/apt/lists/* \
    && mkdir -p /opt/gcc-2.8.1-psx /opt/cross/bin /opt/cross/lib/gcc-lib/mips-sony-psx/2.8.1 \
    && tar xzf /tmp/gcc.tar.gz --no-same-owner -C /opt/gcc-2.8.1-psx \
    && rm /tmp/gcc.tar.gz \
    && chmod +x /opt/gcc-2.8.1-psx/gcc \
    && cp /opt/gcc-2.8.1-psx/cc1 /opt/gcc-2.8.1-psx/cc1plus /opt/gcc-2.8.1-psx/cpp /opt/cross/lib/gcc-lib/mips-sony-psx/2.8.1/ \
    && cp /opt/gcc-2.8.1-psx/gcc /opt/cross/bin/gcc \
    && cp /opt/gcc-2.8.1-psx/g++ /opt/cross/bin/g++ \
    && ln -s /usr/bin/mipsel-linux-gnu-as /opt/cross/lib/gcc-lib/mips-sony-psx/2.8.1/as \
    && ln -s /usr/bin/mipsel-linux-gnu-ld /opt/cross/lib/gcc-lib/mips-sony-psx/2.8.1/ld \
    && /opt/cross/bin/gcc --version

COPY gcc-wrapper.sh /usr/local/bin/gcc
RUN chmod +x /usr/local/bin/gcc

ENTRYPOINT ["/usr/local/bin/gcc"]

USER rebrew
