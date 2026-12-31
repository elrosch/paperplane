#!/usr/bin/env python3
"""The A133P in the image builder (image/boot/extlinux.py, family a133p-extlinux; the TrimUI Brick): what differs from
the H700. Run with: python3 -I tests/unit/test_a133p_image.py

The kernel, the device tree and the loader are stand-ins made here, pinned in a copy of the device's pins; the steps
that read them (load_boot, kernel_words) run as in a build, up to the root, which is the same for every device. Host
only, standard library only.
"""
import copy
import hashlib
import json
import os
import re
import struct
import subprocess
import sys
import tempfile
import unittest
import unittest.mock

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import build_image  # noqa: E402
from image import bluetooth, common, games, release, testkit, wireless  # noqa: E402

DEVICE = "trimui-brick"
RAIL = (1100000, 1200000)   # the tree gives vdd-dram a range: the loader has set the rail


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def kernel() -> bytes:
    body = (b"Linux version 7.2.0-pp1-b1 (stand-in) #1 SMP\0pp_boot: cntfrq=%u\0pp_boot: early_us %u\0")
    blob = bytearray(65536)
    struct.pack_into("<IIQQQ", blob, 0, 0x14000000, 0, 0, len(blob) + 0x40000, 0x0A)
    blob[56:60] = b"ARM\x64"
    blob[64:64 + len(body)] = body
    return bytes(blob)


def tree(reserved=True) -> bytes:
    """A device tree blob with the nodes the builder reads: the memory's rail, BL31's memory, the Wi-Fi host."""
    u32 = lambda *v: b"".join(struct.pack(">I", x) for x in v)  # noqa: E731
    strings, body = bytearray(), bytearray()

    def pad(data):
        body.extend(data + bytes(-len(data) % 4))

    def node(name, props, children=()):
        pad(u32(1) + name.encode() + b"\0")
        for key, value in props.items():
            at = len(strings)
            strings.extend(key.encode() + b"\0")
            pad(u32(3, len(value), at) + value)
        for child in children:
            node(*child)
        pad(u32(2))

    secmon = ("reserved-memory", {"#address-cells": u32(2), "#size-cells": u32(2)},
              [("secmon@40000000", {"reg": u32(0, 0x40000000, 0, 0x40000), "no-map": b""})])
    node("", {"model": b"TrimUI Brick (stand-in)\0"}, ([secmon] if reserved else []) + [
        ("soc", {}, [("mmc@4021000", {"status": b"okay\0"}),
                     ("pmic", {}, [("dcdc3", {"regulator-name": b"vdd-dram\0", "regulator-min-microvolt": u32(RAIL[0]),
                                              "regulator-max-microvolt": u32(RAIL[1])})])])])
    pad(u32(9))
    head = 56
    return u32(0xD00DFEED, head + len(body) + len(strings), head, head + len(body), 40, 17, 16, 0, len(strings),
               len(body)) + bytes(16) + bytes(body) + bytes(strings)


def loader(module) -> bytes:
    data = bytearray(9000)
    struct.pack_into("<I8sII", data, 0, 0xEA000016, b"eGON.BT0", module.BROM_STAMP_VALUE, 8192)
    struct.pack_into("<I", data, 12, sum(struct.unpack_from("<2048I", data, 0)) & 0xFFFFFFFF)
    return bytes(data)


