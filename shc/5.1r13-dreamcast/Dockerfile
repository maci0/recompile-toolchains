# Generated from sources.json by generate.py — do not edit; run `make generate`.
# profile: shc-5.1r13

ARG BASE_IMAGE=rebrew/base:1.0

FROM ${BASE_IMAGE}

USER root

LABEL org.opencontainers.image.source="https://github.com/maci0/recompile-toolchains" \
      org.opencontainers.image.licenses="MIT" \
      org.opencontainers.image.title="rebrew SHC 5.1r13 (Dreamcast)" \
      org.opencontainers.image.description="SHC 5.1r13 (Hitachi SuperH, Dreamcast, PE/x86_32) toolchain image"

RUN apt-get update \
    && apt-get install -y --no-install-recommends cpp dos2unix python3 \
    && rm -rf /var/lib/apt/lists/*

RUN curl -fsSL --retry 3 --retry-all-errors -o /tmp/shc.tar.gz \
        "https://github.com/archaic-toolchains/decompme-compilers/releases/download/2026-11-10/shc-v5.1r13.tar.gz" \
    && echo "0da9982adc576171d93ceeeedff15c946fc570b0473e39b388e18d9e4ee1427a  /tmp/shc.tar.gz" | sha256sum -c -

RUN mkdir -p /opt/shc-5.1r13 && curl -fsSL --retry 3 --retry-all-errors -o /opt/shc-5.1r13/rof2elf.py \
        "https://gist.githubusercontent.com/Mc-muffin/c2d3f30e50c5c5749f994973441c503a/raw/18fbf1a19bd720d02774ed634b00b0508eaf474c/rof2elf.py" \
    && echo "f5a52b69b619e206172da4dc74182ecc97eeac5dcfcf5466c537af5ea6310821  /opt/shc-5.1r13/rof2elf.py" | sha256sum -c -

RUN tar xzf /tmp/shc.tar.gz --no-same-owner -C /opt/shc-5.1r13 \
    && rm /tmp/shc.tar.gz \
    && chmod +x /opt/shc-5.1r13/rof2elf.py /opt/shc-5.1r13/bin/*.exe \
    && ls /opt/shc-5.1r13/bin/shc.exe \
    && rm -rf /var/lib/apt/lists/*

COPY shc-wrapper.sh /usr/local/bin/shc
RUN chmod +x /usr/local/bin/shc

ENTRYPOINT ["/usr/local/bin/shc"]

USER rebrew
