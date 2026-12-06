// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (c) 2026 Jeff Gustafson
// ysf_sniff: a recording of a YSF (System Fusion, C4FM) channel (rtl_sdr I/Q or rtl_fm audio) to a dump of every
// frame in it, and a summary of every transmission. Written to compare a Yaesu radio's transmissions with ours.
//
// The front end is p25_sniff's (../p25_sniff/dsp.c, linked by path): discriminator samples through a one-symbol
// integrate filter at about 48 kHz. Here, as in p25_sniff: the frame sync is searched by a least squares fit
// (sample = offset + level x pattern) at every sample, which gives the symbol timing, the deviation, the frequency
// offset and the polarity in one step; the 480 symbols of the frame behind it are then sliced with slow
// decision-directed tracking. What the symbols mean is read with the firmware's own YSF code (core/ysf: the frame
// codec, the receive layer, the voice FEC, the position message), linked from the firmware tree.
//
// Every frame is also handed to the firmware's receive layer (ysf_air_mode.rx_frame), so the dump says whether the
// radio's own decoder would have taken it.
#include <errno.h>
#include <math.h>
#include <stdarg.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "air/air_framer.h"
#include "air/air_syms.h"
#include "ysf/ysf_frame.h"
#include "ysf/ysf_gps.h"
#include "ysf/ysf_rx.h"
#include "ysf/ysf_voice.h"

#include "dsp.h"

#define SYNC_SYMS	20
#define FRAME_SYMS	YSF_FRAME_DIBITS	// 480: 100 ms
#define FIT_MAX		0.70			// a sync candidate: RMS distance from the fitted line, in symbol levels
#define FIT_GOOD	0.35			// one that is counted when no FICH decodes behind it
#define COAST_MAX	3			// frames in a row placed by the transmission's rhythm when their FICH fails
#define TX_GAP_S	0.35			// frames further apart than this belong to another transmission
#define MAX_TX_FRAMES	4096
#define TAPS_SIDE	4			// symbols each side of the pulse fitted to what was received
#define NTAP		(2 * TAPS_SIDE + 1)

// ── Options ──
static struct {
	bool iq, quiet, bits;
} opt;

// ── The samples in hand ──
static float *Y;
static size_t Yn, Ycap;
static int64_t Ybase;
static int64_t scan;
static double sps, rate, t0_s, in_rate;
static double sync_lvl[SYNC_SYMS];
static int fit_at[SYNC_SYMS];
static float fit_w[SYNC_SYMS][4];

static void die(const char *fmt, ...)
{
	va_list ap;

	va_start(ap, fmt);
	fprintf(stderr, "ysf_sniff: ");
	vfprintf(stderr, fmt, ap);
	fprintf(stderr, "\n");
	va_end(ap);
	exit(2);
}

static void out(const char *fmt, ...)
{
	va_list ap;

	if (opt.quiet)
		return;
	va_start(ap, fmt);
	vprintf(fmt, ap);
	va_end(ap);
}

static void cubic_weights(double f, float w[4])
{
	w[0] = (float)(((-f + 2) * f - 1) * f / 2);
	w[1] = (float)(((3 * f - 5) * f * f + 2) / 2);
	w[2] = (float)(((-3 * f + 4) * f + 1) * f / 2);
	w[3] = (float)((f - 1) * f * f / 2);
}

static bool y_has(double t)
{
	int64_t i = (int64_t)floor(t) - Ybase;

	return i >= 1 && i + 2 < (int64_t)Yn;
}

static double y_at(double t)
{
	double fl = floor(t);
	int64_t i = (int64_t)fl - Ybase;
	float w[4];

	if (i < 1 || i + 2 >= (int64_t)Yn)
		return 0;
	cubic_weights(t - fl, w);
	return w[0] * Y[i - 1] + w[1] * Y[i] + w[2] * Y[i + 1] + w[3] * Y[i + 2];
}

// The fit of the frame sync: y = b + a x level. Returns the RMS distance from the line in symbol levels
static double fit_sums(const double *y, double *a, double *b)
{
	static double ss, ssum;
	double sy = 0, ssy = 0, syy = 0, den, sse, aa, bb;

	if (ss == 0)
		for (int k = 0; k < SYNC_SYMS; k++) {
			ss += sync_lvl[k] * sync_lvl[k];
			ssum += sync_lvl[k];
		}
	for (int k = 0; k < SYNC_SYMS; k++) {
		sy += y[k];
		ssy += y[k] * sync_lvl[k];
		syy += y[k] * y[k];
	}
	den = SYNC_SYMS * ss - ssum * ssum;
	aa = (SYNC_SYMS * ssy - ssum * sy) / den;
	bb = (sy - aa * ssum) / SYNC_SYMS;
	sse = syy - bb * sy - aa * ssy;
	*a = aa;
	*b = bb;
	if (aa == 0 || sse < 0)
		return aa == 0 ? 1e9 : 0;
	return sqrt(sse / SYNC_SYMS) / fabs(aa);
}

static double fit_int(int64_t n, double *a, double *b)
{
	double y[SYNC_SYMS];
	int64_t i = n - Ybase;

	if (i + fit_at[0] < 1 || i + 2 >= (int64_t)Yn)
		return 1e9;
	for (int k = 0; k < SYNC_SYMS; k++) {
		const float *p = Y + i + fit_at[k], *w = fit_w[k];

		y[k] = w[0] * p[-1] + w[1] * p[0] + w[2] * p[1] + w[3] * p[2];
	}
	return fit_sums(y, a, b);
}

static double fit_frac(double t, double *a, double *b)
{
	double y[SYNC_SYMS];

	for (int k = 0; k < SYNC_SYMS; k++)
		y[k] = y_at(t - (SYNC_SYMS - 1 - k) * sps);
	return fit_sums(y, a, b);
}

