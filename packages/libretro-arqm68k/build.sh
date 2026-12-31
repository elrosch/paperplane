# arqM68K (Amiga), the libretro core arq_m68k_libretro.so, for one chip (tools/pkg.py: libretro-arqm68k:rk3326,
# libretro-arqm68k:h700).
. /in/packages/libretro/core.sh
unpack arqm68k 'arqm68k-*.tar.gz'
sub arqm68k 'arqm68k_arqulators-*.tar.gz' arqulators
cd /build/arqm68k
for p in /in/packages/libretro-arqm68k/patches/[0-9][0-9][0-9][0-9]-*.patch; do
  patch -p1 < "$p" >> /out/arqm68k-patch.log 2>&1 \
    || { cat /out/arqm68k-patch.log; echo "FAILED arqm68k: patch"; exit 1; }
done
if grep -qiE 'fuzz|offset|reject|fail' /out/arqm68k-patch.log; then
  cat /out/arqm68k-patch.log; echo "FAILED arqm68k: patch"; exit 1; fi
# The upstream zlib, static: the SDK has no zlib to build against.
run arqm68k sh -c "cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DARQULATORS_STATIC_ZLIB=ON \
    -DCMAKE_C_FLAGS='$CPU' -DCMAKE_CXX_FLAGS='$CPU' -DCMAKE_ASM_FLAGS='$CPU' && make -C build -j$J VERBOSE=1 arq_m68k_libretro"
check_flag arqm68k; put build/arq_m68k_libretro.so arq_m68k_libretro.so
