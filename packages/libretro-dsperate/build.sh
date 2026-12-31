# DSperate (Nintendo DS), the libretro core dsperate_libretro.so, for one chip (tools/pkg.py: libretro-dsperate:rk3326,
# libretro-dsperate:h700): DSperate's own library first, then the libretro part, as upstream's build.sh has it.
. /in/packages/libretro/core.sh
unpack dsperate 'dsperate-*.tar.gz'
sub dsperate 'dsperate_core-*.tar.gz' DSperate
# Data with no licence.
rm -r /build/dsperate/DSperate/src/core/cheat/analog_db
cp /in/packages/libretro/ds-shared.h /build/dsperate/src/
cd /build/dsperate
# Upstream's own patch: a -mcpu flag does not turn its compiler profile off.
patch -d DSperate -p1 < patches/0001-pgo-fingerprint-without-tune.patch > /out/dsperate-upstream-patch.log 2>&1 \
  || { cat /out/dsperate-upstream-patch.log; echo "FAILED dsperate: upstream's patch"; exit 1; }
for p in /in/packages/libretro-dsperate/patches/[0-9][0-9][0-9][0-9]-*.patch; do
  patch -p1 < "$p" >> /out/dsperate-patch.log 2>&1 \
    || { cat /out/dsperate-patch.log; echo "FAILED dsperate: patch"; exit 1; }
done
if grep -qiE 'fuzz|offset|reject|fail' /out/dsperate-patch.log; then
  cat /out/dsperate-patch.log; echo "FAILED dsperate: patch"; exit 1; fi
# Upstream's profile (DSperate/pgo) is for GCC 13.3, not the glibc SDK's GCC 14. Under the names check_flag knows.
mkdir -p /build/gcc13
for t in gcc g++ gcc-ar gcc-nm gcc-ranlib; do ln -s "/usr/bin/$t-13" "/build/gcc13/$t"; done
export PATH="/build/gcc13:$PATH" CC=gcc CXX=g++
run dsperate-core sh -c "cmake -S DSperate -B core -DCMAKE_BUILD_TYPE=RelWithDebInfo \
    -DCMAKE_PROJECT_INCLUDE=/build/dsperate/cmake/dsperate-pic.cmake \
    -DDSPERATE_PGO=use -DDSPERATE_PGO_STRICT=ON -DDSPERATE_TUNE='$CPU' -DDSPERATE_DSI_FONTS=OFF \
    -DDSPERATE_TESTS=OFF -DDSPERATE_HEADLESS=OFF -DDSPERATE_SDL=OFF -DDSPERATE_CHEEVOS=OFF -DDSPERATE_NET=OFF \
    && make -C core -j$J VERBOSE=1 dsperate_core"
run dsperate sh -c "cmake -S . -B lr -DCMAKE_BUILD_TYPE=RelWithDebInfo -DDSPERATE_BUILD=/build/dsperate/core \
    -DDSPERATE_DESCRIBE=v4.6.0 -DCMAKE_CXX_FLAGS='$CPU' && make -C lr VERBOSE=1"
grep -q 'cpu/jit/a64/translate.cpp' /out/dsperate-core.log || { echo "FAILED dsperate: no arm64 recompiler"; exit 1; }
# The functions the profile does not fit: Vulkan's, built without its headers, and a few this build changes.
lost=$(grep -c 'control flow of function' /out/dsperate-core.log || true)
echo "dsperate: functions without their profile: $lost"
[ "$lost" -lt 50 ] || { echo "FAILED dsperate: the profile does not fit"; exit 1; }
check_flag dsperate-core; check_flag dsperate; put lr/dsperate_libretro.so dsperate_libretro.so
