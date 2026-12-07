# Generated from sources.json by generate.py — do not edit; run `make generate`.
# profile: borland-5.0

ARG BASE_IMAGE=rebrew/base:1.0

FROM ${BASE_IMAGE}

USER root

LABEL org.opencontainers.image.source="https://github.com/maci0/recompile-toolchains" \
      org.opencontainers.image.licenses="MIT" \
      org.opencontainers.image.title="rebrew Borland C++ 5.0 (win32, wine)" \
      org.opencontainers.image.description="Borland C++ 5.0 (win32, wine) toolchain image"

RUN apt-get update \
    && apt-get install -y --no-install-recommends libarchive-tools \
    && rm -rf /var/lib/apt/lists/*

RUN curl -fsSL --retry 3 --retry-all-errors -o /tmp/bcd50r1.iso \
        "https://archive.org/download/bcd50r1/bcd50r1.iso" \
    && echo "f73d9ab93ecdeeb5a1c53e4a60c932cea7ec53f99e1f975ef60eac576a0045dc  /tmp/bcd50r1.iso" | sha256sum -c -

RUN mkdir -p /opt/bcc50 \
    && bsdtar -xf /tmp/bcd50r1.iso --no-same-owner -C /opt/bcc50 --strip-components 1 BC5/BIN BC5/INCLUDE BC5/LIB \
    && rm /tmp/bcd50r1.iso /opt/bcc50/BIN/BCC32.CFG \
    && chmod -R a+rX /opt/bcc50 \
    && ls /opt/bcc50/BIN/BCC32.EXE

COPY bcc-wrapper.sh /usr/local/bin/bcc
RUN chmod +x /usr/local/bin/bcc

ENTRYPOINT ["/usr/local/bin/bcc"]

USER rebrew
