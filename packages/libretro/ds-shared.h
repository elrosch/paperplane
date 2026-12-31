/* SPDX-License-Identifier: GPL-3.0-or-later */
/* What the Nintendo DS cores share, so that they look and play the same and take each other's saves: the layouts of the
 * two screens, the button that swaps them, the stylus pointer and the save chips' sizes. C and C++. */
#ifndef DS_SHARED_H
#define DS_SHARED_H
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <string.h>

enum { DSS_W = 256, DSS_H = 192, DSS_MAX_W = 720, DSS_MAX_H = 720 };
enum { DSS_LARGE_SMALL, DSS_STACKED, DSS_SIDE_BY_SIDE, DSS_SINGLE, DSS_LAYOUTS };
enum { DSS_4_3, DSS_3_2, DSS_1_1, DSS_SHAPES };
enum { DSS_HOLD = 30, DSS_SHOWN = 90, DSS_DEAD = 6000 };

static const char *const dss_layout_names[DSS_LAYOUTS] = { "large-small", "stacked", "side-by-side", "single" };
static const char *const dss_shape_names[DSS_SHAPES] = { "4:3", "3:2", "1:1" };

struct dss_place { int x, y, w, h; }; /* in the picture; w 0: not shown */

/* A layout's picture has the panel's shape. With a small screen it also has the panel's size, or that screen would lose
 * the detail it has left. The others stay at the DS's own size for the GPU to enlarge. */
static const struct dss_layout { int w, h; struct dss_place at[2]; } dss_layouts[DSS_LAYOUTS][DSS_SHAPES] = {
	{ { 640, 480, { { 64, 0, 512, 384 }, { 256, 384, 128, 96 } } },
	  { 720, 480, { { 0, 48, 512, 384 }, { 512, 162, 208, 156 } } },
	  { 720, 720, { { 104, 0, 512, 384 }, { 136, 384, 448, 336 } } } },
	{ { 512, 384, { { 128, 0, 256, 192 }, { 128, 192, 256, 192 } } },
	  { 576, 384, { { 160, 0, 256, 192 }, { 160, 192, 256, 192 } } },
	  { 384, 384, { { 64, 0, 256, 192 }, { 64, 192, 256, 192 } } } },
	{ { 512, 384, { { 0, 96, 256, 192 }, { 256, 96, 256, 192 } } },
	  { 516, 344, { { 2, 76, 256, 192 }, { 258, 76, 256, 192 } } },
	  { 512, 512, { { 0, 160, 256, 192 }, { 256, 160, 256, 192 } } } },
	{ { 256, 192, { { 0, 0, 256, 192 }, { 0, 0, 0, 0 } } },
	  { 288, 192, { { 16, 0, 256, 192 }, { 0, 0, 0, 0 } } },
	  { 256, 256, { { 0, 32, 256, 192 }, { 0, 0, 0, 0 } } } },
};

struct dss {
	int layout, shape;
	bool swapped;       /* the bottom screen has the first place */
	int held;           /* frames the layout button has been down */
	int px, py;         /* the pointer on the bottom screen, in 1/256 pixels */
	int run, shown;     /* frames it has moved in a row, frames it stays visible */
	const struct dss_layout *cleared;
	bool cleared_swap;
	uint32_t row[DSS_H][448];
	uint32_t out[DSS_MAX_W * DSS_MAX_H];
};

struct dss_pad { bool swap, touch; int x[2], y[2]; }; /* the buttons, and both sticks */

static inline void dss_init(struct dss *s)
{
	memset(s, 0, sizeof *s);
	s->px = DSS_W / 2 << 8;
	s->py = DSS_H / 2 << 8;
}

static inline int dss_named(const char *const *names, int count, const char *value, int otherwise)
{
	for (int i = 0; value && i < count; i++)
		if (!strcmp(names[i], value)) return i;
	return otherwise;
}

static inline const struct dss_layout *dss_picture(const struct dss *s) { return &dss_layouts[s->layout][s->shape]; }

static inline const struct dss_place *dss_bottom(const struct dss *s) { return &dss_picture(s)->at[s->swapped ? 0 : 1]; }

static inline int dss_step(int value, int most)
{
	int size = value < 0 ? -value : value;
	if (size <= DSS_DEAD) return 0;
	size = (int)((int64_t)(size - DSS_DEAD) * most / (32767 - DSS_DEAD));
	return value < 0 ? -size : size;
}

