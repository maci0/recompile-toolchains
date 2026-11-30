# Generated from sources.json by generate.py — do not edit; run `make generate`.
# profile: ee-gcc-2.9-991111-01-dtls13010

ARG BASE_IMAGE=rebrew/base:1.0

FROM ${BASE_IMAGE}

USER root

LABEL org.opencontainers.image.source="https://github.com/maci0/recompile-toolchains" \
      org.opencontainers.image.licenses="MIT" \
      org.opencontainers.image.title="rebrew EE-GCC 2.9-991111-01-dtls13010 (PS2)" \
      org.opencontainers.image.description="EE-GCC 2.9-991111-01-dtls13010 (PS2 Emotion Engine, native i386) toolchain image"

RUN curl -fsSL --retry 3 --retry-all-errors -o /tmp/compiler.tar.gz \
        "https://github.com/archaic-toolchains/decompme-compilers/releases/download/2026-11-10/ee-gcc2.9-991111-01-dtls13010.tar.gz" \
    && echo "3ab52a7ea962100f2a7df3e04d3e7a758aad669eb365251682e769b755d9d586  /tmp/compiler.tar.gz" | sha256sum -c -

RUN mkdir -p /opt/ee-gcc-2.9-991111-01-dtls13010 \
    && tar xzf /tmp/compiler.tar.gz --no-same-owner -C /opt/ee-gcc-2.9-991111-01-dtls13010 \
    && rm /tmp/compiler.tar.gz \
    && ls /opt/ee-gcc-2.9-991111-01-dtls13010/bin/ee-gcc

COPY ee-gcc-wrapper.sh /usr/local/bin/ee-gcc
RUN chmod +x /usr/local/bin/ee-gcc

ENTRYPOINT ["/usr/local/bin/ee-gcc"]

USER rebrew
