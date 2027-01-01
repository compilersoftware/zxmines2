# syntax=docker/dockerfile:1

# z88dk (C compiler for the Z80). The official image is a nightly build, so
# pin a dated tag by digest (multi-arch index: amd64 and arm64). To upgrade,
# change both.
#
# Source: https://hub.docker.com/r/z88dk/z88dk
ARG Z88DK_IMAGE=z88dk/z88dk:20261228@sha256:53f2427f6bbd646915a8406372eb1b1cb9eefa2238fb5b7cec95654cd4de6e1f

# bas2tap (ZX Spectrum BASIC in ASCII -> TAP), v2.6.
#
# Source: https://github.com/speccyorg/bas2tap
ARG BAS2TAP_COMMIT=a2e7815d0554bd1d73c940ebeffc1269f8779565
ARG BAS2TAP_SHA256=d80fea77af2fe4aff525d60319ca59fa146438a0b6902ecfa187dbd47641fcba

# iDSK (DSK disk image tool), tag v0.20.
#
# Source: https://github.com/cpcsdk/idsk
ARG IDSK_COMMIT=995b9abc81861cc83aabb758e2e1577eab634b70
ARG IDSK_SHA256=b0a777f213c5d36c15aa48500961d4f658b4a81f72f73bf70e1b24b6ba6ba14a

# Build a static bas2tap binary so it can be copied into the final image.
# It is a single C file; flags mirror the upstream Makefile.
FROM debian:bookworm-slim AS bas2tap-build

ARG BAS2TAP_COMMIT
ARG BAS2TAP_SHA256

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl gcc libc6-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /tmp/bas2tap

RUN curl -fsSL -o bas2tap.tar.gz \
        "https://github.com/speccyorg/bas2tap/archive/${BAS2TAP_COMMIT}.tar.gz" \
    && echo "${BAS2TAP_SHA256}  bas2tap.tar.gz" | sha256sum -c - \
    && mkdir src \
    && tar -xzf bas2tap.tar.gz --strip-components=1 -C src

# Exp is a double and the exponent byte is written as "(byte)Exp + 0x81".
# Converting a negative double to an unsigned char is undefined behaviour: it
# wraps around on x86 (as the author expected) but saturates to 0 on arm64,
# which corrupts every number below 1 (e.g. .0015). Convert to int first, and
# fail the build if the line is not found.
RUN cd src \
    && grep -q '(byte)Exp + 0x81' bas2tap.c \
    && sed -i 's/(byte)Exp + 0x81/(byte)((int)Exp + 0x81)/' bas2tap.c \
    && gcc -Wall -O2 -static -o bas2tap bas2tap.c -lm \
    && strip bas2tap

# Build a static iDSK binary as well.
FROM debian:bookworm-slim AS idsk-build

ARG IDSK_COMMIT
ARG IDSK_SHA256

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl cmake make g++ \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /tmp/idsk

RUN curl -fsSL -o idsk.tar.gz \
        "https://github.com/cpcsdk/idsk/archive/${IDSK_COMMIT}.tar.gz" \
    && echo "${IDSK_SHA256}  idsk.tar.gz" | sha256sum -c - \
    && mkdir src \
    && tar -xzf idsk.tar.gz --strip-components=1 -C src

# The sources use pre-C++17 dynamic exception specifications.
RUN cmake -S src -B build -DCMAKE_BUILD_TYPE=Release \
        -DCMAKE_CXX_STANDARD=14 -DCMAKE_EXE_LINKER_FLAGS=-static \
    && cmake --build build \
    && strip build/iDSK

# The z88dk image (Alpine) is the base: zcc is in /opt/z88dk/bin, already on
# PATH, and ZCCCFG points to its configuration.
FROM ${Z88DK_IMAGE}

# Tool container: zcc (z88dk), plus bas2tap and iDSK in /usr/local/bin (static
# binaries, so they run on Alpine) and Python for the project's tools
# (png2scr.py and scr2png.py, which need Pillow; bin2tap.py, tap2tzx.py,
# tap2dsk.py). Everything is invoked explicitly:
#   docker run --rm IMAGE zcc ...
#   docker run --rm IMAGE python3 tools/tap2dsk.py ...
# The z88dk image has no ENTRYPOINT, so adding more tools does not change how
# the image is launched.
RUN apk add --no-cache python3 py3-pillow

COPY --from=bas2tap-build /tmp/bas2tap/src/bas2tap /usr/local/bin/bas2tap
COPY --from=idsk-build /tmp/idsk/build/iDSK /usr/local/bin/iDSK

WORKDIR /work