/* A frame's buttons and sticks. True while the stylus is down, at x, y. s->layout changes when the button is held. */
static inline bool dss_input(struct dss *s, const struct dss_pad *pad, int *x, int *y)
{
	if (pad->swap) {
		if (++s->held == DSS_HOLD) s->layout = (s->layout + 1) % DSS_LAYOUTS;
	} else {
		if (s->held > 0 && s->held < DSS_HOLD) s->swapped = !s->swapped;
		s->held = 0;
	}
	if (!dss_bottom(s)->w) {
		s->shown = s->run = 0;
		return false;
	}
	/* From one pixel a frame to four, so that a short push moves it finely even when the D-pad is the stick. */
	const int most = 256 + (s->run < 24 ? s->run : 24) * 32;
	int dx = 0, dy = 0;
	for (int i = 0; i < 2; i++) {
		dx += dss_step(pad->x[i], most);
		dy += dss_step(pad->y[i], most);
	}
	s->run = dx || dy ? s->run + 1 : 0;
	s->px += dx;
	s->py += dy;
	s->px = s->px < 0 ? 0 : s->px > (DSS_W << 8) - 1 ? (DSS_W << 8) - 1 : s->px;
	s->py = s->py < 0 ? 0 : s->py > (DSS_H << 8) - 1 ? (DSS_H << 8) - 1 : s->py;
	if (dx || dy || pad->touch) s->shown = DSS_SHOWN;
	else if (s->shown) s->shown--;
	*x = s->px >> 8;
	*y = s->py >> 8;
	return pad->touch;
}

/* A libretro pointer (-0x7FFF to 0x7FFF over the whole picture) on the bottom screen. */
static inline bool dss_point(const struct dss *s, int px, int py, int *x, int *y)
{
	const struct dss_place *at = dss_bottom(s);
	const int ox = (px + 0x7FFF) * dss_picture(s)->w / 0xFFFF - at->x, oy = (py + 0x7FFF) * dss_picture(s)->h / 0xFFFF - at->y;
	if (ox < 0 || oy < 0 || ox >= at->w || oy >= at->h) return false;
	*x = ox * DSS_W / at->w;
	*y = oy * DSS_H / at->h;
	return true;
}

/* b's share of the mix in 1/256. */
static inline uint32_t dss_mix(uint32_t a, uint32_t b, uint32_t share)
{
	const uint32_t rb = ((a & 0xFF00FF) * (256 - share) + (b & 0xFF00FF) * share) >> 8 & 0xFF00FF;
	const uint32_t g = ((a & 0x00FF00) * (256 - share) + (b & 0x00FF00) * share) >> 8 & 0x00FF00;
	return rb | g;
}

/* Where pixel i of `to` pixels takes its colour from in `from`: the first of two neighbours and the second's share.
 * Enlarged, a pixel mixes only where it lies over an edge, so the picture stays sharp. */
static inline int dss_source(int i, int from, int to, uint32_t *share)
{
	if (to < from) {
		const int at = ((2 * i + 1) * from * 128) / to - 128;
		*share = (uint32_t)(at & 255);
		return at >> 8;
	}
	const int start = i * from, end = start + from, first = start / to;
	*share = end > (first + 1) * to ? (uint32_t)((end - (first + 1) * to) * 256 / from) : 0;
	return first;
}

static inline void dss_scale(struct dss *s, const uint32_t *__restrict screen, const struct dss_place *at, int pitch)
{
	uint32_t *out = s->out + at->y * pitch + at->x;
	int from[448];
	uint32_t share[448];
	for (int x = 0; x < at->w; x++) from[x] = dss_source(x, DSS_W, at->w, &share[x]);
	for (int y = 0; y < DSS_H; y++) {
		const uint32_t *__restrict in = screen + y * DSS_W;
		uint32_t *__restrict row = s->row[y];
		for (int x = 0; x < at->w; x++) row[x] = share[x] ? dss_mix(in[from[x]], in[from[x] + 1], share[x]) : in[from[x]];
	}
	for (int y = 0; y < at->h; y++) {
		uint32_t part;
		const int first = dss_source(y, DSS_H, at->h, &part);
		const uint32_t *__restrict a = s->row[first], *__restrict b = s->row[part ? first + 1 : first];
		uint32_t *__restrict to = out + y * pitch;
		if (!part) memcpy(to, a, (size_t)at->w * 4);
		else for (int x = 0; x < at->w; x++) to[x] = dss_mix(a[x], b[x], part);
	}
}