// ── Slicing a frame ──
typedef struct {
	double t0, a, b, tau;
	int n, prev;
	uint8_t *unit;
	// What the slicer saw: the sample at each decision, by the level decided (0..3 = -3, -1, +1, +3)
	double lv_sum[4];
	unsigned lv_n[4];
	double err_sum;
	float ys[FRAME_SYMS];	// the sample at each decision and the level decided (-3..+3, as sliced)
	int8_t ds[FRAME_SYMS];
} slicer_t;

static void slicer_start(slicer_t *s, double t0, double a, double b, uint8_t *unit)
{
	memset(s, 0, sizeof *s);
	s->t0 = t0;
	s->a = a;
	s->b = b;
	s->unit = unit;
}

static int slicer_run(slicer_t *s, int upto)
{
	static const uint8_t DIBIT[4] = { 3, 2, 0, 1 };	// levels -3, -1, +1, +3

	while (s->n < upto) {
		double t = s->t0 + s->n * sps + s->tau, y, v, e;
		int idx, d;

		if (!y_has(t))
			break;
		y = y_at(t);
		v = (y - s->b) / s->a;
		idx = v < -2 ? 0 : v < 0 ? 1 : v < 2 ? 2 : 3;
		d = 2 * idx - 3;
		e = v - d;
		air_sym_put(s->unit, (uint16_t)s->n, DIBIT[idx]);
		// (by the level on the air: an inverted signal's -3 is the sender's +3)
		{
			int lv = s->a < 0 ? 3 - idx : idx;

			s->lv_sum[lv] += y;
			s->lv_n[lv]++;
		}
		s->err_sum += fabs(e);
		if (s->n < FRAME_SYMS) {
			s->ys[s->n] = (float)y;
			s->ds[s->n] = (int8_t)d;
		}
		if (fabs(e) < 1) {
			s->b += 0.02 * s->a * e;
			s->a *= 1 + 0.01 * e * d / 5;
		}
		if (s->n > 0 && d != s->prev) {
			double m = (y_at(t - sps / 2) - s->b) / s->a, late = (m - (d + s->prev) / 2.0) / (d - s->prev);

			if (late > 0.5)
				late = 0.5;
			else if (late < -0.5)
				late = -0.5;
			s->tau -= 0.01 * late * sps;
		}
		s->prev = d;
		s->n++;
	}
	return s->n;
}

// ── Heads: a frame sync with a FICH behind it ──
typedef struct {
	double t0, a, b, fit;
	bool fich_ok, coasted;
	ysf_fich fich;
	uint8_t frame[YSF_FRAME_BYTES];
	slicer_t s;
} head_t;

static double next_frame_at = -1e18;	// where the frame after the last one starts, in samples
static unsigned coast_run;
static unsigned sync_no_fich;

static bool find_head(int64_t from, int64_t to, head_t *h)
{
	for (int64_t n = from; n < to; n++) {
		double a, b, e = fit_int(n, &a, &b), em, ep, ea, eb, t, den;
		int64_t best = n;

		if (e >= FIT_MAX)
			continue;
		for (int64_t m = n + 1; m <= n + (int64_t)sps + 1; m++) {
			double e2 = fit_int(m, &ea, &eb);

			if (e2 < e) {
				e = e2;
				best = m;
			}
		}
		em = fit_int(best - 1, &ea, &eb);
		ep = fit_int(best + 1, &ea, &eb);
		den = em - 2 * e + ep;
		t = (double)best + (den > 1e-9 && em < 1e8 && ep < 1e8 ? 0.5 * (em - ep) / den : 0);
		e = fit_frac(t, &a, &b);
		n = best + (int64_t)(sps / 2);
		if (e >= FIT_MAX)
			continue;
		// I/Q input is in Hz: outer symbols between narrow's 1350 and wide's 2700 Hz, with room either way
		if (opt.iq && (fabs(a) * 3 < 400 || fabs(a) * 3 > 5500))
			continue;
		h->t0 = t - (SYNC_SYMS - 1) * sps;
		h->a = a;
		h->b = b;
		h->fit = e;
		memset(h->frame, 0, sizeof h->frame);
		slicer_start(&h->s, h->t0, a, b, h->frame);
		if (slicer_run(&h->s, FRAME_SYMS) < FRAME_SYMS)
			continue;	// the recording ends inside the frame
		h->fich_ok = ysf_fich_decode(h->frame + YSF_SYNC_BYTES, &h->fich);
		h->coasted = false;
		if (h->fich_ok) {
			coast_run = 0;
			return true;
		}
		// A frame where the last one says the next one goes: kept, its FICH lost
		if (fabs(h->t0 - next_frame_at) < 1.5 * sps && coast_run < COAST_MAX) {
			h->coasted = true;
			coast_run++;
			return true;
		}
		if (e < FIT_GOOD)
			sync_no_fich++;
	}
	return false;
}

// ── Text ──
// A field as it came: in quotes, a space shown as '.', anything not printable as '~'; then the octets
static void put_text(const uint8_t *p, unsigned n)
{
	out("\"");
	for (unsigned i = 0; i < n; i++)
		out("%c", p[i] == ' ' ? '.' : p[i] > 0x20 && p[i] < 0x7F ? p[i] : '~');
	out("\"");
}

static void put_hex(const uint8_t *p, unsigned n)
{
	for (unsigned i = 0; i < n; i++)
		out("%s%02X", i ? " " : "", p[i]);
}

static void text_to(char *dst, const uint8_t *p, unsigned n)
{
	for (unsigned i = 0; i < n; i++)
		dst[i] = p[i] == ' ' ? '.' : p[i] > 0x20 && p[i] < 0x7F ? (char)p[i] : '~';
	dst[n] = 0;
}

static const char *fi_name(uint8_t fi)
{
	static const char *N[4] = { "HC", "CC", "TC", "TEST" };

	return N[fi & 3];
}

