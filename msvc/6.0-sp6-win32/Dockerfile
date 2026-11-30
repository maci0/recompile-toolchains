# Generated from sources.json by generate.py — do not edit; run `make generate`.
# profile: msvc-6.0-sp6

ARG BASE_IMAGE=rebrew/base:1.0

FROM ${BASE_IMAGE}

USER root

LABEL org.opencontainers.image.source="https://github.com/maci0/recompile-toolchains" \
      org.opencontainers.image.licenses="MIT" \
      org.opencontainers.image.title="rebrew MSVC 6.0-sp6 (win32, wine)" \
      org.opencontainers.image.description="MSVC 6.0-sp6 (win32, wine) toolchain image"

RUN curl -fsSL --retry 3 --retry-all-errors -o /tmp/msvc600_sp6.tar.gz \
        "https://codeload.github.com/archaic-msvc/msvc600_sp6/tar.gz/1f4223a77122220d28e8670788b3f9fd6bb2c4d1" \
    && echo "f01d95e398cc766b782b070fb36877a81c50f6b37ca3fba00f427976acb417b7  /tmp/msvc600_sp6.tar.gz" | sha256sum -c -

RUN mkdir -p /opt/msvc6.0-sp6 \
    && tar xzf /tmp/msvc600_sp6.tar.gz --no-same-owner --strip-components=1 -C /opt/msvc6.0-sp6 \
    && rm /tmp/msvc600_sp6.tar.gz \
    && cp /opt/msvc6.0-sp6/Common/MSDev98/Bin/MSPDB60.DLL /opt/msvc6.0-sp6/VC98/Bin/ \
    && ls /opt/msvc6.0-sp6/VC98/Bin/CL.EXE

COPY cl-wrapper.sh /usr/local/bin/cl
RUN chmod +x /usr/local/bin/cl

ENTRYPOINT ["/usr/local/bin/cl"]

USER rebrew
