# Generated from sources.json by generate.py — do not edit; run `make generate`.
# profile: shc-5.0r26

ARG BASE_IMAGE=rebrew/base:1.0

FROM ${BASE_IMAGE}

USER root

LABEL org.opencontainers.image.source="https://github.com/maci0/recompile-toolchains" \
      org.opencontainers.image.licenses="MIT" \
      org.opencontainers.image.title="rebrew SHC 5.0r26 (Dreamcast)" \
      org.opencontainers.image.description="SHC 5.0r26 (Hitachi SuperH, Dreamcast, PE/x86_32) toolchain image"

RUN apt-get update \
    && apt-get install -y --no-install-recommends cpp dos2unix python3 \
    && rm -rf /var/lib/apt/lists/*

RUN curl -fsSL --retry 3 --retry-all-errors -o /tmp/shc.tar.gz \
        "https://github.com/archaic-toolchains/decompme-compilers/releases/download/2026-11-10/shc-v5.0r26.tar.gz" \
    && echo "a065c9b6bfe60af986c72c2d863b0b067fe839605b1131460ff786a8e0badc0d  /tmp/shc.tar.gz" | sha256sum -c -

RUN mkdir -p /opt/shc-5.0r26 && curl -fsSL --retry 3 --retry-all-errors -o /opt/shc-5.0r26/rof2elf.py \
        "https://gist.githubusercontent.com/Mc-muffin/c2d3f30e50c5c5749f994973441c503a/raw/18fbf1a19bd720d02774ed634b00b0508eaf474c/rof2elf.py" \
    && echo "f5a52b69b619e206172da4dc74182ecc97eeac5dcfcf5466c537af5ea6310821  /opt/shc-5.0r26/rof2elf.py" | sha256sum -c -

RUN rm -rf /var/lib/apt/lists/* \
    && tar xzf /tmp/shc.tar.gz --no-same-owner -C /opt/shc-5.0r26 \
    && rm /tmp/shc.tar.gz \
    && chmod +x /opt/shc-5.0r26/rof2elf.py /opt/shc-5.0r26/bin/* \
    && ls /opt/shc-5.0r26/bin/shc.exe

COPY shc-wrapper.sh /usr/local/bin/shc
RUN chmod +x /usr/local/bin/shc

ENTRYPOINT ["/usr/local/bin/shc"]

USER rebrew
