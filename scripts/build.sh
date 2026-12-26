#!/usr/bin/env bash
# Builds libmpv-2.dll from src/ into out/. Runs inside the container.
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT=$PWD
. scripts/config.sh
PREFIX=$ROOT/work/prefix
HOST=x86_64-w64-mingw32
export PKG_CONFIG_LIBDIR=$PREFIX/lib/pkgconfig PKG_CONFIG_PATH=
export SOURCE_DATE_EPOCH=1762300800
# Without a git folder of its own, a project would find this repository's.
export GIT_DIR=/nonexistent
FLAGS="-O2 -ffile-prefix-map=$ROOT=. -I$PREFIX/include"
mkdir -p "$PREFIX" work/deps out

step() { echo "::group::$1"; }
endstep() { echo "::endgroup::"; }

cat > work/cross.meson <<EOF
[binaries]
c = '$HOST-clang'
cpp = '$HOST-clang++'
ar = '$HOST-ar'
ranlib = '$HOST-ranlib'
strip = '$HOST-strip'
windres = '$HOST-windres'
dlltool = '$HOST-dlltool'
nasm = 'nasm'
pkg-config = 'pkg-config'
[built-in options]
c_args = ['-ffile-prefix-map=$ROOT=.', '-I$PREFIX/include']
cpp_args = ['-ffile-prefix-map=$ROOT=.', '-I$PREFIX/include']
c_link_args = ['-static', '-L$PREFIX/lib']
cpp_link_args = ['-static', '-L$PREFIX/lib']
[host_machine]
system = 'windows'
cpu_family = 'x86_64'
cpu = 'x86_64'
endian = 'little'
EOF

cat > work/cross.cmake <<EOF
set(CMAKE_SYSTEM_NAME Windows)
set(CMAKE_SYSTEM_PROCESSOR x86_64)
set(CMAKE_C_COMPILER $HOST-clang)
set(CMAKE_CXX_COMPILER $HOST-clang++)
set(CMAKE_RC_COMPILER $HOST-windres)
set(CMAKE_FIND_ROOT_PATH $PREFIX)
set(CMAKE_FIND_ROOT_PATH_MODE_PROGRAM NEVER)
set(CMAKE_FIND_ROOT_PATH_MODE_LIBRARY ONLY)
set(CMAKE_FIND_ROOT_PATH_MODE_INCLUDE ONLY)
EOF

# The files each library was compiled from, headers included, as the compiler
# reported them to ninja. scripts/licences.py reads these lists.
record() { ninja -C "work/$1" -t deps | sed -n 's/^    //p' | sort -u > "work/deps/$1.txt"; }

with_meson() {
  local name=$1; shift
  step "$name"
  [ -f "work/$name/build.ninja" ] || meson setup "work/$name" "src/$name" --cross-file work/cross.meson \
    --prefix "$PREFIX" --libdir lib --buildtype release --default-library static \
    --wrap-mode nofallback "$@"
  ninja -C "work/$name" install >"work/$name.log" 2>&1 || { tail -60 "work/$name.log"; exit 1; }
  record "$name"
  endstep
}

with_cmake() {
  local name=$1; shift
  step "$name"
  cmake -GNinja -S "src/$name" -B "work/$name" -DCMAKE_TOOLCHAIN_FILE="$ROOT/work/cross.cmake" \
    -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX="$PREFIX" -DCMAKE_INSTALL_LIBDIR=lib \
    -DBUILD_SHARED_LIBS=OFF -DCMAKE_POLICY_VERSION_MINIMUM=3.5 \
    -DCMAKE_C_FLAGS="$FLAGS" -DCMAKE_CXX_FLAGS="$FLAGS" "$@" >"work/$name.cfg.log" 2>&1 \
    || { tail -40 "work/$name.cfg.log"; exit 1; }
  ninja -C "work/$name" install >"work/$name.log" 2>&1 || { tail -60 "work/$name.log"; exit 1; }
  record "$name"
  endstep
}

with_cmake zlib -DZLIB_BUILD_SHARED=OFF -DZLIB_BUILD_TESTING=OFF
# zlib calls its static library libzs on Windows; everybody else asks for libz.
cp "$PREFIX/lib/libzs.a" "$PREFIX/lib/libz.a"
with_cmake win-iconv -DBUILD_SHARED=OFF -DBUILD_STATIC=ON -DBUILD_EXECUTABLE=OFF -DBUILD_TEST=OFF
with_cmake uchardet -DBUILD_BINARY=OFF
with_meson freetype -Dbrotli=disabled -Dbzip2=disabled -Dharfbuzz=disabled -Dpng=disabled -Dzlib=internal
with_meson fribidi -Dbin=false -Ddocs=false -Dtests=false
with_meson harfbuzz -Dauto_features=disabled -Dfreetype=disabled -Dtests=disabled -Ddocs=disabled -Dutilities=disabled
with_meson libass -Dfontconfig=disabled -Ddirectwrite=enabled -Dasm=enabled -Dlibunibreak=disabled
with_meson dav1d -Denable_tools=false -Denable_tests=false
for part in glslang spirv-headers spirv-tools; do
  ln -sfn "$ROOT/src/$part" "$ROOT/src/shaderc/third_party/$part"
