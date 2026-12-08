# Build from the toolchains repository root with an existing PE toolchain image.
ARG TOOLCHAIN_IMAGE=rebrew/msvc:6.0-win32
FROM ${TOOLCHAIN_IMAGE} AS zine-build

WORKDIR /tmp
RUN mkdir /tmp/zine && cd /tmp/zine \
    && curl -fsSL --retry 3 -o zig.tar.xz \
      https://ziglang.org/download/0.17.1/zig-x86_64-linux-0.17.1.tar.xz \
    && echo '3581863e3cbcfd0fce0efc682ce7e9e93da96668a977791d356a26d2a7e9b17a  zig.tar.xz' | sha256sum -c - \
    && mkdir zig && tar -xJf zig.tar.xz -C zig --strip-components=1 \
    && curl -fsSL --retry 3 -o zine.tar.gz \
      https://codeload.github.com/maci0/zine/tar.gz/befbf2529e8faf1e4ab2543ed9df544d7d22c631 \
    && echo '32331eef02b6e5e829ce1fb64dc3432f7aa2a87a61757d7f6df2c81f88144bb0  zine.tar.gz' | sha256sum -c - \
    && mkdir source && tar -xzf zine.tar.gz -C source --strip-components=1 \
    && cd source && ../zig/zig build -Darch=x86 -Doptimize=safe --prefix /tmp/zine/install \
    && /tmp/zine/install/bin/zine.x86 --version

FROM ${TOOLCHAIN_IMAGE}
COPY --from=zine-build /tmp/zine/install/bin/zine.x86 /usr/local/bin/zine
COPY --from=zine-build /tmp/zine/install/share/licenses/zine/ /usr/share/doc/zine/licenses/
COPY base/wrapper-common.sh /usr/local/lib/rebrew/wrapper-common.sh