static const char *dt_name(uint8_t dt)
{
	static const char *N[4] = { "V/D-1", "DataFR", "DN", "VW" };

	return N[dt & 3];
}

static const char *dt_long(uint8_t dt)
{
	static const char *N[4] = { "V/D mode 1 (DT 0)", "Data FR (DT 1)", "DN, V/D mode 2 (DT 2)", "VW, voice full rate (DT 3)" };

	return N[dt & 3];
}

static const char *cm_name(uint8_t cm)
{
	static const char *N[4] = { "group", "radio-id", "reserved2", "individual" };

	return N[cm & 3];
}

static unsigned bit_diff(const uint8_t *a, const uint8_t *b, unsigned n)
{
	unsigned d = 0;

	for (unsigned i = 0; i < n; i++)
		d += (unsigned)__builtin_popcount((unsigned)(a[i] ^ b[i]));
	return d;
}

// ── The transmission in hand ──
enum { F_DEST, F_SRC, F_DOWN, F_UP, F_REM1, F_REM2, F_REM3, F_REM4, F_N };
static const char *const FIELD[F_N] = { "dest", "src", "down", "up", "rem1", "rem2", "rem3", "rem4" };

typedef struct {
	char v[32];
	unsigned count;
} val_t;

#define MAX_VALS 12
typedef struct {
	val_t v[MAX_VALS];
	unsigned n, other;
} vals_t;

static void vals_add(vals_t *s, const char *v)
{
	for (unsigned i = 0; i < s->n; i++)
		if (!strcmp(s->v[i].v, v)) {
			s->v[i].count++;
			return;
		}
	if (s->n == MAX_VALS) {
		s->other++;
		return;
	}
	snprintf(s->v[s->n].v, sizeof s->v[s->n].v, "%s", v);
	s->v[s->n++].count = 1;
}

static void vals_print(const char *key, const vals_t *s)
{
	printf("  %s:", key);
	if (s->n == 0)
		printf(" none");
	for (unsigned i = 0; i < s->n; i++)
		printf("%s \"%s\" x%u", i ? "," : "", s->v[i].v, s->v[i].count);
	if (s->other)
		printf(", %u others", s->other);
	printf("\n");
}

static struct tx {
	bool open;
	unsigned index, frames, hc, cc, tc, test, fich_bad, coasted;
	unsigned dch_total, dch_bad;
	unsigned fw_taken, fw_fich_fail, fw_dch_fail;
	double t_first, t_last;
	double sync_t[MAX_TX_FRAMES];
	unsigned nsync;
	vals_t fields[F_N], dt, dgid, sql, dev, voip, cm, mr, cs, cycle, bnbt, csd3_hdr;
	double lv_sum[4];
	unsigned lv_n[4];
	double off_sum, fit_sum, err_sum;
	// The pulse as received: y[n] = c + sum over j of h[j] d[n - j], by least squares over every frame's decisions
	double ata[NTAP + 1][NTAP + 1], aty[NTAP + 1];
	unsigned nsig, nsyms;
	unsigned sync_bits_bad, sync_bits, fich_bits_bad, fich_bits, dch_bits_bad, dch_bits;
	unsigned voice_blocks, voice_errs, voice_bad_blocks;
	// The data units of the last cycle (V/D-1 DT1..DT5, DN DT1..DT2), for a position message
	uint8_t dtu[5][20];
	bool dtu_ok[5];
	unsigned gps_found, gps_none;
	int32_t lat, lon;
	vals_t data_units;
} tx;
static unsigned ntx;

static void tx_begin(double t)
{
	memset(&tx, 0, sizeof tx);
	tx.open = true;
	tx.index = ++ntx;
	tx.t_first = t;
	out("== transmission %u begins at %.4f s ==\n\n", tx.index, t);
}

// Solve the pulse's normal equations and print it: the centre tap is what a +1 symbol gives at its own centre, the
// sum of the taps what a long run of +1 symbols gives (whatever the pulse's shape: the shape-free deviation)
static void pulse_print(void)
{
	double m[NTAP + 1][NTAP + 2], h[NTAP + 1], sum = 0, isi = 0, sign;
	const int n = NTAP + 1;

	for (int r = 0; r < n; r++) {
		for (int c = 0; c < n; c++)
			m[r][c] = tx.ata[r][c];
		m[r][n] = tx.aty[r];
	}
	for (int c = 0; c < n; c++) {
		int p = c;

		for (int r = c + 1; r < n; r++)
			if (fabs(m[r][c]) > fabs(m[p][c]))
				p = r;
		if (fabs(m[p][c]) < 1e-9)
			return;
		for (int k = 0; k <= n; k++) {
			double t = m[c][k];

			m[c][k] = m[p][k];
			m[p][k] = t;
		}
		for (int r = 0; r < n; r++)
			if (r != c) {
				double f = m[r][c] / m[c][c];

				for (int k = c; k <= n; k++)
					m[r][k] -= f * m[c][k];
			}
	}
	for (int r = 0; r < n; r++)
		h[r] = m[r][n] / m[r][r];
	sign = h[1 + TAPS_SIDE] < 0 ? -1 : 1;
	for (int j = 0; j < NTAP; j++) {
		sum += h[1 + j];
		if (j != TAPS_SIDE)
			isi += fabs(h[1 + j]);
	}
	printf("  pulse_taps:");
	for (int j = 0; j < NTAP; j++)
		printf(" %+.3f", h[1 + j] / h[1 + TAPS_SIDE]);
	printf(" (symbols -%d..+%d, relative to the centre)\n", TAPS_SIDE, TAPS_SIDE);
	if (opt.iq)
		printf("  deviation_fit_hz: outer at the symbol centre %.0f, outer sustained (shape-free) %.0f, ISI %.3f\n",
		       3 * sign * h[1 + TAPS_SIDE], 3 * sign * sum, isi / fabs(h[1 + TAPS_SIDE]));
}

