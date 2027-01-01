# Mesa for the A133P (tools/pkg.py build mesa-powervr), in the glibc SDK, set games, as tools/build_mesa.sh builds the
# other chips' Mesa: first the host tools that compile the driver's own shaders (with LLVM, never shipped), then the
# device's libraries without LLVM. What runs on the device: the PowerVR Vulkan driver, and EGL, GLES and GBM with Zink as
# the only OpenGL driver, through glvnd (/deps: glvnd's libraries and build files).
# Zink opens libvulkan.so.1 (packages/vulkan-loader), which finds the driver by /usr/share/vulkan/icd.d.
set -euo pipefail
J=${JOBS:-$(nproc)}
SRC=/build/mesa-powervr
CPU="-O2 -mcpu=cortex-a53"
rm -rf "$SRC" /build/host /build/target /build/install; mkdir -p "$SRC" /build
tar xzf /dl/mesa-powervr-7ba8c9e9b193f78ae8f3f5e0b900bbe5111055c6.tar.gz -C "$SRC" --strip-components=1
# The SDK's set has no patch(1). Each patch changes one file: every hunk replaced exactly once, or the build stops.
for p in /in/packages/mesa/patches/0002-gbm-bind-own-functions-locally.patch /in/packages/mesa-powervr/patches/*.patch; do
python3 -I - "$SRC" "$p" <<'PY'
import re, sys
src, lines = sys.argv[1], open(sys.argv[2], encoding="utf-8").read().split("\n")
path, i = None, 0
while i < len(lines):
    if lines[i].startswith("+++ b/"):
        path = f"{src}/{lines[i][6:]}"
    m = re.match(r"@@ -\d+(?:,(\d+))? \+\d+(?:,(\d+))? @@", lines[i])
    i += 1
    if not m:
        continue
    old, new, n_old, n_new = [], [], int(m.group(1) or 1), int(m.group(2) or 1)
    while n_old or n_new:
        tag, text = (lines[i][0], lines[i][1:]) if lines[i] else (" ", "")
        i += 1
        if tag != "+":
            old.append(text); n_old -= 1
        if tag != "-":
            new.append(text); n_new -= 1
    data = open(path, encoding="utf-8").read()
    if data.count("\n".join(old)) != 1:
        sys.exit(f"{path}: the patch does not apply")
    open(path, "w", encoding="utf-8").write(data.replace("\n".join(old), "\n".join(new)))
PY
done

NONE=(-Dplatforms= -Dglx=disabled -Dtools= -Dgallium-va=disabled -Dgallium-rusticl=false -Dteflon=false -Dperfetto=false
      -Dxmlconfig=disabled -Dexpat=disabled -Dzstd=disabled -Dvalgrind=disabled -Dlibunwind=disabled -Dlmsensors=disabled
      -Ddisplay-info=disabled -Dbuild-tests=false -Dhtml-docs=disabled -Dallow-fallback-for=)
echo "== host tools"
meson setup /build/host "$SRC" --prefix=/opt/mesa-host --buildtype=release --wrap-mode=nodownload "${NONE[@]}" \
  -Dgallium-drivers= -Dvulkan-drivers=imagination -Degl=disabled -Dgbm=disabled -Dopengl=false -Dgles1=disabled \
  -Dgles2=disabled -Dglvnd=disabled -Dllvm=enabled -Dshared-llvm=enabled -Dspirv-tools=enabled \
  -Dmesa-clc=enabled -Dinstall-mesa-clc=true -Dprecomp-compiler=enabled -Dinstall-precomp-compiler=true \
  >/out/host-setup.log 2>&1 || { tail -30 /out/host-setup.log; exit 1; }
mkdir -p /opt/mesa-host/bin
TOOLS="src/compiler/clc/mesa_clc src/compiler/spirv/vtn_bindgen2 src/imagination/pco/uscgen/pco_clc src/imagination/pdsc/pdsc_precomp"
# shellcheck disable=SC2086
ninja -C /build/host -j"$J" $TOOLS >/out/host-make.log 2>&1 || { tail -40 /out/host-make.log; exit 1; }
for t in $TOOLS; do cp "/build/host/$t" /opt/mesa-host/bin/; done

echo "== the device's libraries"
for t in /deps/glvnd /deps/gl-build; do cp -a "$t/usr/." /usr/; done
export PATH="/opt/mesa-host/bin:$PATH"
meson setup /build/target "$SRC" --prefix=/usr --libdir=lib/aarch64-linux-gnu --buildtype=plain -Db_ndebug=true \
  --wrap-mode=nodownload "-Dc_args=$CPU" "-Dcpp_args=$CPU" "-Dc_link_args=-Wl,--build-id=sha1" \
  "-Dcpp_link_args=-Wl,--build-id=sha1" "${NONE[@]}" \
  -Dgallium-drivers=zink -Dvulkan-drivers=imagination -Degl=enabled -Dgbm=enabled -Dopengl=true -Dgles1=disabled \
  -Dgles2=enabled -Dglvnd=enabled -Dllvm=disabled -Dspirv-tools=disabled -Dmesa-clc=system -Dprecomp-compiler=system \
  -Dzlib=enabled -Dshader-cache=enabled \
  >/out/target-setup.log 2>&1 || { tail -30 /out/target-setup.log; exit 1; }
ninja -C /build/target -j"$J" >/out/target-make.log 2>&1 || { tail -40 /out/target-make.log; exit 1; }
DESTDIR=/build/install meson install -C /build/target --no-rebuild --strip >/out/target-install.log
L=/build/install/usr/lib/aarch64-linux-gnu
for f in libvulkan_powervr_mesa.so libgallium-27.0.0-devel.so libEGL_mesa.so.0 libgbm.so.1 gbm/dri_gbm.so; do
  cp -L "$L/$f" "/out/${f##*/}"
  echo "$f: $(readelf -d "$L/$f" | sed -n 's/.*(NEEDED).*\[\(.*\)\]/\1/p' | tr '\n' ' ')"
done
cp /build/install/usr/share/glvnd/egl_vendor.d/50_mesa.json /out/
cp /build/install/usr/share/vulkan/icd.d/powervr_mesa_icd.*.json /out/powervr_mesa_icd.json
cat /out/powervr_mesa_icd.json
