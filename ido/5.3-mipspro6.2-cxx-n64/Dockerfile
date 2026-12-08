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
        "https://github.com/decompals/ido-static-recomp/releases/download/v1.4/ido-5.3-recomp-linux.tar.gz" \
    && echo "177080feb12af5f37f0ddb066ca4443fb7708ba94c30c9346f01b35321c5292b  /tmp/ido53.tar.gz" | sha256sum -c -

RUN curl -fsSL --retry 3 --retry-all-errors -o /tmp/ido62-front-end.tar.gz \
        "https://github.com/decompals/ido-static-recomp/releases/download/v1.4/ido-6.2-recomp-linux.tar.gz" \
    && echo "132110ecda20af0ff198f8a87eba2d966bea34ec5ed24c52b2c260a47d3bb88c  /tmp/ido62-front-end.tar.gz" | sha256sum -c -

RUN mkdir -p /opt/ido/5.3-mipspro6.2 \
    && tar xzf /tmp/ido53.tar.gz --no-same-owner -C /opt/ido/5.3-mipspro6.2 \
    && tar xzf /tmp/ido62-front-end.tar.gz --no-same-owner -C /opt/ido/5.3-mipspro6.2 \
    && rm /tmp/ido53.tar.gz /tmp/ido62-front-end.tar.gz \
    && ls /opt/ido/5.3-mipspro6.2/NCC /opt/ido/5.3-mipspro6.2/edgcpfe

COPY cc-wrapper.sh /usr/local/bin/cc
RUN chmod +x /usr/local/bin/cc

ENTRYPOINT ["/usr/local/bin/cc"]

USER rebrew