static void tx_end(void)
{
	double lv[4], slope = 0, ppm = 0;

	if (!tx.open)
		return;
	tx.open = false;
	printf("== transmission %u ==\n", tx.index);
	printf("  time: %.4f s to %.4f s\n", tx.t_first, tx.t_last);
	printf("  duration: %.2f s\n", tx.t_last - tx.t_first);
	printf("  frames: %u\n", tx.frames);
	printf("  headers: %u\n", tx.hc);
	printf("  communication: %u\n", tx.cc);
	printf("  terminators: %u\n", tx.tc);
	if (tx.test)
		printf("  test frames: %u\n", tx.test);
	printf("  fich_failed: %u (of which placed by rhythm: %u)\n", tx.fich_bad, tx.coasted);
	printf("  dch_crc_failed: %u of %u\n", tx.dch_bad, tx.dch_total);
	printf("  firmware_rx: taken %u, FICH failed %u, DCH failed %u\n", tx.fw_taken, tx.fw_fich_fail, tx.fw_dch_fail);
	vals_print("data_type", &tx.dt);
	vals_print("dgid", &tx.dgid);
	vals_print("sql", &tx.sql);
	vals_print("dev", &tx.dev);
	vals_print("voip", &tx.voip);
	vals_print("call_mode", &tx.cm);
	vals_print("mr", &tx.mr);
	vals_print("cs", &tx.cs);
	vals_print("bn_bt", &tx.bnbt);
	vals_print("cc_fn_ft", &tx.cycle);
	for (int i = 0; i < F_N; i++)
		vals_print(FIELD[i], &tx.fields[i]);
	vals_print("data_units", &tx.data_units);
	if (tx.gps_found)
		printf("  gps: %u messages, last %.6f %.6f\n", tx.gps_found, tx.lat / 1e7, tx.lon / 1e7);
	else
		printf("  gps: none (%u data unit sets read)\n", tx.gps_none);
	for (int i = 0; i < 4; i++)
		lv[i] = tx.lv_n[i] ? tx.lv_sum[i] / tx.lv_n[i] : 0;
	if (tx.nsig) {
		double off = tx.off_sum / tx.nsig;
		double outer = (lv[3] - lv[0]) / 2, inner = (lv[2] - lv[1]) / 2;

		printf("  offset_hz: %+.0f\n", off);
		if (opt.iq) {
			printf("  levels_hz: %+.0f %+.0f %+.0f %+.0f\n", lv[0], lv[1], lv[2], lv[3]);
			printf("  deviation_hz: outer %.0f, inner %.0f, ratio %.2f, centre %+.0f\n", outer, inner,
			       inner ? outer / inner : 0, (lv[0] + lv[1] + lv[2] + lv[3]) / 4);
		} else {
			printf("  levels: %+.0f %+.0f %+.0f %+.0f (input counts)\n", lv[0], lv[1], lv[2], lv[3]);
		}
		printf("  sync_fit: %.3f (mean)\n", tx.fit_sum / tx.nsig);
		printf("  slicer_error: %.3f levels (mean distance from the nearest level)\n",
		       tx.nsyms ? tx.err_sum / tx.nsyms : 0);
		pulse_print();
	}
	printf("  bit_errors: sync %u/%u, FICH %u/%u, DCH %u/%u (%.3f%% of the bits checked)\n", tx.sync_bits_bad,
	       tx.sync_bits, tx.fich_bits_bad, tx.fich_bits, tx.dch_bits_bad, tx.dch_bits,
	       100.0 * (tx.sync_bits_bad + tx.fich_bits_bad + tx.dch_bits_bad) /
		       fmax(1, tx.sync_bits + tx.fich_bits + tx.dch_bits));
	if (tx.voice_blocks)
		printf("  voice_fec: %u blocks, %u corrections, %u blocks with any\n", tx.voice_blocks, tx.voice_errs,
		       tx.voice_bad_blocks);
	// The symbol clock: the syncs' times against their frame numbers, 100 ms apart
	if (tx.nsync >= 3) {
		double sx = 0, sy = 0, sxx = 0, sxy = 0, x0 = tx.sync_t[0];
		unsigned n = tx.nsync;

		for (unsigned i = 0; i < n; i++) {
			double x = floor((tx.sync_t[i] - x0) / 0.1 + 0.5), y = tx.sync_t[i] - x0;

			sx += x;
			sy += y;
			sxx += x * x;
			sxy += x * y;
		}
		if (n * sxx - sx * sx > 0) {
			slope = (n * sxy - sx * sy) / (n * sxx - sx * sx);
			ppm = (slope / 0.1 - 1) * 1e6;
			printf("  frame_period: %.6f ms (symbol clock %+.1f ppm against the receiver's)\n", slope * 1e3, ppm);
		}
		// Gaps: places where the syncs do not follow 100 ms apart
		{
			unsigned gaps = 0;

			for (unsigned i = 1; i < n; i++) {
				double d = tx.sync_t[i] - tx.sync_t[i - 1];

				if (fabs(d - slope) > 0.0005) {
					if (gaps < 8)
						printf("  frame_gap: %.4f s after the sync at %.4f s (%.2f frames)\n", d, tx.sync_t[i - 1],
						       d / 0.1);
					gaps++;
				}
			}
			printf("  frame_gaps: %u\n", gaps);
		}
	}
	printf("\n");
}

// The firmware's receive layer, as a cross-check
static ysf_rx_t fw_rx;
static ysf_rx_frame_t fw_last;
static bool fw_got;
static void fw_frame(const ysf_rx_frame_t *f, void *ctx)
{
	(void)ctx;
	fw_last = *f;
	fw_got = true;
}

static void note_field(int field, const uint8_t *p, unsigned n)
{
	char s[12];

	text_to(s, p, n);
	vals_add(&tx.fields[field], s);
}

