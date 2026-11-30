# Generated from sources.json by generate.py — do not edit; run `make generate`.
# profile: gcc-2.8.1-snew-cxx

ARG BASE_IMAGE=rebrew/base:1.0

FROM ${BASE_IMAGE}

USER root

LABEL org.opencontainers.image.source="https://github.com/maci0/recompile-toolchains" \
      org.opencontainers.image.licenses="MIT" \
      org.opencontainers.image.title="rebrew GCC 2.8.1 SNEW C++ (N64)" \
      org.opencontainers.image.description="GCC 2.8.1 SNEW C++ (N64, PE/x86_32 + modern-asn64.py) toolchain image"

RUN apt-get update \
    && apt-get install -y --no-install-recommends g++ python3 binutils-mips-linux-gnu \
    && rm -rf /var/lib/apt/lists/*

ENV REBREW_RUNNER=wibo

RUN mkdir -p /opt/gcc-2.8.1-snew-cxx-n64 && curl -fsSL --retry 3 --retry-all-errors -o /opt/gcc-2.8.1-snew-cxx-n64/cc1n64.exe \
        "https://github.com/archaic-toolchains/sn64/releases/download/2026-11-10/cc1n64.exe" \
    && echo "d90df1028c46d826e37146dbcc3e3385f78c59e05a9ddd952daa94c9ad379d9c  /opt/gcc-2.8.1-snew-cxx-n64/cc1n64.exe" | sha256sum -c -

RUN curl -fsSL --retry 3 --retry-all-errors -o /opt/gcc-2.8.1-snew-cxx-n64/cc1pln64.exe \
        "https://github.com/archaic-toolchains/sn64/releases/download/2026-11-10/cc1pln64.exe" \
    && echo "85e3e9fa05640af67115279a992a616a1a1fec8cf56b2e58191196fbbc51853a  /opt/gcc-2.8.1-snew-cxx-n64/cc1pln64.exe" | sha256sum -c -

RUN curl -fsSL --retry 3 --retry-all-errors -o /opt/gcc-2.8.1-snew-cxx-n64/modern-asn64.py \
        "https://raw.githubusercontent.com/RocketRet/modern-asn64/20d21729ce6a2e7bc8a4a91ec9505cab0d6e50f9/modern-asn64.py" \
    && echo "7e6815e2c2c0ae0b4581ace1c5adab3d1d567f0fc729f674fc52bdd77e2240bc  /opt/gcc-2.8.1-snew-cxx-n64/modern-asn64.py" | sha256sum -c -

RUN rm -rf /var/lib/apt/lists/* \
    && chmod +x /opt/gcc-2.8.1-snew-cxx-n64/*.exe \
    && chmod +x /opt/gcc-2.8.1-snew-cxx-n64/modern-asn64.py

COPY cc-wrapper.sh /usr/local/bin/cc
RUN chmod +x /usr/local/bin/cc

ENTRYPOINT ["/usr/local/bin/cc"]

USER rebrew
