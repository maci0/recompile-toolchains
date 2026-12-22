# Generated from sources.json by generate.py — do not edit; run `make generate`.
# profile: msvc-ppc-14.00.4609

ARG BASE_IMAGE=rebrew/base:1.0

FROM ${BASE_IMAGE}

USER root

LABEL org.opencontainers.image.source="https://github.com/maci0/recompile-toolchains" \
      org.opencontainers.image.licenses="MIT" \
      org.opencontainers.image.title="rebrew MSVC PPC 14.00.4609 (Xbox 360)" \
      org.opencontainers.image.description="MSVC for Xbox 360 (PowerPC, 14.00.4609.00, PE/x86_32) toolchain image"

RUN apt-get update \
    && apt-get install -y --no-install-recommends unzip \
    && rm -rf /var/lib/apt/lists/*

RUN mkdir -p /opt/msvc-ppc-14.00.4609 && curl -fsSL --retry 3 --retry-all-errors -o /opt/msvc-ppc-14.00.4609/cl.exe \
        "https://github.com/archaic-toolchains/xbox360-msvc-4609/releases/download/2026-12-23/cl.exe" \
    && echo "cf4d42826ce437f8d32dfec158383b82cfba99b1bbe37c7ef18f9c909dea593e  /opt/msvc-ppc-14.00.4609/cl.exe" | sha256sum -c -

RUN curl -fsSL --retry 3 --retry-all-errors -o /opt/msvc-ppc-14.00.4609/c1.dll \
        "https://github.com/archaic-toolchains/xbox360-msvc-4609/releases/download/2026-12-23/c1.dll" \
    && echo "5c29833e8eca4efb7aadd1eec43c985726a02830cd4f38ef1de40919c2a5351d  /opt/msvc-ppc-14.00.4609/c1.dll" | sha256sum -c -

RUN curl -fsSL --retry 3 --retry-all-errors -o /opt/msvc-ppc-14.00.4609/c1xx.dll \
        "https://github.com/archaic-toolchains/xbox360-msvc-4609/releases/download/2026-12-23/c1xx.dll" \
    && echo "4c79db3451c560179f2d13165ec28d8d0f33c122544b0a47ea0c2261047a9c95  /opt/msvc-ppc-14.00.4609/c1xx.dll" | sha256sum -c -

RUN curl -fsSL --retry 3 --retry-all-errors -o /opt/msvc-ppc-14.00.4609/c2.dll \
        "https://github.com/archaic-toolchains/xbox360-msvc-4609/releases/download/2026-12-23/c2.dll" \
    && echo "6a94829f1734e144842dd7ba394279b542f38d976b5e41d063e854d219235d08  /opt/msvc-ppc-14.00.4609/c2.dll" | sha256sum -c -

RUN curl -fsSL --retry 3 --retry-all-errors -o /opt/msvc-ppc-14.00.4609/link.exe \
        "https://github.com/archaic-toolchains/xbox360-msvc-4609/releases/download/2026-12-23/link.exe" \
    && echo "5b7c8579d44a1c5252c7d50dde6bb2223d13af5600792826149ad3de2e4e393d  /opt/msvc-ppc-14.00.4609/link.exe" | sha256sum -c -

RUN curl -fsSL --retry 3 --retry-all-errors -o /opt/msvc-ppc-14.00.4609/msdisXXX.dll \
        "https://github.com/archaic-toolchains/xbox360-msvc-4609/releases/download/2026-12-23/msdisXXX.dll" \
    && echo "b328a5206e15cf0a1a9c97d2c6d6093dc569de4f680ac392ac064be690d6e530  /opt/msvc-ppc-14.00.4609/msdisXXX.dll" | sha256sum -c -

RUN curl -fsSL --retry 3 --retry-all-errors -o /opt/msvc-ppc-14.00.4609/msobj71.dll \
        "https://github.com/archaic-toolchains/xbox360-msvc-4609/releases/download/2026-12-23/msobj71.dll" \
    && echo "19ce191c44e783e70c762ef13c1e918fc07745c8f64fcfc7b217e73ef667c168  /opt/msvc-ppc-14.00.4609/msobj71.dll" | sha256sum -c -

RUN curl -fsSL --retry 3 --retry-all-errors -o /opt/msvc-ppc-14.00.4609/msobj80.dll \
        "https://github.com/archaic-toolchains/xbox360-msvc-4609/releases/download/2026-12-23/msobj80.dll" \
    && echo "1a329cca3dfa74edbdb9468eb2778b95af65706ac725b96fc10d69c6b012924e  /opt/msvc-ppc-14.00.4609/msobj80.dll" | sha256sum -c -

RUN curl -fsSL --retry 3 --retry-all-errors -o /opt/msvc-ppc-14.00.4609/mspdb80.dll \
        "https://github.com/archaic-toolchains/xbox360-msvc-4609/releases/download/2026-12-23/mspdb80.dll" \
    && echo "2723595828ef4900fcddfcda5c6b0fa2f46940467bc587b48b2d425febc3f631  /opt/msvc-ppc-14.00.4609/mspdb80.dll" | sha256sum -c -

RUN curl -fsSL --retry 3 --retry-all-errors -o /tmp/compilers.zip \
        "https://github.com/archaic-toolchains/decompdev-compilers/releases/download/2026-12-23/compilers_20260305.zip" \
    && echo "5aeceac95730b4dd5972cd59ace037e3c929eee5a0f01c672a4a68f0fc195c33  /tmp/compilers.zip" | sha256sum -c -

RUN rm -rf /var/lib/apt/lists/* \
    && unzip -q /tmp/compilers.zip 'X360/14.00.2110/1033/clui.dll' X360/14.00.2110/pgodb80.dll X360/16.00.10224.00/tlbref.dll -d /tmp/x360 \
    && cp -a /tmp/x360/X360/14.00.2110/1033 /tmp/x360/X360/14.00.2110/pgodb80.dll /tmp/x360/X360/16.00.10224.00/tlbref.dll /opt/msvc-ppc-14.00.4609/ \
    && rm -rf /tmp/x360 /tmp/compilers.zip \
    && ls /opt/msvc-ppc-14.00.4609/c1xx.dll /opt/msvc-ppc-14.00.4609/1033/clui.dll

COPY cl-wrapper.sh /usr/local/bin/cl
RUN chmod +x /usr/local/bin/cl

ENTRYPOINT ["/usr/local/bin/cl"]

USER rebrew
