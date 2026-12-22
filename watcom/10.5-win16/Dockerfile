# Generated from sources.json by generate.py — do not edit; run `make generate`.
# profile: watcom-10.5-win16

ARG BASE_IMAGE=rebrew/base:1.0

FROM ${BASE_IMAGE}

USER root

LABEL org.opencontainers.image.source="https://github.com/maci0/recompile-toolchains" \
      org.opencontainers.image.licenses="MIT" \
      org.opencontainers.image.title="rebrew Watcom C/C++ 10.5 CD (win16)" \
      org.opencontainers.image.description="Watcom C/C++ 10.5 CD (wcc, 16-bit, with LIB286 runtime and Windows import libraries, wibo) toolchain image"

RUN apt-get update \
    && apt-get install -y --no-install-recommends libarchive-tools \
    && rm -rf /var/lib/apt/lists/*

ENV WATCOM=Z:\\opt\\watcom-10.5-cd \
    INCLUDE=Z:\\opt\\watcom-10.5-cd\\H;Z:\\opt\\watcom-10.5-cd\\H\\WIN \
    REBREW_RUNNER=wibo

RUN mkdir -p /opt/watcom-10.5-cd /tmp/watcom && curl -fsSL --retry 3 --retry-all-errors -o /tmp/watcom/w105.7z \
        "https://github.com/archaic-toolchains/watcom1x/releases/download/10.5-cd/watcom-cpp-10.5-cd.7z" \
    && echo "57a0d9ef63e51c9a9ee443664f54e46589019fc43b882997a290fef1076da677  /tmp/watcom/w105.7z" | sha256sum -c -

RUN bsdtar -xf /tmp/watcom/w105.7z -C /tmp/watcom --strip-components 1 \
    && bsdtar -xf /tmp/watcom/Watcom_C++_10.5.iso --no-same-owner -C /opt/watcom-10.5-cd BINNT BINW H LIB286 \
    && rm -rf /tmp/watcom \
    && chmod -R a+rX /opt/watcom-10.5-cd \
    && ls /opt/watcom-10.5-cd/BINNT/WCC.EXE /opt/watcom-10.5-cd/BINW/WCC.EXE /opt/watcom-10.5-cd/LIB286/WIN/CLIBL.LIB /opt/watcom-10.5-cd/LIB286/WIN/WINDOWS.LIB

COPY wcc-wrapper.sh /usr/local/bin/wcc
RUN chmod +x /usr/local/bin/wcc

ENTRYPOINT ["/usr/local/bin/wcc"]

USER rebrew
