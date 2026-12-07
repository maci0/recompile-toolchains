# Generated from sources.json by generate.py — do not edit; run `make generate`.
# profile: quickc-2.51

ARG BASE_IMAGE=rebrew/base:1.0

FROM ${BASE_IMAGE}

USER root

LABEL org.opencontainers.image.source="https://github.com/maci0/recompile-toolchains" \
      org.opencontainers.image.licenses="MIT" \
      org.opencontainers.image.title="rebrew Microsoft QuickC 2.51 (16-bit, DOSBox)" \
      org.opencontainers.image.description="Microsoft QuickC 2.51 16-bit DOS compiler image"

RUN curl -fsSL --retry 3 --retry-all-errors -o /tmp/dos-compilers.tar.gz \
        "https://codeload.github.com/davidly/dos_compilers/tar.gz/8742e639c09da93f002437246f2a30a29948a930" \
    && echo "76b27da2be16c2a7f9bb9715b88556f2dbc983e7ade5d012040efecd73642914  /tmp/dos-compilers.tar.gz" | sha256sum -c -

RUN mkdir -p /opt/quickc-2.51 \
    && tar xzf /tmp/dos-compilers.tar.gz --no-same-owner --strip-components=2 -C /opt/quickc-2.51 'dos_compilers-8742e639c09da93f002437246f2a30a29948a930/Microsoft QuickC v251' \
    && rm /tmp/dos-compilers.tar.gz \
    && ls /opt/quickc-2.51/BIN/QCL.EXE

COPY quickc-wrapper.sh /usr/local/bin/quickc
RUN chmod +x /usr/local/bin/quickc

ENTRYPOINT ["/usr/local/bin/quickc"]

USER rebrew