static void put_field(const char *name, int field, const uint8_t *p, unsigned n)
{
	out("      %s ", name);
	put_text(p, n);
	out("  ");
	put_hex(p, n);
	out("\n");
	if (field >= 0)
		note_field(field, p, n);
}

// Received bits of the last DCH that differ from its data's own encoding (0 when its CRC failed)
static unsigned dch_fixed;

// A DCH: the data and its CRC; its bits checked against the data's own encoding when the CRC holds
static bool dch1(const uint8_t air[45], uint8_t data[20])
{
	bool ok = ysf_dch1_decode(air, data);

	dch_fixed = 0;
	tx.dch_total++;
	if (ok) {
		uint8_t re[45];

		ysf_dch1_encode(data, re);
		dch_fixed = bit_diff(air, re, 45);
		if (dch_fixed && opt.bits) {
			out("      (DCH bits that differ, by bit index in the 360:");
			for (unsigned i = 0; i < 360; i++)
				if (((air[i / 8] ^ re[i / 8]) >> (7 - i % 8)) & 1)
					out(" %u", i);
			out(")\n");
		}
		tx.dch_bits_bad += dch_fixed;
		tx.dch_bits += 360;
	} else {
		tx.dch_bad++;
	}
	return ok;
}

static bool dch2(const uint8_t air[25], uint8_t data[10])
{
	bool ok = ysf_dch2_decode(air, data);

	dch_fixed = 0;
	tx.dch_total++;
	if (ok) {
		uint8_t re[25];

		ysf_dch2_encode(data, re);
		dch_fixed = bit_diff(air, re, 25);
		tx.dch_bits_bad += dch_fixed;
		tx.dch_bits += 200;
	} else {
		tx.dch_bad++;
	}
	return ok;
}

static void put_unknown(const char *what, const uint8_t *p, unsigned n)
{
	char key[48];

	out("      %s ", what);
	put_hex(p, n);
	out("  |");
	for (unsigned i = 0; i < n; i++)
		out("%c", p[i] >= 0x20 && p[i] < 0x7F ? p[i] : '.');
	out("|\n");
	// (the data units are noted by their first octets, which say what kind of message they are)
	snprintf(key, sizeof key, "%02X%02X%02X%02X%02X", p[0], p[1], p[2], p[3], p[4]);
	vals_add(&tx.data_units, key);
}

static void csd3_fields(const uint8_t d[20])
{
	put_field("rem1", F_REM1, d, 5);
	put_field("rem2", F_REM2, d + 5, 5);
	put_field("rem3", F_REM3, d + 10, 5);
	put_field("rem4", F_REM4, d + 15, 5);
}

static void try_gps(unsigned units, unsigned len)
{
	uint8_t msg[100];
	int32_t lat, lon;

	for (unsigned i = 0; i < units; i++)
		if (!tx.dtu_ok[i])
			return;
	for (unsigned i = 0; i < units; i++)
		memcpy(msg + i * len, tx.dtu[i], len);
	if (ysf_gps_decode(msg, units * len, &lat, &lon)) {
		uint16_t spd, crs;

		ysf_gps_decode_motion(msg, &spd, &crs);
		out("      position message (the firmware's reader): %.6f %.6f, speed %s, course %s, model code %02X\n",
		    lat / 1e7, lon / 1e7, spd == YSF_GPS_NO_SPEED ? "unknown" : "known", crs == YSF_GPS_NO_SPEED ? "unknown" : "known",
		    msg[4]);
		tx.gps_found++;
		tx.lat = lat;
		tx.lon = lon;
	} else {
		out("      data units DT1..DT%u: no position message the firmware reads\n", units);
		tx.gps_none++;
	}
	memset(tx.dtu_ok, 0, sizeof tx.dtu_ok);
}

