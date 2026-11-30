# Generated from sources.json by generate.py — do not edit; run `make generate`.
# profile: ido-4.1

ARG BASE_IMAGE=rebrew/base-noble:1.0

FROM ${BASE_IMAGE}

USER root

LABEL org.opencontainers.image.source="https://github.com/maci0/recompile-toolchains" \
      org.opencontainers.image.licenses="MIT" \
      org.opencontainers.image.title="rebrew IDO 4.1 (N64, qemu-irix-4.0)" \
      org.opencontainers.image.description="IDO 4.1 (SGI MIPS, N64 little-endian, IRIX binaries under qemu-irix-4.0) toolchain image"

RUN apt-get update \
    && apt-get install -y --no-install-recommends libglib2.0-0 python3 \
    && rm -rf /var/lib/apt/lists/*

RUN curl -fsSL --retry 3 --retry-all-errors -o /tmp/ido41.tar.gz \
        "https://github.com/archaic-toolchains/decompme-compilers/releases/download/2026-11-10/ido4.1.tar.gz" \
    && echo "16008087602fe1a39cdd7880a3c6987891ddb594cce4416670f2e96456e9b4d4  /tmp/ido41.tar.gz" | sha256sum -c -

RUN rm -rf /var/lib/apt/lists/* \
    && mkdir -p /opt/ido-4.1 \
    && tar xzf /tmp/ido41.tar.gz --no-same-owner -C /opt/ido-4.1 \
    && chmod -R a+rX /opt/ido-4.1 \
    && rm /tmp/ido41.tar.gz \
    && chmod +x /opt/ido-4.1/usr/bin/qemu-irix-4.0 \
    && qemu=/opt/ido-4.1/usr/bin/qemu-irix-4.0 \
    && printf '%s  %s\n' 877233f21ff0c4e017cc78ecfd2878a3e97f333c2cb660921f3229bae00a2f42 "$qemu" | sha256sum -c - \
    && printf '%b' '\0213\0275\0320\0354\0377\0377\0350\0133\0117\0377\0377\0110\0213\0215\0250\0350\0377\0377\0211\0101\0014\0351\0026\0001\0000\0000' | dd of="$qemu" bs=1 seek=$((0x6ee11)) conv=notrunc status=none \
    && printf '%s  %s\n' e7fbc55fdac568726197985cf33fa03f0024204e0e5ca00858dfd645a3396e94 "$qemu" | sha256sum -c - \
    && "$qemu" -version

COPY cc-wrapper.sh /usr/local/bin/cc
RUN chmod +x /usr/local/bin/cc

ENTRYPOINT ["/usr/local/bin/cc"]

USER rebrew
