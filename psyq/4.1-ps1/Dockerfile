# Generated from sources.json by generate.py — do not edit; run `make generate`.
# profile: psyq-4.1

ARG BASE_IMAGE=rebrew/base:1.0

FROM ${BASE_IMAGE}

USER root

LABEL org.opencontainers.image.source="https://github.com/maci0/recompile-toolchains" \
      org.opencontainers.image.licenses="MIT" \
      org.opencontainers.image.title="rebrew PSY-Q 4.1 (PS1)" \
      org.opencontainers.image.description="PSY-Q 4.1 (CC1PSX + ASPSX pipeline + obj parser, PE/x86_32) toolchain image"

RUN apt-get update \
    && apt-get install -y --no-install-recommends cpp dos2unix \
    && rm -rf /var/lib/apt/lists/*

ENV PSYQ_ROOT=/opt/psyq-4.1 \
    REBREW_RUNNER=wibo

RUN curl -fsSL --retry 3 --retry-all-errors -o /tmp/psyq.tar.gz \
        "https://github.com/archaic-toolchains/psyq/releases/download/2026-11-10/psyq4.1.tar.gz" \
    && echo "2a2650ceb5eaa73fdc581bec4a85ccaa6ff9eeea8a4810be25a638f3cd2ebac4  /tmp/psyq.tar.gz" | sha256sum -c -

RUN curl -fsSL --retry 3 --retry-all-errors -o /tmp/parser.tar.gz \
        "https://github.com/archaic-toolchains/decompme-compilers/releases/download/2026-11-10/psyq-obj-parser.tar.gz" \
    && echo "353495f13f6756773cd905ba3a0743843232f95719e306fc6ee56cbf7d731a3e  /tmp/parser.tar.gz" | sha256sum -c -

RUN rm -rf /var/lib/apt/lists/* \
    && mkdir -p /opt/psyq-4.1 \
    && tar xzf /tmp/psyq.tar.gz --no-same-owner --strip-components=1 -C /opt/psyq-4.1 \
    && rm /tmp/psyq.tar.gz \
    && ls /opt/psyq-4.1/CC1PSX.EXE \
    && tar xzf /tmp/parser.tar.gz --no-same-owner -C /opt/psyq-4.1 \
    && rm /tmp/parser.tar.gz \
    && chmod +x /opt/psyq-4.1/psyq-obj-parser

COPY cc-wrapper.sh /usr/local/bin/cc
RUN chmod +x /usr/local/bin/cc

ENTRYPOINT ["/usr/local/bin/cc"]

USER rebrew