class A133P(unittest.TestCase):
    def setUp(self):
        self.fam = build_image.family(DEVICE)
        before = self.fam.FAMILY, self.fam.MANIFEST
        self.addCleanup(lambda: (setattr(self.fam, "FAMILY", before[0]), setattr(self.fam, "MANIFEST", before[1])))
        self.assertIs(build_image.select(DEVICE), self.fam)
        self.pins = self.fam.load_pins()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = tmp.name

    def put(self, rel, data):
        path = os.path.join(self.tmp, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as fh:
            fh.write(data)
        return path

    def steps(self, dtb=None, kit=None, **kw):
        """load_boot, then kernel_words, on the stand-ins: a raw kernel, so that no lz4 or compiler is needed."""
        dtb = dtb or tree()
        self.put("k/b1/Image", kernel())
        self.put("k/b1/trimui-brick.dtb", dtb)
        config = "".join(f"{k}={v}\n" for k, v in self.fam.LOADER_CONFIG_NEEDS.items()) + \
            f'CONFIG_BOOTCOMMAND="{self.fam.LOADER_BOOT_COMMAND}"\n'
        self.put("l/b1/.config", config.encode())
        self.put("l/b1/u-boot-sunxi-with-spl.bin", loader(self.fam))
        with open(os.path.join(ROOT, "devices", DEVICE, "default.json")) as fh:
            default = json.load(fh)
        default["candidate"]["kernel"] = {"name": "b1", "file": "b1/Image", "format": "raw"}
        default = self.put("default.json", json.dumps(default).encode())
        pins = copy.deepcopy(self.pins)
        pins["kernel"]["pins"] = {"b1/Image": sha(kernel()), "b1/trimui-brick.dtb": sha(dtb)}
        built = {"b1": {"sha256": sha(loader(self.fam)), "size": len(loader(self.fam)), "set": "outputs",
                        "config_sha256": sha(config.encode()), "memory_type": "lpddr3"}}
        device_dir = os.path.join(ROOT, "devices", DEVICE)
        facts = common.load_device_facts(device_dir, pins)
        s = dict(candidate=kit is None, default_path=default, device_dir=device_dir, device_facts=facts,
                 from_default=kit is None, frontend=None, games_on=False, kernel_dir=os.path.join(self.tmp, "k"), kit=kit,
                 loader_dir=os.path.join(self.tmp, "l"), pins=pins, warnings=[], work_dir=self.tmp, **kw)
        with unittest.mock.patch.object(self.fam, "load_built_loader_pins", return_value=built):
            s.update(self.fam.load_boot(**s))
        s.update(release.load(**s))
        s.update(overlay_hashes={}, system=os.path.join(ROOT, "system"), word="diag")
        s.update(self.fam.kernel_words(**s))
        return s

    def test_the_plain_image_s_boot_files(self):
        s = self.steps()
        # One tree, under its own name: the loader is for one memory type, whose rail the tree leaves as it is.
        self.assertEqual(sorted(s["system_boot"]), ["Image-b1", "extlinux/extlinux.conf", "trimui-brick.dtb"])
        self.assertEqual(s["system_boot"]["trimui-brick.dtb"], tree())
        self.assertEqual(s["trees"]["trimui-brick.dtb"]["report"]["vdd_dram"]["microvolt"], list(RAIL))
        self.assertEqual(s["memory_rails"], {})
        self.assertIsNone(s["loader_upgrade"])
        text = s["system_boot"]["extlinux/extlinux.conf"].decode()
        self.assertIn("  LINUX /boot/Image-b1\n  FDT /boot/trimui-brick.dtb\n", text)
        words = re.search(r"APPEND (.*)", text).group(1).split(" ")
        # The system partition and the start's words are the loader's (the boot control record).
        self.assertEqual(words[:2], ["root=/dev/mmcblk0p${pp_slot}", "${pp_bc}"])
        self.assertIn("mem_sleep_default=s2idle", words)
        self.assertEqual(words[-2:], ["frontend=diag", "pp_screen=1024x768"])
        self.assertEqual(s["on_boot"], {"card.txt": b"LAYOUT=1\nLOADER=b1\nLOADER_CAPS=ppslot\n"})
        self.assertTrue(s["wireless_on"])
        self.assertEqual((s["release"]["device"], s["release"]["chip"]), (DEVICE, "a133p"))

    def test_the_kits(self):
        for name in ("tester-trimui-brick", "update-trimui-brick", "slots-trimui-brick"):
            with self.subTest(kit=name):
                kit = testkit.load_kit(os.path.join(ROOT, "tests", "kits", name), DEVICE)
                s = self.steps(kit=kit)
                text = s["system_boot"]["extlinux/extlinux.conf"].decode()
                self.assertIn(" pp_testlog=1 ", text)
                self.assertTrue(s["release"]["version"]["development"])
                self.assertLessEqual(max(len(line) for line in s["readme"].splitlines()), 64)

    def test_a_tree_that_leaves_bl31_open_is_refused(self):
        with self.assertRaisesRegex(common.BuildError, "no /reserved-memory node"):
            self.steps(tree(reserved=False))

    def test_the_h700_s_data_is_refused(self):
        rails = {"memory": {"vdd_dram_mv": {"lpddr3": 1200, "lpddr4": 1100}}}
        real = self.fam.device_data(self.pins)
        with unittest.mock.patch.object(self.fam, "device_data",
                                        return_value=dict(real, data=dict(real["data"], **rails))), \
                self.assertRaisesRegex(common.BuildError, "loader is built for one type"):
            self.fam.load_device_record(self.pins)
        device = self.fam.load_device_record(self.pins)
        self.assertEqual(self.fam.check_panels(self.pins, device), {})
        with self.assertRaisesRegex(common.BuildError, "panel is in its device tree"):
            self.fam.check_panels(self.pins, dict(device, panels=[]))

    def test_both_loaders_have_the_layout_s_boot_command(self):
        for name in ("u-boot.fragment", "u-boot-plain.fragment"):
            with open(os.path.join(ROOT, "chips", "a133p", "loader", name)) as fh:
                command = re.search(r'^CONFIG_BOOTCOMMAND="(.*)"$', fh.read(), re.M).group(1)
            self.assertEqual(command, self.fam.LOADER_BOOT_COMMAND, name)

    def test_no_image_before_the_builds_are_pinned(self):
        """While the chip is in bring-up (tools/locks.py PENDING), its image is refused, not built from what is there."""
        if "chips/a133p/loader/pins.json" not in common.locks.PENDING:
            self.skipTest("the A133P's builds are pinned")
        r = subprocess.run([sys.executable, "-I", os.path.join(ROOT, "tools", "build_image.py"), "--device", DEVICE,
                            "--candidate", "--out", os.path.join(self.tmp, "o"), "--work-dir", os.path.join(self.tmp, "w")],
                           capture_output=True, text=True, stdin=subprocess.DEVNULL)
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn("loader b1 is not a build pinned in chips/a133p/loader/pins.json", r.stderr)
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "o")))


