# PUAE 2021 (Amiga), the libretro core puae2021_libretro.so, for one chip (tools/pkg.py: libretro-puae2021:rk3326,
# libretro-puae2021:h700).
. /in/packages/libretro/core.sh
unpack puae2021 'puae2021-*.tar.gz'; cd /build/puae2021
for p in /in/packages/libretro-puae2021/patches/[0-9][0-9][0-9][0-9]-*.patch; do
  patch -p1 < "$p" >> /out/puae2021-patch.log 2>&1 \
    || { cat /out/puae2021-patch.log; echo "FAILED puae2021: patch"; exit 1; }
done
if grep -qiE 'fuzz|offset|reject|fail' /out/puae2021-patch.log; then
  cat /out/puae2021-patch.log; echo "FAILED puae2021: patch"; exit 1; fi
# The unix target names no libm and lets the link pass without it.
run puae2021 env LDFLAGS=-lm CFLAGS="$CPU" CXXFLAGS="$CPU" make -j"$J" platform=unix GIT_VERSION='" 7a985e9"'
check_flag puae2021; put puae2021_libretro.so puae2021_libretro.so
