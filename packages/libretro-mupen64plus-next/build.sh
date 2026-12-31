# Mupen64Plus-Next (Nintendo 64), the libretro core mupen64plus_next_libretro.so, for one chip (tools/pkg.py:
# libretro-mupen64plus-next:rk3326, libretro-mupen64plus-next:h700).
. /in/packages/libretro/core.sh
mesa mupen64plus_next
unpack mupen64plus_next 'mupen64plus_next-*.tar.gz'; cd /build/mupen64plus_next
for p in /in/packages/libretro-mupen64plus-next/patches/[0-9][0-9][0-9][0-9]-*.patch; do
  patch -p1 < "$p" >> /out/mupen64plus_next-patch.log 2>&1 \
    || { cat /out/mupen64plus_next-patch.log; echo "FAILED mupen64plus_next: patch"; exit 1; }
done
if grep -qiE 'fuzz|offset|reject|fail' /out/mupen64plus_next-patch.log; then
  cat /out/mupen64plus_next-patch.log; echo "FAILED mupen64plus_next: patch"; exit 1; fi
# GLideN64 on GLES 3 with the arm64 recompiler. Angrylion's licence is non-commercial, and paraLLEl-RDP needs Vulkan.
run mupen64plus_next env CFLAGS="$CPU" CXXFLAGS="$CPU" make -j"$J" platform=unix FORCE_GLES3=1 \
    HAVE_THR_AL=0 HAVE_PARALLEL_RDP=0 HAVE_PARALLEL_RSP=0 LLE=0 GIT_VERSION='" 8623e49"' V=1
grep -q 'new_dynarec/arm64' /out/mupen64plus_next.log || { echo "FAILED mupen64plus_next: no arm64 recompiler"; exit 1; }
if grep -qE 'angrylion|paraLLEl|rsp-cxd4' /out/mupen64plus_next.log; then
  echo "FAILED mupen64plus_next: a part left out was built"; exit 1; fi
check_flag mupen64plus_next; put mupen64plus_next_libretro.so mupen64plus_next_libretro.so
