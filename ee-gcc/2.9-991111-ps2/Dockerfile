# Generated from sources.json by generate.py — do not edit; run `make generate`.
# profile: ee-gcc-2.9-991111

ARG BASE_IMAGE=rebrew/base:1.0

FROM ${BASE_IMAGE}

USER root

LABEL org.opencontainers.image.source="https://github.com/maci0/recompile-toolchains" \
      org.opencontainers.image.licenses="MIT" \
      org.opencontainers.image.title="rebrew EE-GCC 2.9-991111 (PS2)" \
      org.opencontainers.image.description="EE-GCC 2.9-991111 (PS2 Emotion Engine, native i386) toolchain image"

RUN curl -fsSL --retry 3 --retry-all-errors -o /tmp/ee-gcc.tar.xz \
        "https://github.com/archaic-toolchains/decompme-compilers/releases/download/2026-11-10/ee-gcc2.9-991111.tar.xz" \
    && echo "99cb5db603cd985b50fc6851157020ad69489f2227309ccf825bd43ac7bc19dd  /tmp/ee-gcc.tar.xz" | sha256sum -c -

RUN mkdir -p /opt/ee-gcc-2.9-991111 \
    && tar xJf /tmp/ee-gcc.tar.xz --no-same-owner -C /opt/ee-gcc-2.9-991111 \
    && rm /tmp/ee-gcc.tar.xz \
    && chmod +x /opt/ee-gcc-2.9-991111/bin/ee-gcc \
    && /opt/ee-gcc-2.9-991111/bin/ee-gcc --version

COPY ee-gcc-wrapper.sh /usr/local/bin/ee-gcc
RUN chmod +x /usr/local/bin/ee-gcc

ENTRYPOINT ["/usr/local/bin/ee-gcc"]

USER rebrew
