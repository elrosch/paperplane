# libvulkan.so.1, Khronos's Vulkan loader, in the glibc SDK (set retroarch, for its cmake): packages/vulkan-loader/
# package.json. Without X11 and Wayland: the pictures go straight to the panel (VK_KHR_display). No assembly trampolines
# for unknown functions (they need another tool), which nothing here calls. For any ARMv8.0-A chip.
set -eu
J=${JOBS:-$(nproc)}
rm -rf /build/vl && mkdir -p /build/vl/loader /build/vl/headers
tar xzf /dl/vulkan-headers-vulkan-sdk-1.4.309.0.tar.gz -C /build/vl/headers --strip-components=1
tar xzf /dl/vulkan-loader-vulkan-sdk-1.4.309.0.tar.gz -C /build/vl/loader --strip-components=1
{
  cmake -S /build/vl/headers -B /build/vl/hb -DCMAKE_INSTALL_PREFIX=/build/vl/hi -DVULKAN_HEADERS_ENABLE_MODULE=OFF \
        -DVULKAN_HEADERS_ENABLE_TESTS=OFF
  cmake --install /build/vl/hb
  cmake -S /build/vl/loader -B /build/vl/b -DCMAKE_BUILD_TYPE=None -DCMAKE_INSTALL_PREFIX=/usr \
        -DCMAKE_INSTALL_LIBDIR=lib/aarch64-linux-gnu -DCMAKE_INSTALL_SYSCONFDIR=/etc \
        -DCMAKE_C_FLAGS="-O2 -mcpu=cortex-a53 -DNDEBUG -ffile-prefix-map=/build/vl=." \
        -DCMAKE_SHARED_LINKER_FLAGS="-Wl,--build-id=none" \
        -DVULKAN_HEADERS_INSTALL_DIR=/build/vl/hi -DUPDATE_DEPS=OFF -DBUILD_TESTS=OFF -DUSE_GAS=OFF \
        -DBUILD_WSI_XCB_SUPPORT=OFF -DBUILD_WSI_XLIB_SUPPORT=OFF -DBUILD_WSI_XLIB_XRANDR_SUPPORT=OFF \
        -DBUILD_WSI_WAYLAND_SUPPORT=OFF -DBUILD_WSI_DIRECTFB_SUPPORT=OFF
} >/out/configure.log 2>&1 || { tail -30 /out/configure.log; exit 1; }
cmake --build /build/vl/b -j "$J" >/out/make.log 2>&1 || { tail -40 /out/make.log; exit 1; }
strip -s -o /out/libvulkan.so.1 "$(readlink -f /build/vl/b/loader/libvulkan.so.1)"
cp /build/vl/loader/LICENSE.txt /out/LICENSE
readelf -d /out/libvulkan.so.1 | grep -E 'SONAME|NEEDED'
