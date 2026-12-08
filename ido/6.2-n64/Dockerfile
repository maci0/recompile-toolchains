# Generated from sources.json by generate.py — do not edit; run `make generate`.
# profile: ido-6.2

ARG BASE_IMAGE=rebrew/base:1.0

FROM ${BASE_IMAGE}

USER root

LABEL org.opencontainers.image.source="https://github.com/maci0/recompile-toolchains" \
      org.opencontainers.image.licenses="MIT" \
      org.opencontainers.image.title="rebrew IDO 6.2 (MIPS, N64)" \
      org.opencontainers.image.description="IDO 6.2 reimplementation (MIPS big-endian) toolchain image"

RUN curl -fsSL --retry 3 --retry-all-errors -o /tmp/ido62.tar.gz \
        "https://github.com/decompals/ido-static-recomp/releases/download/v1.5/ido-6.2-recomp-linux.tar.gz" \
    && echo "fe26b784bc49baf88b636834c1fe0ba361096c7c213fd90ca9030f9f206d4aad  /tmp/ido62.tar.gz" | sha256sum -c -

RUN mkdir -p /opt/ido/6.2 \
    && tar xzf /tmp/ido62.tar.gz --no-same-owner -C /opt/ido/6.2 \
    && rm /tmp/ido62.tar.gz \
    && chmod +x /opt/ido/6.2/cc

COPY cc-wrapper.sh /usr/local/bin/cc
RUN chmod +x /usr/local/bin/cc

ENTRYPOINT ["/usr/local/bin/cc"]

USER rebrew
