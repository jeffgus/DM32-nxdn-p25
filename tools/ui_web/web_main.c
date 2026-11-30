// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (c) 2026 Jeff Gustafson
// The firmware's UI simulator (build/current/tests/host/sim) as a WebAssembly module for a web page: the page asks
// for a script to be run (the simulator's own tokens: keys, setup words, wait:MS) and reads the screen back as RGBA.
// Nothing here is the radio: the simulator's radio is a stand-in. index.html is the page, build.sh makes both.
#include <stdint.h>
#include <stdbool.h>
#include <stdio.h>
#include <string.h>
#include "ui/gfx.h"
#include "sim/ui_sim.h"

#define EXPORT(name) __attribute__((export_name(#name)))
#define MAX_W 320
#define MAX_H 320

static char script[2048];	// the page writes the script here, and reads the error text back from err
static char err[256];
static uint8_t rgba[MAX_W * MAX_H * 4];
static const sim_geom_t *geom;

// ui_png.c (zlib) is left out: the page draws the screen itself
bool sim_save_png(const char *path, int scale) { (void)path; (void)scale; return false; }
void sim_sheet_begin(int count, int scale) { (void)count; (void)scale; }
bool sim_sheet_add(const char *label) { (void)label; return false; }
bool sim_sheet_save(const char *path) { (void)path; return false; }

EXPORT(web_script) char *web_script(void) { return script; }
EXPORT(web_script_size) int web_script_size(void) { return (int)sizeof script; }
EXPORT(web_err) char *web_err(void) { return err; }
EXPORT(web_pixels) uint8_t *web_pixels(void) { return rgba; }
EXPORT(web_width) int web_width(void) { return gfx_width(); }
EXPORT(web_height) int web_height(void) { return gfx_height(); }
EXPORT(web_now) uint32_t web_now(void) { return sim_now(); }

// Start over with the geometry named in the script buffer (empty: the one in use). False: no such geometry
EXPORT(web_reset) int web_reset(void)
{
	if (script[0] != '\0') {
		const sim_geom_t *g = sim_geom_find(script);
		if (g == NULL || g->w > MAX_W || g->h > MAX_H)
			return 0;
		geom = g;
	}
	if (geom == NULL)
		geom = sim_geom_find("240x320i10x5");
	sim_reset(geom, SIM_MAP_K);
	return 1;
}

// Run the script in the buffer. 1 done, 0 failed with the reason in web_err
EXPORT(web_run) int web_run(void)
{
	script[sizeof script - 1] = '\0';
	err[0] = '\0';
	return sim_run(script, err, sizeof err) ? 1 : 0;
}

// The screen as last drawn into web_pixels, a row after a row, 4 octets a pixel
EXPORT(web_draw) void web_draw(void)
{
	int w = gfx_width(), h = gfx_height();
	bool mono = gfx_bpp() == 1;
	uint8_t *p = rgba;
	if (w > MAX_W || h > MAX_H)
		return;
	for (int y = 0; y < h; y++) {
		for (int x = 0; x < w; x++) {
			color_t c = gfx_get_pixel(x, y);
			if (mono) {
				p[0] = p[1] = p[2] = c ? 0 : 255;
			} else {
				p[0] = (uint8_t)(((c >> 11) & 31) * 255 / 31);
				p[1] = (uint8_t)(((c >> 5) & 63) * 255 / 63);
				p[2] = (uint8_t)((c & 31) * 255 / 31);
			}
			p[3] = 255;
			p += 4;
		}
	}
}