static void frame_content(const head_t *h)
{
	const ysf_fich *f = &h->fich;
	const uint8_t *pl = h->frame + YSF_SYNC_BYTES + YSF_FICH_BYTES;
	uint8_t air[45], air2[45], d[20], d2[20];
	bool ok, ok2;

	if (f->fi == YSF_FI_HEADER || f->fi == YSF_FI_TERMINATOR) {
		for (unsigned b = 0; b < YSF_BLOCKS; b++) {
			memcpy(air + 9 * b, pl + 18 * b, 9);
			memcpy(air2 + 9 * b, pl + 18 * b + 9, 9);
		}
		unsigned b1, b2;

		ok = dch1(air, d);
		b1 = dch_fixed;
		ok2 = dch1(air2, d2);
		b2 = dch_fixed;
		out("      CSD1 CRC %s, %u bits corrected%s\n", ok ? "ok" : "FAILS", b1, ok ? "" : " (fields not shown)");
		if (ok) {
			put_field("dest", F_DEST, d, 10);
			put_field("src ", F_SRC, d + 10, 10);
		}
		out("      CSD2 CRC %s, %u bits corrected%s\n", ok2 ? "ok" : "FAILS", b2, ok2 ? "" : " (fields not shown)");
		if (ok2) {
			put_field("down", F_DOWN, d2, 10);
			put_field("up  ", F_UP, d2 + 10, 10);
		}
		vals_add(&tx.csd3_hdr, "none");
		return;
	}
	if (f->fi != YSF_FI_COMMUNICATION)
		return;
	switch (f->dt) {
	case YSF_DT_VD_MODE2: {
		uint8_t a2[25], v[18], f9[9];
		unsigned errs, sum = 0, bad = 0;

		for (unsigned b = 0; b < YSF_BLOCKS; b++)
			memcpy(a2 + 5 * b, pl + 18 * b, 5);
		ok = dch2(a2, d);
		out("      DCH (FN %u) CRC %s, %u bits corrected\n", f->fn, ok ? "ok" : "FAILS", dch_fixed);
		if (ok) {
			switch (f->fn) {
			case 0: put_field("dest", F_DEST, d, 10); break;
			case 1: put_field("src ", F_SRC, d, 10); break;
			case 2: put_field("down", F_DOWN, d, 10); break;
			case 3: put_field("up  ", F_UP, d, 10); break;
			case 4: put_field("rem1", F_REM1, d, 5); put_field("rem2", F_REM2, d + 5, 5); break;
			case 5: put_field("rem3", F_REM3, d, 5); put_field("rem4", F_REM4, d + 5, 5); break;
			default:
				put_unknown(f->fn == 6 ? "DT1 " : "DT2 ", d, 10);
				memcpy(tx.dtu[f->fn - 6], d, 10);
				tx.dtu_ok[f->fn - 6] = true;
				break;
			}
		}
		if (f->fn == 7)
			try_gps(2, 10);
		for (unsigned b = 0; b < YSF_BLOCKS; b++) {
			ysf_voice_get(h->frame, f->dt, b, v);
			ysf_voice_dn_to_frame(v, f9, &errs);
			sum += errs;
			bad += errs != 0;
		}
		tx.voice_blocks += YSF_BLOCKS;
		tx.voice_errs += sum;
		tx.voice_bad_blocks += bad;
		out("      voice: 5 blocks not shown, %u triplets out of 135 not unanimous\n", sum);
		break;
	}
	case YSF_DT_VD_MODE1:
		for (unsigned b = 0; b < YSF_BLOCKS; b++)
			memcpy(air + 9 * b, pl + 18 * b, 9);
		ok = dch1(air, d);
		out("      DCH (FN %u) CRC %s, %u bits corrected\n", f->fn, ok ? "ok" : "FAILS", dch_fixed);
		if (ok) {
			if (f->fn == 0) {
				put_field("dest", F_DEST, d, 10);
				put_field("src ", F_SRC, d + 10, 10);
			} else if (f->fn == 1) {
				put_field("down", F_DOWN, d, 10);
				put_field("up  ", F_UP, d + 10, 10);
			} else if (f->fn == 2) {
				csd3_fields(d);
			} else {
				char name[8];

				snprintf(name, sizeof name, "DT%u ", f->fn - 2);
				put_unknown(name, d, 20);
				memcpy(tx.dtu[f->fn - 3], d, 20);
				tx.dtu_ok[f->fn - 3] = true;
			}
		}
		if (f->fn == 3)
			try_gps(1, 20);
		out("      voice: 5 blocks not shown (V/D mode 1 FEC not checked)\n");
		break;
	case YSF_DT_VOICE_FR: {
		uint8_t v[18], imbe[FEC_IMBE88_BYTES];
		unsigned first = 0, sum = 0, bad = 0;

		if (ysf_vw_subheader(f)) {
			ok = dch1(pl, d);
			out("      sub-header CSD3 CRC %s, %u bits corrected\n", ok ? "ok" : "FAILS", dch_fixed);
			if (ok)
				csd3_fields(d);
			put_unknown("reserved 9 octets after it:", pl + 45, 9);
			first = YSF_VW_SUBHEADER_FIRST_VOICE;
		}
		for (unsigned b = first; b < YSF_BLOCKS; b++) {
			uint8_t e;

			ysf_voice_get(h->frame, f->dt, b, v);
			e = ysf_voice_vw_decode(v, imbe);
			sum += e & 0x0F;
			bad += (e & 0x0F) != 0;
			tx.voice_blocks++;
		}
		tx.voice_errs += sum;
		tx.voice_bad_blocks += bad;
		out("      voice: %u blocks not shown, %u bits corrected\n", YSF_BLOCKS - first, sum);
		break;
	}
	case YSF_DT_DATA_FR:
		for (unsigned b = 0; b < YSF_BLOCKS; b++) {
			memcpy(air + 9 * b, pl + 18 * b, 9);
			memcpy(air2 + 9 * b, pl + 18 * b + 9, 9);
		}
		unsigned b1;

		ok = dch1(air, d);
		b1 = dch_fixed;
		ok2 = dch1(air2, d2);
		out("      DCH-1 CRC %s, %u bits corrected; DCH-2 CRC %s, %u bits corrected\n", ok ? "ok" : "FAILS", b1,
		    ok2 ? "ok" : "FAILS", dch_fixed);
		if (f->fn == 0) {
			if (ok) {
				put_field("dest", F_DEST, d, 10);
				put_field("src ", F_SRC, d + 10, 10);
			}
			if (ok2) {
				put_field("down", F_DOWN, d2, 10);
				put_field("up  ", F_UP, d2 + 10, 10);
			}
		} else {
			if (ok && f->fn == 1)
				csd3_fields(d);
			else if (ok)
				put_unknown("DCH-1", d, 20);
			if (ok2)
				put_unknown("DCH-2", d2, 20);
		}
		break;
	}
}

