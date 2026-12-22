# Generated from sources.json by generate.py — do not edit; run `make generate`.
# profile: prodg-3.9.3p

ARG BASE_IMAGE=rebrew/base:1.0

FROM ${BASE_IMAGE}

USER root

LABEL org.opencontainers.image.source="https://github.com/maci0/recompile-toolchains" \
      org.opencontainers.image.licenses="MIT" \
      org.opencontainers.image.title="rebrew ProDG 3.9.3p (GameCube)" \
      org.opencontainers.image.description="ProDG 3.9.3 patched by dbalatoni13 (GameCube, PE/x86_32) toolchain image"

RUN apt-get update \
    && apt-get install -y --no-install-recommends unzip \
    && rm -rf /var/lib/apt/lists/*

ENV SN_NGC_PATH='Z:\\opt\\prodg-3.9.3p'

RUN curl -fsSL --retry 3 --retry-all-errors -o /tmp/compilers.zip \
        "https://github.com/archaic-toolchains/dbalatoni13-compilers/releases/download/2026-12-23/compilers_20261205.zip" \
    && echo "a48a489de656b693913c917db20a247a1135325df1046ad8d591872d9436725f  /tmp/compilers.zip" | sha256sum -c -

RUN rm -rf /var/lib/apt/lists/* \
    && mkdir -p /opt/prodg-3.9.3p \
    && unzip -q /tmp/compilers.zip 'ProDG/3.9.3p/*' -d /tmp/prodg \
    && cp -a /tmp/prodg/ProDG/3.9.3p/. /opt/prodg-3.9.3p/ \
    && rm -rf /tmp/prodg /tmp/compilers.zip \
    && ls /opt/prodg-3.9.3p/ngccc.exe

COPY ngccc-wrapper.sh /usr/local/bin/ngccc
RUN chmod +x /usr/local/bin/ngccc

ENTRYPOINT ["/usr/local/bin/ngccc"]

USER rebrew
