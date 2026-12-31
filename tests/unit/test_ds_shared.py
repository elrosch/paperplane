#!/usr/bin/env python3
"""Host tests for what the Nintendo DS cores share (packages/libretro/ds-shared.h): the screens' places, the swap
button, the stylus pointer and the save chips' sizes.

Run with: python3 -I tests/unit/test_ds_shared.py

Runs the header with the host's C compiler. Skipped without one. Writes only its scratch folder (removed afterwards).
"""

import os
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

HARNESS = r"""
#include <stdio.h>
#include <stdlib.h>
#include "ds-shared.h"
#define CHECK(x) do { if (!(x)) { printf("line %d: %s (layout %d, shape %d)\n", __LINE__, #x, s.layout, s.shape); bad = 1; } } while (0)
static struct dss s;
static uint32_t top[DSS_W * DSS_H], bottom[DSS_W * DSS_H];
static int bad, x, y;

static bool frames(int n, struct dss_pad pad)
{
	bool down = false;
	while (n--) down = dss_input(&s, &pad, &x, &y);
	return down;
}

static void places(void)
{
	static const int panel[DSS_SHAPES][2] = { { 640, 480 }, { 720, 480 }, { 720, 720 } };
	const struct dss_layout *l = dss_picture(&s);
	const struct dss_place *a = &l->at[0], *b = &l->at[1];
	CHECK(l->w <= DSS_MAX_W && l->h <= DSS_MAX_H && l->w * panel[s.shape][1] == l->h * panel[s.shape][0]);
	for (int i = 0; i < 2; i++) {
		const struct dss_place *p = &l->at[i];
		CHECK(p->x >= 0 && p->y >= 0 && p->x + p->w <= l->w && p->y + p->h <= l->h && p->w * DSS_H == p->h * DSS_W);
	}
	CHECK((b->w == 0) == (s.layout == DSS_SINGLE));
	CHECK(!b->w || a->x + a->w <= b->x || a->y + a->h <= b->y);
	if (s.layout == DSS_LARGE_SMALL) CHECK(a->w == 512 && l->w == panel[s.shape][0]);
}

/* Each screen in one colour: its place has that colour to its corners, and the rest is black. */
static void picture(void)
{
	const struct dss_layout *l = dss_picture(&s);
	const uint32_t *out = dss_compose(&s, top, bottom);
	for (int i = 0; i < l->w * l->h; i++) {
		uint32_t want = 0;
		for (int k = 0; k < 2; k++) {
			const struct dss_place *p = &l->at[k];
			if (i % l->w >= p->x && i % l->w < p->x + p->w && i / l->w >= p->y && i / l->w < p->y + p->h)
				want = (k == 1) != s.swapped ? 0x0000F0 : 0xF00000;
		}
		if ((out[i] & 0xF0F0F0) != (want & 0xF0F0F0) && !(want && (out[i] & 0xE0E0E0) == (want & 0xE0E0E0))) { CHECK(!"a pixel of the wrong screen"); return; }
	}
}

int main(void)
{
	const struct dss_pad none = { 0 }, l2 = { .swap = true }, r2 = { .touch = true };
	for (int i = 0; i < DSS_W * DSS_H; i++) top[i] = 0xF00000, bottom[i] = 0x0000F0;
	for (int shape = 0; shape < DSS_SHAPES; shape++) {
		dss_init(&s);
		s.shape = shape;
		for (int layout = 0; layout < DSS_LAYOUTS; layout++) {
			CHECK(s.layout == layout);
			places();
			for (int swap = 0; swap < 2; swap++) {
				frames(DSS_SHOWN, none);
				CHECK(!s.shown && s.swapped == swap);
				picture();
				CHECK(frames(1, r2) == (dss_bottom(&s)->w != 0));
				frames(3, l2);
				frames(1, none);
			}
			CHECK(!s.swapped);
			frames(DSS_HOLD - 1, l2);
			CHECK(s.layout == layout);
			frames(200, l2);     /* one step however long, and no swap after it */
			frames(1, none);
			CHECK(!s.swapped);
		}
		CHECK(s.layout == 0);
	}
	dss_init(&s);
	frames(1, (struct dss_pad){ .x = { 32767 } });
	CHECK(x == 129 && y == 96);                       /* a short push: one pixel */
	frames(200, (struct dss_pad){ .x = { 32767 }, .y = { 0, 32767 } });
	CHECK(x == 255 && y == 191);
	frames(400, (struct dss_pad){ .x = { -32768 }, .y = { -32768 } });
	CHECK(x == 0 && y == 0);
	frames(50, (struct dss_pad){ .x = { 5000 } });    /* a worn stick at rest */
	CHECK(x == 0);
	for (int a = 0; a < DSS_LAYOUTS; a++) for (int swap = 0; swap < 2; swap++) {
		s.layout = a; s.swapped = swap;
		const struct dss_layout *l = dss_picture(&s);
		const struct dss_place *p = dss_bottom(&s);
		const int cx = p->x + p->w / 2, cy = p->y + p->h / 2;
		const bool on = dss_point(&s, (int)((cx + .5) * 0xFFFF / l->w) - 0x7FFF, (int)((cy + .5) * 0xFFFF / l->h) - 0x7FFF, &x, &y);
		CHECK(on == (p->w != 0));
		CHECK(!on || (abs(x - 128) < 3 && abs(y - 96) < 3));
	}
	CHECK(dss_chip(1) == 512 && dss_chip(512) == 512 && dss_chip(512 + 122) == 512);
	CHECK(dss_chip(8192 + 122) == 8192 && dss_chip(32768) == 65536 && dss_chip(65536 + 122) == 65536);
	CHECK(dss_chip(100000) == 131072 && dss_chip(524288) == 524288 && dss_chip(8 << 20) == 8 << 20 && dss_chip(20 << 20) == 8 << 20);
	return bad;
}
"""


@unittest.skipUnless(shutil.which("cc"), "no C compiler")
class DsShared(unittest.TestCase):
    def test_screens_buttons_pointer_and_chips(self):
        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(tmp, "t.c"), "w") as fh:
                fh.write(HARNESS)
            program = os.path.join(tmp, "t")
            built = subprocess.run(["cc", "-std=c11", "-O1", "-Wall", "-Wextra", "-Werror", "-fsanitize=address,undefined",
                                    "-I", os.path.join(ROOT, "packages", "libretro"), "-o", program, os.path.join(tmp, "t.c")],
                                   capture_output=True, text=True)
            self.assertEqual(built.returncode, 0, built.stderr)
            r = subprocess.run([program], capture_output=True, text=True)
            self.assertEqual((r.returncode, r.stdout + r.stderr), (0, ""))


if __name__ == "__main__":
    unittest.main()