static inline uint32_t dss_half(uint32_t a, uint32_t b) { return ((a & 0xFEFEFE) >> 1) + ((b & 0xFEFEFE) >> 1); }

/* At half the size, each pixel is the mean of four. dss_scale gives the same for more work. */
static inline void dss_halve(uint32_t *__restrict out, const uint32_t *__restrict screen, int pitch)
{
	for (int y = 0; y < DSS_H / 2; y++, out += pitch, screen += DSS_W * 2)
		for (int x = 0; x < DSS_W / 2; x++)
			out[x] = dss_half(dss_half(screen[x * 2], screen[x * 2 + 1]), dss_half(screen[DSS_W + x * 2], screen[DSS_W + x * 2 + 1]));
}

static inline void dss_draw(struct dss *s, const uint32_t *__restrict screen, const struct dss_place *at, int pitch)
{
	uint32_t *__restrict out = s->out + at->y * pitch + at->x;
	if (!at->w) return;
	if (at->w == DSS_W) {
		for (int y = 0; y < DSS_H; y++) memcpy(out + y * pitch, screen + y * DSS_W, DSS_W * 4);
	} else if (at->w == DSS_W * 2) {
		for (int y = 0; y < DSS_H; y++, out += 2 * pitch, screen += DSS_W) {
			for (int x = 0; x < DSS_W; x++) out[x * 2] = out[x * 2 + 1] = screen[x];
			memcpy(out + pitch, out, DSS_W * 2 * 4);
		}
	} else if (at->w == DSS_W / 2) {
		dss_halve(out, screen, pitch);
	} else {
		dss_scale(s, screen, at, pitch);
	}
}

/* A white cross with a dark edge, cut at the bottom screen's edges. */
static inline void dss_pointer(struct dss *s, const struct dss_layout *l)
{
	const struct dss_place *at = dss_bottom(s);
	const int unit = at->w >= 448 ? 2 : 1, arm = 5 * unit;
	const int cx = at->x + (s->px * at->w / DSS_W >> 8), cy = at->y + (s->py * at->h / DSS_H >> 8);
	for (int y = -arm - unit; y < arm + 2 * unit; y++)
		for (int x = -arm - unit; x < arm + 2 * unit; x++) {
			const bool wide = x >= 0 && x < unit, high = y >= 0 && y < unit;
			const bool near_x = x >= -unit && x < 2 * unit, near_y = y >= -unit && y < 2 * unit;
			const int px = cx + x, py = cy + y;
			if (!near_x && !near_y) continue;
			if (px < at->x || py < at->y || px >= at->x + at->w || py >= at->y + at->h) continue;
			s->out[py * l->w + px] = (wide && y >= -arm && y < arm + unit) || (high && x >= -arm && x < arm + unit) ? 0xFFFFFF : 0x202020;
		}
}

/* The picture, dss_picture(s) in size, from the two screens. */
static inline const uint32_t *dss_compose(struct dss *s, const uint32_t *top, const uint32_t *bottom)
{
	const struct dss_layout *l = dss_picture(s);
	if (s->cleared != l || s->cleared_swap != s->swapped) {
		memset(s->out, 0, (size_t)l->w * l->h * 4);
		s->cleared = l;
		s->cleared_swap = s->swapped;
	}
	dss_draw(s, s->swapped ? bottom : top, &l->at[0], l->w);
	dss_draw(s, s->swapped ? top : bottom, &l->at[1], l->w);
	if (s->shown) dss_pointer(s, l);
	return s->out;
}

enum { DSS_CHIP_MOST = 8 << 20 };

/* The save chip a file of this size is for. Up to 1 KB more than a chip is a trailer some emulators add (.dsv's 122
 * bytes); any other size goes on the next larger chip. */
static inline size_t dss_chip(size_t size)
{
	size_t chip = 512;
	while (chip < DSS_CHIP_MOST && size > chip + 1024) chip = chip == 512 ? 8 << 10 : chip == 8 << 10 ? 64 << 10 : chip * 2;
	return chip;
}
#endif
