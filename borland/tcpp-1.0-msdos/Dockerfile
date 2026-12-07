# Generated from sources.json by generate.py — do not edit; run `make generate`.
# profile: borland-tcpp-1.0

ARG BASE_IMAGE=rebrew/base:1.0

FROM ${BASE_IMAGE}

USER root

LABEL org.opencontainers.image.source="https://github.com/maci0/recompile-toolchains" \
      org.opencontainers.image.licenses="MIT" \
      org.opencontainers.image.title="rebrew Turbo C++ 1.0 (16-bit, DOSBox)" \
      org.opencontainers.image.description="Turbo C++ 1.0 16-bit DOS compiler image"

RUN curl -fsSL --retry 3 --retry-all-errors -o /tmp/dos-compilers.tar.gz \
        "https://codeload.github.com/davidly/dos_compilers/tar.gz/8742e639c09da93f002437246f2a30a29948a930" \
    && echo "76b27da2be16c2a7f9bb9715b88556f2dbc983e7ade5d012040efecd73642914  /tmp/dos-compilers.tar.gz" | sha256sum -c -

RUN mkdir -p /opt/borland-tcpp-1.0 \
    && tar xzf /tmp/dos-compilers.tar.gz --no-same-owner --strip-components=2 -C /opt/borland-tcpp-1.0 'dos_compilers-8742e639c09da93f002437246f2a30a29948a930/Borland Turbo C++ v1' \
    && rm /tmp/dos-compilers.tar.gz \
    && ls /opt/borland-tcpp-1.0/BIN/TCC.EXE

COPY tcc-wrapper.sh /usr/local/bin/tcc
RUN chmod +x /usr/local/bin/tcc

ENTRYPOINT ["/usr/local/bin/tcc"]

USER rebrew
