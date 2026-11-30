# Generated from sources.json by generate.py — do not edit; run `make generate`.
# profile: msvc-7.1-sp1

ARG BASE_IMAGE=rebrew/base:1.0

FROM ${BASE_IMAGE}

USER root

LABEL org.opencontainers.image.source="https://github.com/maci0/recompile-toolchains" \
      org.opencontainers.image.licenses="MIT" \
      org.opencontainers.image.title="rebrew MSVC 7.1-sp1 (win32, wine)" \
      org.opencontainers.image.description="MSVC 7.1-sp1 (win32, wine) toolchain image"

RUN curl -fsSL --retry 3 --retry-all-errors -o /tmp/msvc710_sp1.tar.gz \
        "https://codeload.github.com/archaic-msvc/msvc710_sp1/tar.gz/cf62606064633dd8441aa2feffe34792099cc366" \
    && echo "b6135a0434141f2e05a29e8740a635f6cfd26908666c7f0d9d6d087d5c6c80a5  /tmp/msvc710_sp1.tar.gz" | sha256sum -c -

RUN mkdir -p /opt/msvc7.1-sp1 \
    && tar xzf /tmp/msvc710_sp1.tar.gz --no-same-owner --strip-components=1 -C /opt/msvc7.1-sp1 \
    && rm /tmp/msvc710_sp1.tar.gz \
    && ls /opt/msvc7.1-sp1/Vc7/bin/cl.exe

COPY cl-wrapper.sh /usr/local/bin/cl
RUN chmod +x /usr/local/bin/cl

ENTRYPOINT ["/usr/local/bin/cl"]

USER rebrew
