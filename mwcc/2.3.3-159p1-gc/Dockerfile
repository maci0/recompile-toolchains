# Generated from sources.json by generate.py — do not edit; run `make generate`.
# profile: mwcc-2.3.3-159p1

ARG BASE_IMAGE=rebrew/base:1.0

FROM ${BASE_IMAGE}

USER root

LABEL org.opencontainers.image.source="https://github.com/maci0/recompile-toolchains" \
      org.opencontainers.image.licenses="MIT" \
      org.opencontainers.image.title="rebrew MWCC 2.3.3-159p1 (GameCube)" \
      org.opencontainers.image.description="MWCC 2.3.3-159p1 (CodeWarrior GameCube, PE/x86_32) toolchain image"

RUN apt-get update \
    && apt-get install -y --no-install-recommends unzip \
    && rm -rf /var/lib/apt/lists/*

RUN curl -fsSL --retry 3 --retry-all-errors -o /tmp/compilers.zip \
        "https://github.com/archaic-toolchains/decompdev-compilers/releases/download/2026-11-10/compilers_20251015.zip" \
    && echo "491cb62317c7f3669ac283ae159e82e3c97a5713b78299571ba4cf023dc7e95e  /tmp/compilers.zip" | sha256sum -c -

RUN rm -rf /var/lib/apt/lists/* \
    && mkdir -p /opt/mwcc-2.3.3-159p1 \
    && unzip -q /tmp/compilers.zip 'GC/1.1p1/*' -d /tmp/x \
    && cp -a /tmp/x/GC/1.1p1/. /opt/mwcc-2.3.3-159p1/ \
    && rm -rf /tmp/x /tmp/compilers.zip \
    && ls /opt/mwcc-2.3.3-159p1/mwcceppc.exe

COPY mwcceppc-wrapper.sh /usr/local/bin/mwcceppc
RUN chmod +x /usr/local/bin/mwcceppc

ENTRYPOINT ["/usr/local/bin/mwcceppc"]

USER rebrew
