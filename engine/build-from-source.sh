#!/bin/bash
# Rebuilds bin/barony.x86_64 from source: official Barony v5.0.2 + the Wicked Rendition patches in this folder.
# Needs git and podman (or docker: set ENGINE=docker). Builds inside Valve's Steam Runtime "sniper" SDK, which
# is what the game runs in. Sound: put the FMOD Engine 2.02 headers (fmod.com) in work/deps/fmod/inc first.
set -euo pipefail
HERE="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
WORK="${WORK:-$HERE/work}"
ENGINE="${ENGINE:-podman}"
BASE_COMMIT=be0e3aa2130755d7d70b3ea5d128c2636d718b13
mkdir -p "$WORK" && cd "$WORK"
if [ ! -d barony ]; then
    git clone --filter=blob:none https://github.com/TurningWheel/Barony.git barony
    git -C barony checkout -b wicked-rendition "$BASE_COMMIT"
    git -C barony -c user.name=build -c user.email=build@localhost am --keep-cr -q "$HERE/wicked-rendition.patch"
fi
[ -d deps-src/physfs ] || git clone --depth 1 -b release-3.0.2 https://github.com/icculus/physfs.git deps-src/physfs
[ -d deps-src/rapidjson ] || { git clone https://github.com/Tencent/rapidjson.git deps-src/rapidjson && git -C deps-src/rapidjson checkout 297637b; }
if [ -f deps/fmod/inc/fmod.hpp ] && [ -n "${BARONY_DIR:-}" ]; then
    mkdir -p deps/fmod/lib && cp -P "$BARONY_DIR"/libfmod.so.13 deps/fmod/lib/ && ln -sf libfmod.so.13 deps/fmod/lib/libfmod.so
    AUDIO="-DFMOD_ENABLED=ON -DFMOD_INCLUDE_DIR=/w/deps/fmod/inc -DFMOD_LIBRARY=/w/deps/fmod/lib/libfmod.so"
else
    AUDIO="-DFMOD_ENABLED=OFF -DOPENAL_ENABLED=OFF"; echo "No FMOD headers (or BARONY_DIR unset): building WITHOUT sound"
fi
"$ENGINE" run --rm -v "$PWD":/w:Z -w /w registry.gitlab.steamos.cloud/steamrt/sniper/sdk:latest bash -ec "
  if [ ! -f deps/lib/libphysfs.so ]; then
    cmake -S deps-src/physfs -B deps-build/physfs -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX=/w/deps \
      -DPHYSFS_BUILD_TEST=OFF -DPHYSFS_BUILD_STATIC=OFF >/dev/null
    cmake --build deps-build/physfs -j\$(nproc) >/dev/null && cmake --install deps-build/physfs >/dev/null
    mkdir -p deps/include && cp -r deps-src/rapidjson/include/rapidjson deps/include/
  fi
  cmake -S barony -B build -DCMAKE_BUILD_TYPE=Release $AUDIO \
    -DCMAKE_PREFIX_PATH=/w/deps -DCMAKE_CXX_FLAGS='-I/w/deps/include -w' -DCMAKE_C_FLAGS='-I/w/deps/include' \
    -DCMAKE_EXE_LINKER_FLAGS='-L/w/deps/lib -Wl,-rpath,\\\$ORIGIN/wr-libs'
  cmake --build build -j\$(nproc) --target barony
  mkdir -p out/wr-libs && cp build/barony out/barony.x86_64 && cp -P deps/lib/libphysfs.so* out/wr-libs/
  if [ -f deps/fmod/lib/libfmod.so.13 ]; then cp deps/fmod/lib/libfmod.so.13 out/wr-libs/; fi
"
mkdir -p "$HERE/../bin" && cp -a out/barony.x86_64 out/wr-libs "$HERE/../bin/"
echo "Built: $HERE/../bin/barony.x86_64"