class Radio(unittest.TestCase):
    """The XR829: no firmware in any image, and a program that starts its Bluetooth."""

    def setUp(self):
        self.pins = common.load_pins_parts(ROOT, "manifest/trimui-brick-image-inputs.json", lambda part, where: None)
        self.manifest = wireless.firmware_manifest(self.pins)
        self.record = wireless.load_record(os.path.join(ROOT, "devices", DEVICE), self.pins, self.manifest, required=True)

    def changed(self, change):
        real = common.device_data

        def data(repo_root, device):
            out = copy.deepcopy(real(repo_root, device))
            change(out["data"]["wireless"])
            return out
        with unittest.mock.patch.object(common, "device_data", data):
            return wireless.load_record(os.path.join(ROOT, "devices", DEVICE), self.pins, self.manifest)

    def test_no_firmware_in_the_image(self):
        r = self.record["record"]
        self.assertEqual(wireless.load_firmware(r["firmware_files"], "x", self.manifest)["files"], {})
        self.assertEqual(r["bluetooth"]["firmware_files"], [])
        self.assertEqual(wireless.device_firmware_link(r), {"lib/firmware/xr829": "/run/ppfw/xr829"})
        with open(os.path.join(ROOT, self.manifest)) as fh:
            self.assertNotIn("xr829/", json.dumps(json.load(fh)["files"]))
        # Every other device: no link.
        for device in ("rg-sp", "a10mini-v4"):
            self.assertEqual(wireless.device_firmware_link(common.device_data(ROOT, device)["data"]["wireless"]), {})

    def graphics(self, change=lambda g: None, manifest=None):
        """load_graphics on the chip's own section with stand-ins for its packages' outputs."""
        elf = {"libvulkan.so.1", "libEGL_mesa.so.0", "libgbm.so.1", "libgallium-27.0.0-devel.so"}
        data = {"powervr_mesa_icd.json": b'{"ICD": {"library_path": "/usr/lib/aarch64-linux-gnu/libvulkan_powervr_mesa.so"}}',
                "50_mesa.json": b'{"ICD": {"library_path": "libEGL_mesa.so.0"}}'}
        pins = copy.deepcopy(self.pins)
        for name, pin in pins["graphics"]["binaries"].items():
            pin.update(sha256="0" * 64, bytes=1)
        change(pins["graphics"])
        taken = {"files": {"lib/firmware/powervr/x.fw": {"data": b"fw"}}}
        with unittest.mock.patch.object(common, "read_pinned", lambda root, pin, what: data.get(pin["output"], pin["output"].encode())), \
                unittest.mock.patch.object(games, "elf_dynamic", lambda blob, rel: {"soname": blob.decode() if blob.decode() in elf else None}), \
                unittest.mock.patch.object(wireless, "load_firmware", lambda names, *_a: taken):
            return games.load_graphics(pins, "chip.json", self.manifest)["files"]

    def test_the_gpu_driver_from_its_packages(self):
        files = self.graphics()
        self.assertEqual(files["etc/modprobe.d/paperplane.conf"]["data"], b"options powervr exp_hw_support=1\n")
        for rel in ("usr/lib/aarch64-linux-gnu/libvulkan.so.1", "usr/lib/aarch64-linux-gnu/gbm/dri_gbm.so",
                    "usr/share/vulkan/icd.d/powervr_mesa_icd.json", "lib/firmware/powervr/x.fw"):
            self.assertIn(rel, files)
        # Every output that a package names, once.
        for package in ("mesa-powervr", "vulkan-loader"):
            with open(os.path.join(ROOT, "packages", package, "package.json")) as fh:
                outputs = set(json.load(fh)["build"]["outputs"]) - {"LICENSE"}
            self.assertEqual({p["output"] for p in self.pins["graphics"]["binaries"].values() if p["package"] == package},
                             outputs)

    def test_the_gpu_driver_refusals(self):
        def lib(**change):
            return lambda g: g["binaries"]["libgbm.so.1"].update(change)
        for change, why in ((lib(sha256=None), "no lock yet"), (lib(installed_as="/usr/bin/x"), "no library"),
                            (lib(installed_as="/usr/lib/aarch64-linux-gnu/libother.so"), "its soname is"),
                            (lambda g: g["binaries"].pop("libEGL_mesa.so.0"), "not one of the libraries"),
                            (lambda g: g.update(module_options={"powervr": {"a b": "1"}}), "module_options")):
            with self.subTest(why=why), self.assertRaisesRegex(common.BuildError, why):
                self.graphics(change)
        # The committed pins: no hash before the first build in the SDK.
        with self.assertRaisesRegex(common.BuildError, "no lock yet"):
            games.load_graphics(self.pins, "chip.json", self.manifest)

    def test_device_firmware_conf(self):
        item = self.record["record"]["device_firmware"]
        with tempfile.TemporaryDirectory() as stage:
            wireless.stage_device_firmware(stage, self.record["record"])
            self.assertEqual(os.readlink(os.path.join(stage, "lib/firmware/xr829")), "/run/ppfw/xr829")
            out = subprocess.run(["sh", "-c", '. "$1"; echo "$PPFW_DIR|$PPFW_FILES|$PPFW_MAX|$PPFW_DISK|$PPFW_PART|'
                                  '$PPFW_OFFSET|$PPFW_FROM"', "sh", os.path.join(stage, wireless.PPFW_CONF)],
                                 capture_output=True, text=True, check=True).stdout
        self.assertEqual(out, f"xr829|{' '.join(item['files'])}|1048576|mmcblk2|rootfs|{101376 * 512}|/lib/firmware\n")
        without = {k: v for k, v in item.items() if k not in wireless.DEVICE_FIRMWARE_UPDATE_KEYS}
        self.assertNotIn("PPFW_IMAGE", wireless.device_firmware_conf(without))
        self.changed(lambda w: w.update(device_firmware=without))

    def test_device_firmware_refusals(self):
        good = self.record["record"]["device_firmware"]
        for change in ({"folder": "../x"}, {"files": []}, {"files": ["a/b"]}, {"files": ["a", "a"]}, {"max_bytes": 0},
                       {"disk": "sda"}, {"partition": "a b"}, {"offset_bytes": "1"}, {"from": "/a/../b"}, {"more": 1},
                       {"update_file": "a/b"}, {"update_file_url": "http://x"}):
            item = {**good, **change}
            with self.subTest(item=item), self.assertRaisesRegex(common.BuildError, "device_firmware"):
                self.changed(lambda w: w.update(device_firmware=item))
        with self.assertRaisesRegex(common.BuildError, "an image holds none of them"):
            self.changed(lambda w: w.update(firmware_files=["xr829/fw_xr829.bin"]))

    def test_bluetooth_starts_with_its_program(self):
        bt = bluetooth.load_record(self.record, self.manifest)
        trees = {"7.2.0-x": {"sets": {"bt": {"order": [m["path"] for m in bt["modules"]]}}}}
        conf = bluetooth.device_conf(self.record["record"], bt, trees)
        self.assertIn("\nPPBT_ATTACH=ppxrbt\n", conf)
        for word in ("PPBT_ENABLE_", "PPBT_WAKE_"):
            self.assertNotIn(word, conf)
        self.assertIn("\nPPBT_HOST=4021000.mmc\n", conf)
        subprocess.run(["sh", "-n"], input=conf, text=True, check=True)
        enable = {"chip": "300b000.pinctrl", "offset": 211, "pin": "PG19", "low_ms": 1000}
        with self.assertRaisesRegex(common.BuildError, "without enable and device_wake"):
            bluetooth.load_record(self.changed(lambda w: w["bluetooth"].update(enable=enable)), self.manifest)
        with self.assertRaisesRegex(common.BuildError, "firmware_files"):
            bluetooth.load_record(self.changed(lambda w: w.pop("device_firmware")), self.manifest)


if __name__ == "__main__":
    unittest.main()
