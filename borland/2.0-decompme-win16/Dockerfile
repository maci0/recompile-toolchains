# Generated from sources.json by generate.py — do not edit; run `make generate`.
# profile: borland-2.0-decompme

ARG BASE_IMAGE=rebrew/base:1.0

FROM ${BASE_IMAGE}

USER root

LABEL org.opencontainers.image.source="https://github.com/maci0/recompile-toolchains" \
      org.opencontainers.image.licenses="MIT" \
      org.opencontainers.image.title="rebrew Borland C++ 2.0 (decomp.me repack)" \
      org.opencontainers.image.description="Borland C++ 2.0 (decomp.me preservation repack, 16-bit DOS, DOSBox) toolchain image"

RUN mkdir -p /opt/bcc2.0dm /tmp/bcc && curl -fsSL --retry 3 --retry-all-errors -o /tmp/bcc/bcc.tar.gz \
        "https://github.com/archaic-toolchains/decompme-compilers/releases/download/2026-11-10/bcc2.0.tar.gz" \
    && echo "6a8bb50e1d390e05ea8ef5ea076035eadda32eb1640b5b802538f2c3933565c3  /tmp/bcc/bcc.tar.gz" | sha256sum -c -

RUN tar xzf /tmp/bcc/bcc.tar.gz --no-same-owner -C /opt/bcc2.0dm \
    && rm -rf /tmp/bcc \
    && ls /opt/bcc2.0dm/bin/bcc.exe

COPY bcc-wrapper.sh /usr/local/bin/bcc
RUN chmod +x /usr/local/bin/bcc

ENTRYPOINT ["/usr/local/bin/bcc"]

USER rebrew
