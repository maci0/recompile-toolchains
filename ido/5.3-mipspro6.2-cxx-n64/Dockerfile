# Generated from sources.json by generate.py — do not edit; run `make generate`.
# profile: ido-5.3-mipspro6.2-cxx

ARG BASE_IMAGE=rebrew/base:1.0

FROM ${BASE_IMAGE}

USER root

LABEL org.opencontainers.image.source="https://github.com/maci0/recompile-toolchains" \
      org.opencontainers.image.licenses="MIT" \
      org.opencontainers.image.title="rebrew IDO 5.3 with MIPSpro 6.2 C++ (N64)" \
      org.opencontainers.image.description="IDO 5.3 static recompile with the MIPSpro 6.2 EDG C++ front end"

RUN curl -fsSL --retry 3 --retry-all-errors -o /tmp/ido53.tar.gz \
        "https://github.com/decompals/ido-static-recomp/releases/download/v1.5/ido-5.3-recomp-linux.tar.gz" \
    && echo "dfe8a66686299d004cef1494454d059db7a95b2a83f3ccfcaccada2c2505a0dc  /tmp/ido53.tar.gz" | sha256sum -c -

RUN curl -fsSL --retry 3 --retry-all-errors -o /tmp/ido62-front-end.tar.gz \
        "https://github.com/decompals/ido-static-recomp/releases/download/v1.5/ido-6.2-recomp-linux.tar.gz" \
    && echo "fe26b784bc49baf88b636834c1fe0ba361096c7c213fd90ca9030f9f206d4aad  /tmp/ido62-front-end.tar.gz" | sha256sum -c -

RUN mkdir -p /opt/ido/5.3-mipspro6.2 \
    && tar xzf /tmp/ido53.tar.gz --no-same-owner -C /opt/ido/5.3-mipspro6.2 \
    && tar xzf /tmp/ido62-front-end.tar.gz --no-same-owner -C /opt/ido/5.3-mipspro6.2 edgcpfe \
    && rm /tmp/ido53.tar.gz /tmp/ido62-front-end.tar.gz \
    && ls /opt/ido/5.3-mipspro6.2/NCC /opt/ido/5.3-mipspro6.2/edgcpfe

COPY cc-wrapper.sh /usr/local/bin/cc
RUN chmod +x /usr/local/bin/cc

ENTRYPOINT ["/usr/local/bin/cc"]

USER rebrew