static void frame_print(const head_t *h)
{
	double t = t0_s + h->t0 / rate;
	const ysf_fich *f = &h->fich;
	const slicer_t *s = &h->s;
	unsigned sync_bad = ysf_sync_errors(h->frame), fich_bad = 0;
	double lv[4];
	air_frame_t af;
	char key[24];

	if (tx.open && (t - tx.t_last > TX_GAP_S || (h->fich_ok && f->fi == YSF_FI_HEADER && tx.frames > 0 &&
						    tx.hc + tx.cc + tx.tc > 0 && tx.tc > 0)))
		tx_end();
	if (!tx.open)
		tx_begin(t);
	tx.frames++;
	tx.t_last = t + 0.1;
	if (tx.nsync < MAX_TX_FRAMES)
		tx.sync_t[tx.nsync++] = t;
	for (int i = 0; i < 4; i++) {
		lv[i] = s->lv_n[i] ? s->lv_sum[i] / s->lv_n[i] : 0;
		tx.lv_sum[i] += s->lv_sum[i];
		tx.lv_n[i] += s->lv_n[i];
	}
	tx.off_sum += h->b;
	tx.fit_sum += h->fit;
	tx.err_sum += s->err_sum;
	for (int k = TAPS_SIDE; k < FRAME_SYMS - TAPS_SIDE; k++) {
		double x[NTAP + 1];

		x[0] = 1;
		for (int j = -TAPS_SIDE; j <= TAPS_SIDE; j++)
			x[1 + j + TAPS_SIDE] = s->ds[k - j];
		for (int r = 0; r <= NTAP; r++) {
			tx.aty[r] += x[r] * s->ys[k];
			for (int c = 0; c <= NTAP; c++)
				tx.ata[r][c] += x[r] * x[c];
		}
	}
	tx.nsyms += (unsigned)s->n;
	tx.nsig++;
	tx.sync_bits += 40;
	tx.sync_bits_bad += sync_bad;

	out("[%10.4f s] tx %u frame %u ", t, tx.index, tx.frames - 1);
	if (h->fich_ok) {
		uint8_t re[YSF_FICH_BYTES];

		ysf_fich_encode(f, re);
		fich_bad = bit_diff(h->frame + YSF_SYNC_BYTES, re, YSF_FICH_BYTES);
		tx.fich_bits += 200;
		tx.fich_bits_bad += fich_bad;
		out("%s fi=%u cs=%u cm=%s bn=%u bt=%u fn=%u ft=%u dev=%s mr=%u voip=%u dt=%s sql=%u dgid=%u fich=ok\n",
		    fi_name(f->fi), f->fi, f->cs, cm_name(f->cm), f->bn, f->bt, f->fn, f->ft, f->dev ? "narrow" : "wide", f->mr,
		    f->voip, dt_name(f->dt), f->sql, f->sc);
	} else {
		out("?? fich=FAILS%s\n", h->coasted ? " (placed by the transmission's rhythm)" : "");
		tx.fich_bad++;
		tx.coasted += h->coasted;
	}
	if (opt.iq)
		out("      sig off=%+.0f Hz lv=%+.0f,%+.0f,%+.0f,%+.0f Hz fit=%.2f err=%.3f%s bits: sync %u/40",
		    h->b, lv[0], lv[1], lv[2], lv[3], h->fit, s->n ? s->err_sum / s->n : 0, h->a < 0 ? " inverted" : "",
		    sync_bad);
	else
		out("      sig off=%+.0f lv=%+.0f,%+.0f,%+.0f,%+.0f fit=%.2f err=%.3f%s bits: sync %u/40", h->b, lv[0], lv[1],
		    lv[2], lv[3], h->fit, s->n ? s->err_sum / s->n : 0, h->a < 0 ? " inverted" : "", sync_bad);
	if (h->fich_ok)
		out(", FICH %u/200%s", fich_bad, fich_bad > 40 ? " (more than a channel error: a bit the decoder drops, such as rsv, may be set)" : "");
	out("\n");

	// The firmware's receive layer on the same symbols
	memset(&af, 0, sizeof af);
	af.nsyms = FRAME_SYMS;
	af.hard = h->frame;
	fw_got = false;
	{
		uint32_t ff = fw_rx.fich_fail, df = fw_rx.dch_fail;

		ysf_air_mode.rx_frame(&af, &fw_rx);
		if (fw_rx.fich_fail != ff)
			tx.fw_fich_fail++;
		else if (fw_got)
			tx.fw_taken++;
		if (fw_rx.dch_fail != df)
			tx.fw_dch_fail++;
	}

	if (!h->fich_ok) {
		out("\n");
		return;
	}
	switch (f->fi) {
	case YSF_FI_HEADER: tx.hc++; break;
	case YSF_FI_COMMUNICATION: tx.cc++; break;
	case YSF_FI_TERMINATOR: tx.tc++; break;
	default: tx.test++; break;
	}
	vals_add(&tx.dt, dt_long(f->dt));
	snprintf(key, sizeof key, "%u", f->sc);
	vals_add(&tx.dgid, key);
	snprintf(key, sizeof key, "%u", f->sql);
	vals_add(&tx.sql, key);
	vals_add(&tx.dev, f->dev ? "narrow" : "wide");
	snprintf(key, sizeof key, "%u", f->voip);
	vals_add(&tx.voip, key);
	vals_add(&tx.cm, cm_name(f->cm));
	snprintf(key, sizeof key, "%u", f->mr);
	vals_add(&tx.mr, key);
	snprintf(key, sizeof key, "%u", f->cs);
	vals_add(&tx.cs, key);
	snprintf(key, sizeof key, "%s %u/%u", fi_name(f->fi), f->bn, f->bt);
	vals_add(&tx.bnbt, key);
	if (f->fi == YSF_FI_COMMUNICATION) {
		snprintf(key, sizeof key, "%u/%u", f->fn, f->ft);
		vals_add(&tx.cycle, key);
	}
	frame_content(h);
	if (fw_got && f->fi != YSF_FI_COMMUNICATION)
		out("      firmware rx layer: taken, CSD2 %s\n", fw_last.header_dch2_valid ? "valid" : "not valid");
	out("\n");
}

// ── The stream ──
static void process(bool final)
{
	for (;;) {
		int64_t end = Ybase + (int64_t)Yn;
		int64_t limit = final ? end - 2 : end - (int64_t)((FRAME_SYMS + 3 * SYNC_SYMS) * sps) - 8;
		head_t h;

		if (scan >= limit)
			break;
		if (!find_head(scan, limit, &h)) {
			scan = limit;
			break;
		}
		frame_print(&h);
		if (h.fich_ok && h.fich.fi == YSF_FI_TERMINATOR) {
			tx_end();
			next_frame_at = -1e18;
		} else {
			next_frame_at = h.t0 + FRAME_SYMS * sps + h.s.tau;
		}
		scan = (int64_t)(h.t0 + (FRAME_SYMS + SYNC_SYMS - 4) * sps);
	}
	if (Yn > (1u << 20)) {
		int64_t keep = scan - (int64_t)((SYNC_SYMS + 8) * sps) - Ybase;

		if (keep > (int64_t)Yn)
			keep = (int64_t)Yn;
		if (keep > 0) {
			memmove(Y, Y + keep, (Yn - (size_t)keep) * sizeof *Y);
			Yn -= (size_t)keep;
			Ybase += keep;
		}
	}
}

