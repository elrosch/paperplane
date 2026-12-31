# arqNDS (Nintendo DS), the libretro core arq_nds_libretro.so, for one chip (tools/pkg.py: libretro-arqnds:rk3326,
# libretro-arqnds:h700).
. /in/packages/libretro/core.sh
unpack arqnds 'arqnds-*.tar.gz'
sub arqnds 'arqnds_arqulators-*.tar.gz' arqulators
# DSperate's list of the games' save chips, so that both cores give a game the same one.
tar xzf /dl/dsperate_core-*.tar.gz -O --wildcards '*/src/core/cart/save_list.inc' > /build/arqnds/libretro/save_list.inc
cp /in/packages/libretro/ds-shared.h /build/arqnds/libretro/
cd /build/arqnds
for p in /in/packages/libretro-arqnds/patches/[0-9][0-9][0-9][0-9]-*.patch; do
  patch -p1 < "$p" >> /out/arqnds-patch.log 2>&1 \
    || { cat /out/arqnds-patch.log; echo "FAILED arqnds: patch"; exit 1; }
done
if grep -qiE 'fuzz|offset|reject|fail' /out/arqnds-patch.log; then
  cat /out/arqnds-patch.log; echo "FAILED arqnds: patch"; exit 1; fi
# The software renderer only. The upstream zlib, static: the SDK has no zlib to build against.
run arqnds sh -c "cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DARQ_NDS_GPU=OFF -DARQULATORS_STATIC_ZLIB=ON \
    -DCMAKE_C_FLAGS='$CPU' -DCMAKE_CXX_FLAGS='$CPU' && make -C build -j$J VERBOSE=1 arq_nds_libretro"
# Upstream builds without the recompiler, and says nothing, on a CPU name it does not know.
grep -q 'src/cpu/a64/backend.c' /out/arqnds.log || { echo "FAILED arqnds: no arm64 recompiler"; exit 1; }
check_flag arqnds; put build/arq_nds_libretro.so arq_nds_libretro.so
