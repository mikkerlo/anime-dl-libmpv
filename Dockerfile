# The build environment. The base image is pinned by digest and the compiler by
# hash. The tools from Ubuntu's archive only run during the build; nothing of
# them ends up in the library.
ARG CONTAINER
FROM ${CONTAINER}
ARG TOOLCHAIN_URL TOOLCHAIN_SHA256
RUN apt-get update && apt-get install -y --no-install-recommends \
      ca-certificates curl gcc g++ git xz-utils make cmake ninja-build meson nasm \
      pkg-config python3 zip \
 && rm -rf /var/lib/apt/lists/*
RUN curl -fsSL --retry 5 -o /tmp/t.tar.xz "$TOOLCHAIN_URL" \
 && echo "$TOOLCHAIN_SHA256  /tmp/t.tar.xz" | sha256sum -c - \
 && mkdir /opt/toolchain && tar -xJf /tmp/t.tar.xz -C /opt/toolchain --strip-components=1 \
 && rm /tmp/t.tar.xz
ENV PATH=/opt/toolchain/bin:$PATH