done
with_cmake shaderc -DSHADERC_SKIP_TESTS=ON -DSHADERC_SKIP_EXAMPLES=ON -DSHADERC_SKIP_COPYRIGHT_CHECK=ON \
  -DSPIRV_SKIP_EXECUTABLES=ON -DENABLE_GLSLANG_BINARIES=OFF -DSPIRV_WERROR=OFF
with_cmake spirv-cross -DSPIRV_CROSS_SHARED=ON -DSPIRV_CROSS_STATIC=ON -DSPIRV_CROSS_CLI=OFF -DSPIRV_CROSS_ENABLE_TESTS=OFF
# libplacebo and mpv ask for spirv-cross and shaderc under the names of their
# shared builds. These point the names at the static libraries.
cat > "$PREFIX/lib/pkgconfig/spirv-cross-c-shared.pc" <<EOF
Name: spirv-cross-c-shared
Description: SPIRV-Cross, linked statically
Version: 0.66.0
Libs: -L$PREFIX/lib -lspirv-cross-c -lspirv-cross-hlsl -lspirv-cross-glsl -lspirv-cross-msl -lspirv-cross-cpp -lspirv-cross-reflect -lspirv-cross-util -lspirv-cross-core -lc++
Cflags: -I$PREFIX/include/spirv_cross
EOF
cp "$PREFIX/lib/pkgconfig/shaderc_combined.pc" "$PREFIX/lib/pkgconfig/shaderc.pc"
sed -i 's/-lshaderc_combined.*/-lshaderc_combined -lc++/' "$PREFIX/lib/pkgconfig/shaderc.pc"
# libplacebo's stand-ins for Vulkan include its headers even with Vulkan off.
cp -r src/libplacebo/3rdparty/Vulkan-Headers/include/. "$PREFIX/include/"
rm -f "$PREFIX"/lib/*.dll.a "$PREFIX"/bin/*.dll
with_meson libplacebo -Dauto_features=disabled -Dd3d11=enabled -Dshaderc=enabled -Dvulkan=disabled \
  -Dopengl=disabled -Ddemos=false -Dtests=false -Dlcms=disabled -Dgl-proc-addr=disabled

step ffmpeg
mkdir -p work/ffmpeg
( cd work/ffmpeg
  [ -f config.h ] || ../../src/ffmpeg/configure --prefix="$PREFIX" --arch=x86_64 --target-os=mingw64 \
    --enable-cross-compile --cross-prefix=$HOST- --cc=$HOST-clang --cxx=$HOST-clang++ \
    --pkg-config=pkg-config --pkg-config-flags=--static \
    --enable-static --disable-shared --disable-programs --disable-doc --disable-debug \
    --disable-everything --disable-autodetect --disable-network --enable-w32threads \
    --extra-cflags="$FLAGS" --extra-ldflags="-static -L$PREFIX/lib" \
    "${FFMPEG_ENABLE[@]}" > configure.log 2>&1 || { tail -30 configure.log ffbuild/config.log; exit 1; }
  make -j"$(nproc)" install > make.log 2>&1 || { tail -60 make.log; exit 1; }
  # Of the objects that were made: every file each was made from.
  find . -name '*.d' -exec cat {} + | tr ' \\' '\n\n' | grep -vE ':$|^$' | sort -u > ../deps/ffmpeg.txt
)
endstep

step mpv
[ -f work/mpv/build.ninja ] || meson setup work/mpv src/mpv --cross-file work/cross.meson --prefix "$PREFIX" \
  --libdir lib --buildtype release --default-library shared --prefer-static --wrap-mode nofallback \
  -Dauto_features=disabled "${MPV_ENABLE[@]}" -Dc_link_args="-static -L$PREFIX/lib -liconv -lc++ -Wl,--no-insert-timestamp" -Dcpp_link_args="-static -L$PREFIX/lib -liconv -lc++"
ninja -C work/mpv > work/mpv.log 2>&1 || { tail -60 work/mpv.log; exit 1; }
record mpv
endstep

cp work/mpv/libmpv-2.dll out/
$HOST-strip out/libmpv-2.dll
mkdir -p out/include/mpv && cp src/mpv/include/mpv/*.h out/include/mpv/
size=$(stat -c %s out/libmpv-2.dll)
limit=$(python3 -c "import json;print(json.load(open('manifest.json'))['maxLibraryBytes'])")
echo "out/libmpv-2.dll: $size bytes"
# The portable app unpacks the library on every start.
if [ "$size" -gt "$limit" ]; then echo "larger than the limit of $limit bytes"; exit 1; fi
