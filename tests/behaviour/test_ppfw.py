#!/usr/bin/env python3
"""Tests of ppfw, which takes a radio's firmware from the device's own vendor system.

    python3 -I tests/behaviour/test_ppfw.py

The script under the host's sh (or BusyBox's, when there is one), with a folder for the vendor's partition and stand-ins
for mount, umount, blockdev, losetup and modprobe that note how they were called. Mounting a real partition is not
tested here.
"""

import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LIB = os.path.join(ROOT, "system", "lib", "paperplane")
FILES = {"boot_x.bin": b"boot", "fw_x.bin": b"firmware" * 100}
SHELL = [shutil.which("busybox"), "sh"] if shutil.which("busybox") else ["sh"]


class Ppfw(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.mkdtemp(prefix="pp-ppfw-")
        self.addCleanup(shutil.rmtree, self.t, ignore_errors=True)
        for d in ("run/paperplane", "etc/ppfw", "proc", "bin", "vendor/lib/firmware", "mnt/games", "dev",
                  "sys/class/block/mmcblk2", "sys/class/block/mmcblk2p4", "sys/class/block/mmcblk2p5"):
            os.makedirs(self.path(d))
        self.write("etc/ppfw/device.conf", f"PPFW_DIR=x\nPPFW_FILES='{' '.join(FILES)}'\nPPFW_MAX=4096\n"
                   "PPFW_DISK=mmcblk2\nPPFW_PART=rootfs\nPPFW_OFFSET=1024\nPPFW_FROM=/lib/firmware\n"
                   "PPFW_IMAGE=dev.awimg\nPPFW_IMAGE_PART=rootfs.fex\nPPFW_URL=https://example.com/fw\n")
        self.write("sys/class/block/mmcblk2p4/uevent", "DEVTYPE=partition\nPARTNAME=boot\n")
        self.write("sys/class/block/mmcblk2p5/uevent", "DEVTYPE=partition\nPARTNAME=rootfs\n")
        self.write("proc/mounts", "/dev/mmcblk0p3 /mnt/games vfat rw 0 0\n")
        for name, data in FILES.items():
            self.write(f"vendor/lib/firmware/{name}", data)
        note = f'echo "${{0##*/}} $*" >>{self.t}/calls\n'
        self.tool("mount", note + f'for d in "$@"; do :; done; cp -r {self.t}/vendor/. "$d"\n')
        self.tool("umount", note + 'rm -rf "$1"/*\n')
        self.tool("setro", note)
        self.tool("modprobe", note)
        self.tool("busybox", 'exec "$@"\n')
        self.tool("losetup", note + '[ "$1" = -f ] && echo /dev/loop0; exit 0\n')

    def path(self, rel):
        return os.path.join(self.t, rel)

    def write(self, rel, data):
        with open(self.path(rel), "wb") as fh:
            fh.write(data if isinstance(data, bytes) else data.encode())

    def tool(self, name, text):
        self.write("bin/" + name, "#!/bin/sh\n" + text)
        os.chmod(self.path("bin/" + name), 0o755)

    def ppfw(self):
        env = {"PATH": os.environ["PATH"], "PAPERPLANE_LIB": LIB, "PAPERPLANE_ROOT": self.t, "PPFW_T_DISK": "1",
               "PROC": self.path("proc"), "RUN_DIR": self.path("run/paperplane"), "GAMES_MNT": self.path("mnt/games"),
               "PPFW_SYS": self.path("sys"), "PAPERPLANE_BUSYBOX": self.path("bin/busybox")}
        for name in ("mount", "umount", "setro", "losetup", "modprobe"):
            env["PPFW_" + name.upper()] = self.path("bin/" + name)
        return subprocess.run(SHELL + [os.path.join(LIB, "ppfw")], env=env, capture_output=True, text=True, timeout=60)

    def read(self, rel):
        try:
            with open(self.path(rel), "rb") as fh:
                return fh.read()
        except FileNotFoundError:
            return None

    def calls(self):
        return (self.read("calls") or b"").decode().splitlines()

    def check_ready(self, *places):
        for place in places or ("run/ppfw/x",):
            self.assertEqual({n: self.read(f"{place}/{n}") for n in FILES}, FILES, place)
        self.assertIsNone(self.read("run/ppfw/error"))
        self.assertFalse(os.path.exists(self.path("run/ppfw/lock")))

    def check_failed(self, r, why):
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertEqual(self.read("run/ppfw/error"), why.encode() + b"\n")
        self.assertFalse(os.path.exists(self.path("run/ppfw/x")))
        self.assertFalse(os.path.exists(self.path("run/ppfw/lock")))

    def test_from_the_vendor_system_once(self):
        self.assertEqual(self.ppfw().returncode, 0)
        self.check_ready("run/ppfw/x", "mnt/games/PaperPlane/firmware/x")
        calls = self.calls()
        self.assertEqual([c.split()[0] for c in calls], ["setro", "mount", "umount"])
        self.assertIn("ro,noload", calls[1])
        self.assertIn("dev/mmcblk2p5", calls[1])
        self.assertEqual(self.ppfw().returncode, 0)
        shutil.rmtree(self.path("run/ppfw"))  # the next boot
        self.assertEqual(self.ppfw().returncode, 0)
        self.check_ready()
        self.assertEqual(self.calls(), calls)  # the internal storage was not asked again

    def test_put_on_games_by_a_person(self):
        os.makedirs(self.path("mnt/games/PaperPlane/firmware/x"))
        for name, data in FILES.items():
            self.write(f"mnt/games/PaperPlane/firmware/x/{name}", data)
        self.assertEqual(self.ppfw().returncode, 0)
        self.check_ready()
        self.assertEqual(self.calls(), [])

    def test_a_damaged_copy_on_games_is_replaced(self):
        os.makedirs(self.path("mnt/games/PaperPlane/firmware/x"))
        self.write("mnt/games/PaperPlane/firmware/x/boot_x.bin", b"")
        self.assertEqual(self.ppfw().returncode, 0)
        self.check_ready("run/ppfw/x", "mnt/games/PaperPlane/firmware/x")

    def test_without_games_nothing_is_saved(self):
        self.write("proc/mounts", "")
        self.assertEqual(self.ppfw().returncode, 0)
        self.check_ready()
        self.assertFalse(os.path.exists(self.path("mnt/games/PaperPlane")))

    def test_no_partition_names(self):
        self.write("sys/class/block/mmcblk2p5/uevent", "DEVTYPE=partition\n")
        self.assertEqual(self.ppfw().returncode, 0)
        self.check_ready()
        calls = self.calls()
        self.assertTrue(calls[0].startswith("setro ") and calls[0].endswith("dev/mmcblk2"), calls)
        self.assertTrue(any(c.startswith("losetup -r -o 1024 /dev/loop0") for c in calls), calls)
        self.assertEqual(calls[-1], "losetup -d /dev/loop0")

    def test_failures_name_the_reason(self):
        os.remove(self.path("vendor/lib/firmware/fw_x.bin"))
        self.check_failed(self.ppfw(), "no_files")
        self.write("vendor/lib/firmware/fw_x.bin", b"x" * 5000)
        self.check_failed(self.ppfw(), "no_files")
        self.tool("mount", "exit 1\n")
        self.check_failed(self.ppfw(), "mount")
        self.no_storage()
        self.check_failed(self.ppfw(), "no_internal_storage")

    def image(self, *parts):
        """An IMAGEWTY file with these (name, start) entries; the parts themselves are the mount stand-in's."""
        data = bytearray(1024 * (len(parts) + 1))
        data[:8] = b"IMAGEWTY"
        data[0x3c:0x40] = len(parts).to_bytes(4, "little")
        for i, (name, start) in enumerate(parts):
            at = 1024 * (i + 1)
            data[at + 0x24:at + 0x24 + len(name)] = name.encode()
            data[at + 0x134:at + 0x138] = start.to_bytes(4, "little")
        return bytes(data)

    def no_storage(self):
        for n in ("mmcblk2p4", "mmcblk2p5", "mmcblk2"):
            shutil.rmtree(self.path("sys/class/block/" + n))

    def test_from_the_vendors_update_file(self):
        self.no_storage()
        os.makedirs(self.path("mnt/games/PaperPlane/firmware"))
        for place in ("mnt/games/dev.awimg", "mnt/games/PaperPlane/firmware/dev.awimg"):
            with self.subTest(place=place):
                self.write(place, self.image(("boot.fex", 4096), ("/a/rootfs.fex", 3000000000)))
                self.assertEqual(self.ppfw().returncode, 0)
                self.check_ready("run/ppfw/x", "mnt/games/PaperPlane/firmware/x")
                loops = [c for c in self.calls() if c.startswith("losetup")]
                self.assertEqual(loops[1], f"losetup -r -o 3000000000 /dev/loop0 {self.path(place)}")
                self.assertEqual(loops[-1], "losetup -d /dev/loop0")
                for rel in (place, "calls"):
                    os.remove(self.path(rel))
                shutil.rmtree(self.path("run/ppfw"))
                shutil.rmtree(self.path("mnt/games/PaperPlane/firmware/x"))

    def test_an_update_file_replaces_older_files_once(self):
        saved = "mnt/games/PaperPlane/firmware/x"
        new = dict(FILES)
        for name in FILES:
            self.write(f"vendor/lib/firmware/{name}", b"old")
        self.assertEqual(self.ppfw().returncode, 0)
        self.assertEqual(self.read(f"{saved}/fw_x.bin"), b"old")
        for name, data in new.items():
            self.write(f"vendor/lib/firmware/{name}", data)
        self.write("mnt/games/dev.awimg", self.image(("rootfs.fex", 4096)))
        os.remove(self.path("calls"))
        shutil.rmtree(self.path("run/ppfw"))  # the next boot
        self.assertEqual(self.ppfw().returncode, 0)
        self.check_ready("run/ppfw/x", saved)
        calls = self.calls()
        self.assertTrue(any(c.startswith("losetup -r -o 4096 ") for c in calls), calls)
        self.assertFalse(any(c.startswith("setro") for c in calls), calls)  # the internal storage was not asked
        for gone in (False, True):  # the same file is not read again, and the saved ones stay without it
            with self.subTest(gone=gone):
                if gone:
                    os.remove(self.path("mnt/games/dev.awimg"))
                shutil.rmtree(self.path("run/ppfw"))
                self.assertEqual(self.ppfw().returncode, 0)
                self.check_ready("run/ppfw/x", saved)
                self.assertEqual(self.calls(), calls)
        os.makedirs(self.path("mnt/games/PaperPlane/firmware"), exist_ok=True)
        self.write("mnt/games/PaperPlane/firmware/dev.awimg", self.image(("boot.fex", 1), ("rootfs.fex", 8192)))
        shutil.rmtree(self.path("run/ppfw"))  # another version of it
        self.assertEqual(self.ppfw().returncode, 0)
        self.assertTrue(any(c.startswith("losetup -r -o 8192 ") for c in self.calls()))

    def test_a_bad_update_file_does_not_stop_the_others(self):
        self.write("mnt/games/dev.awimg", b"PK\3\4" + bytes(4096))
        for _ in ("the internal storage", "GAMES"):
            self.assertEqual(self.ppfw().returncode, 0)
            self.check_ready("run/ppfw/x", "mnt/games/PaperPlane/firmware/x")
            shutil.rmtree(self.path("run/ppfw"))
        self.assertEqual(self.read("run/paperplane/firmware.log").count(b"update file not used why=bad_image"), 2)

    def test_the_log_says_which_files(self):
        self.assertEqual(self.ppfw().returncode, 0)
        shutil.rmtree(self.path("run/ppfw"))
        self.assertEqual(self.ppfw().returncode, 0)
        lines = self.read("run/paperplane/firmware.log").decode().splitlines()
        sums = " ".join(f"{n}={hashlib.sha256(d).hexdigest()[:12]}" for n, d in FILES.items())
        self.assertEqual([line.split(" ", 1)[1] for line in lines],
                         [f"ready from=mmcblk2p5 saved=1 {sums}", f"ready from=games {sums}"])

    def test_a_bad_update_file(self):
        self.no_storage()
        for data in (b"", b"PK\3\4" + bytes(4096), self.image(("boot.fex", 4096)), self.image(("rootfs.fex", 0)),
                     self.image(("rootfs.fex", 4096))[:1100]):
            self.write("mnt/games/dev.awimg", data)
            self.check_failed(self.ppfw(), "bad_image")
        self.assertEqual(self.calls(), [])

    def test_the_note_when_nothing_has_them(self):
        self.no_storage()
        self.check_failed(self.ppfw(), "no_internal_storage")
        note = self.read("mnt/games/PaperPlane/firmware/README.txt").decode()
        self.assertTrue(os.path.isdir(self.path("mnt/games/PaperPlane/firmware/x")))
        for word in (*FILES, "dev.awimg", "https://example.com/fw", "PaperPlane/firmware/x", "(no_internal_storage)"):
            self.assertIn(word, note)
        self.assertEqual(note.count("\n"), note.count("\r\n"))
        self.write("mnt/games/dev.awimg", self.image(("rootfs.fex", 4096)))
        self.assertEqual(self.ppfw().returncode, 0)
        self.assertIsNone(self.read("mnt/games/PaperPlane/firmware/README.txt"))

    def test_a_dead_holders_lock(self):
        dead = subprocess.Popen(["true"])
        dead.wait()
        os.makedirs(self.path("run/ppfw/lock"))
        self.write("run/ppfw/lock/pid", f"{dead.pid}\n")
        self.assertEqual(self.ppfw().returncode, 0)
        self.check_ready()

    def test_other_devices(self):
        os.remove(self.path("etc/ppfw/device.conf"))
        self.assertEqual(self.ppfw().returncode, 0)
        self.assertEqual(self.calls(), [])
        self.assertFalse(os.path.exists(self.path("run/ppfw")))


if __name__ == "__main__":
    unittest.main()
