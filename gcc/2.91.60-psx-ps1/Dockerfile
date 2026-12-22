# Generated from sources.json by generate.py — do not edit; run `make generate`.
# profile: gcc-2.91.60-psx

ARG BASE_IMAGE=rebrew/base:1.0

FROM ${BASE_IMAGE}

USER root

LABEL org.opencontainers.image.source="https://github.com/maci0/recompile-toolchains" \
      org.opencontainers.image.licenses="MIT" \
      org.opencontainers.image.title="rebrew GCC 2.91.60-psx (PS1)" \
      org.opencontainers.image.description="GCC 2.91.60-psx (egcs 1.1.1 with decompals/old-gcc's psx patches, built from source) toolchain image"

RUN apt-get update \
    && apt-get install -y --no-install-recommends binutils-mipsel-linux-gnu bzip2 gcc gcc-multilib make patch \
    && rm -rf /var/lib/apt/lists/*

RUN curl -fsSL --retry 3 --retry-all-errors -o /tmp/egcs.tar.bz2 \
        "https://gcc.gnu.org/pub/gcc/old-releases/egcs/egcs-1.1.1.tar.bz2" \
    && echo "9279ea878ec3b57b5dc3a51c2b0ddcfaedf0aaaa88750a526fa1a6f63ab419e0  /tmp/egcs.tar.bz2" | sha256sum -c -

RUN curl -fsSL --retry 3 --retry-all-errors -o /tmp/old-gcc.tar.gz \
        "https://codeload.github.com/decompals/old-gcc/tar.gz/cf70ec58bce58128732062bc9930045c82904cbb" \
    && echo "94a2522a7ec72024040ca30f75e847240f1bae1aca18bfcc1e87ead882a086fb  /tmp/old-gcc.tar.gz" | sha256sum -c -

RUN rm -rf /var/lib/apt/lists/* \
    && mkdir -p /opt/gcc-2.91.60-psx /opt/cross/bin /opt/cross/lib/gcc-lib/mips-sony-psx/egcs-2.91.60 /tmp/egcs /tmp/old-gcc \
    && tar xjf /tmp/egcs.tar.bz2 --no-same-owner --strip-components=1 -C /tmp/egcs \
    && tar xzf /tmp/old-gcc.tar.gz --no-same-owner --strip-components=1 -C /tmp/old-gcc \
    && cd /tmp/egcs \
    && sed -i 's/include <varargs.h>/include <stdarg.h>/g' */*.c \
    && patch -u gcc/obstack.h -i /tmp/old-gcc/patches/obstack-2.91.60.h.patch \
    && patch -u gcc/config/mips/mips.h -i /tmp/old-gcc/patches/mips.patch \
    && patch -su -p1 -i /tmp/old-gcc/patches/psx-2.91.patch \
    && (cd libiberty && ./configure --target=mips-sony-psx --prefix=/opt/cross --with-endian-little --with-gnu-as --disable-gprof --disable-gdb --disable-werror --host=i386-pc-linux --build=i386-pc-linux) \
    && (cd gcc && ./configure --target=mips-sony-psx --prefix=/opt/cross --with-endian-little --with-gnu-as --disable-gprof --disable-gdb --disable-werror --host=i386-pc-linux --build=i386-pc-linux) \
    && make -C libiberty CFLAGS="-std=gnu89 -m32 -static" \
    && make -C gcc cpp cc1 xgcc cc1plus g++ CFLAGS="-std=gnu89 -m32 -static" \
    && gcc/cc1 -quiet -O2 /tmp/old-gcc/tests/little_endian.c -o /tmp/egcs/little_endian.s \
    && grep -E 'lbu\s\$2,0\(\$4\)' /tmp/egcs/little_endian.s \
    && cp gcc/cc1 gcc/cc1plus gcc/cpp gcc/g++ /opt/gcc-2.91.60-psx/ \
    && cp gcc/xgcc /opt/gcc-2.91.60-psx/gcc \
    && cp /opt/gcc-2.91.60-psx/cc1 /opt/gcc-2.91.60-psx/cc1plus /opt/gcc-2.91.60-psx/cpp /opt/cross/lib/gcc-lib/mips-sony-psx/egcs-2.91.60/ \
    && cp /opt/gcc-2.91.60-psx/gcc /opt/gcc-2.91.60-psx/g++ /opt/cross/bin/ \
    && ln -s /usr/bin/mipsel-linux-gnu-as /opt/cross/lib/gcc-lib/mips-sony-psx/egcs-2.91.60/as \
    && ln -s /usr/bin/mipsel-linux-gnu-ld /opt/cross/lib/gcc-lib/mips-sony-psx/egcs-2.91.60/ld \
    && cd / \
    && rm -rf /tmp/egcs /tmp/old-gcc /tmp/egcs.tar.bz2 /tmp/old-gcc.tar.gz \
    && /opt/cross/bin/gcc --version

COPY gcc-wrapper.sh /usr/local/bin/gcc
RUN chmod +x /usr/local/bin/gcc

ENTRYPOINT ["/usr/local/bin/gcc"]

USER rebrew
