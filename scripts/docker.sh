#!/usr/bin/env bash
# Runs a command in the build container: scripts/docker.sh bash scripts/build.sh
set -euo pipefail
cd "$(dirname "$0")/.."
get() { python3 -c "import json;m=json.load(open('manifest.json'));print(m$1)"; }
docker build -q -t anime-dl-libmpv \
  --build-arg CONTAINER="$(get "['container']")" \
  --build-arg TOOLCHAIN_URL="$(get "['toolchain']['url']")" \
  --build-arg TOOLCHAIN_SHA256="$(get "['toolchain']['sha256']")" - < Dockerfile >/dev/null
exec docker run --rm -v "$PWD:/build" -w /build -u "$(id -u):$(id -g)" -e HOME=/tmp anime-dl-libmpv "$@"