static void sink(const float *y, size_t n, void *ctx)
{
	(void)ctx;
	if (Yn + n > Ycap) {
		Ycap = Ycap ? 2 * Ycap : 1u << 18;
		while (Ycap < Yn + n)
			Ycap *= 2;
		Y = realloc(Y, Ycap * sizeof *Y);
		if (Y == NULL)
			die("out of memory");
	}
	memcpy(Y + Yn, y, n * sizeof *Y);
	Yn += n;
}

static void usage(FILE *f)
{
	fprintf(f,
		"usage: ysf_sniff (--iq-u8 | --fm-s16) --rate N [options] [FILE | -]\n"
		"  --iq-u8        FILE is rtl_sdr output: unsigned 8-bit I/Q pairs\n"
		"  --fm-s16       FILE is rtl_fm output: signed 16-bit little-endian discriminator audio\n"
		"  --rate N       samples per second of FILE (240000 or 1200000 for I/Q, 48000 for audio)\n"
		"  --offset HZ    I/Q: the signal's offset from the tuned frequency (rtl_sdr -f 445900000 for a\n"
		"                 signal on 446.000 MHz: --offset 100000)\n"
		"  --bw HZ        I/Q: the channel filter's passband, default 16000\n"
		"  --summary      only the transmission summaries and the totals\n"
		"  --bits         also where the received bits of a 360-bit DCH differ from its data's own encoding\n"
		"Reads standard input without FILE or with -. Times are seconds from the start of the input.\n"
		"Compare two transmissions with ysf_diff.py.\n");
}

int main(int argc, char **argv)
{
	static uint8_t buf[1 << 16];
	static const ysf_rx_sink_t fw_sink = { .frame = fw_frame };
	const char *path = NULL;
	double shift = 0, bw = 16000;
	int fmt = -1;
	uint8_t sync_dibits[SYNC_SYMS];
	FILE *f = stdin;
	dsp_t *d;
	dsp_stats_t st;
	size_t n;

	for (int i = 1; i < argc; i++) {
		const char *a = argv[i];
		bool more = i + 1 < argc;

		if (!strcmp(a, "--iq-u8"))
			fmt = DSP_IQ_U8;
		else if (!strcmp(a, "--fm-s16"))
			fmt = DSP_FM_S16;
		else if (!strcmp(a, "--rate") && more)
			in_rate = atof(argv[++i]);
		else if (!strcmp(a, "--offset") && more)
			shift = atof(argv[++i]);
		else if (!strcmp(a, "--bw") && more)
			bw = atof(argv[++i]);
		else if (!strcmp(a, "--bits"))
			opt.bits = true;
		else if (!strcmp(a, "--summary"))
			opt.quiet = true;
		else if (!strcmp(a, "--help") || !strcmp(a, "-h")) {
			usage(stdout);
			return 0;
		} else if (a[0] == '-' && a[1] != 0) {
			usage(stderr);
			return 2;
		} else {
			path = a;
		}
	}
	if (fmt < 0 || in_rate <= 0) {
		usage(stderr);
		return 2;
	}
	opt.iq = fmt == DSP_IQ_U8;
	if (path && strcmp(path, "-")) {
		f = fopen(path, "rb");
		if (f == NULL)
			die("%s: %s", path, strerror(errno));
	}
	d = dsp_open(fmt, in_rate, shift, bw, sink, NULL);
	if (d == NULL)
		die("can't work with a rate of %.0f samples per second", in_rate);
	rate = dsp_out_rate(d);
	sps = rate / DSP_SYM_RATE;
	t0_s = dsp_out_t0(d);
	ysf_rx_init(&fw_rx, &fw_sink, NULL);

	// The frame sync's levels, from the firmware's own sync bytes
	ysf_bytes_to_dibits(ysf_sync_bytes, YSF_SYNC_BYTES, sync_dibits);
	for (int k = 0; k < SYNC_SYMS; k++) {
		double back = (SYNC_SYMS - 1 - k) * sps, fl = floor(-back);

		sync_lvl[k] = air_sym_level(sync_dibits[k]);
		fit_at[k] = (int)fl;
		cubic_weights(-back - fl, fit_w[k]);
	}
	scan = (int64_t)(SYNC_SYMS * sps) + 2;

	while ((n = fread(buf, 1, sizeof buf, f)) > 0) {
		dsp_push(d, buf, n);
		process(false);
	}
	if (ferror(f))
		die("read error: %s", strerror(errno));
	dsp_stats(d, &st);
	process(true);
	tx_end();
	printf("-- totals --\n");
	printf("transmissions: %u\n", ntx);
	printf("frame syncs with no FICH behind them: %u\n", sync_no_fich);
	printf("firmware rx layer: %u frames taken, %u FICH failed, %u DCH failed\n", fw_rx.frames, fw_rx.fich_fail,
	       fw_rx.dch_fail);
	printf("input: %.2f s, %llu samples", (double)st.samples / in_rate, (unsigned long long)st.samples);
	if (st.samples)
		printf(", %.3f%% of values at full scale",
		       100.0 * (double)st.full_scale / ((opt.iq ? 2.0 : 1.0) * (double)st.samples));
	printf("\n");
	if (ntx == 0 && st.hint_valid)
		printf("nothing decoded. The strongest twentieth of the recording sits roughly %+.0f Hz from the centre%s\n",
		       st.hint_hz, fabs(st.hint_hz) > 3000 ? ": try --offset with that" : "");
	dsp_close(d);
	return 0;
}
