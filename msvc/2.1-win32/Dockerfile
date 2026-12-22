# Generated from sources.json by generate.py — do not edit; run `make generate`.
# profile: msvc-2.1

ARG BASE_IMAGE=rebrew/base:1.0

FROM ${BASE_IMAGE}

USER root

LABEL org.opencontainers.image.source="https://github.com/maci0/recompile-toolchains" \
      org.opencontainers.image.licenses="MIT" \
      org.opencontainers.image.title="rebrew MSVC 2.1 (win32, wine)" \
      org.opencontainers.image.description="MSVC 2.1 (win32, wine) toolchain image"

RUN curl -fsSL --retry 3 --retry-all-errors -o /tmp/msvc210.tar.gz \
        "https://github.com/archaic-toolchains/msvc210/releases/download/2026-12-23/msvc210-58f5f59610a4.tar.gz" \
    && echo "fcfff742e2409c15b4cc031fff2076fce5f7913a3ff3d16306f42d593a793070  /tmp/msvc210.tar.gz" | sha256sum -c -

RUN mkdir -p /opt/msvc2.1 \
    && tar xzf /tmp/msvc210.tar.gz --no-same-owner --strip-components=1 -C /opt/msvc2.1 \
    && rm /tmp/msvc210.tar.gz \
    && ls /opt/msvc2.1/bin/cl.exe

COPY cl-wrapper.sh /usr/local/bin/cl
RUN chmod +x /usr/local/bin/cl

ENTRYPOINT ["/usr/local/bin/cl"]

USER rebrew
