// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (c) 2026 Jeff Gustafson
// p25_sniff: a recording of a P25 Phase 1 channel (rtl_sdr I/Q or rtl_fm audio) to a dump of every data unit in
// it. Written to find where a radio puts its position: docs/p25-capture.md.
//
// The front end (dsp.c) gives discriminator samples through a one-symbol integrate filter. Here: the frame sync is
// searched in those samples by a least squares fit (sample = offset + level x pattern) at every sample, which
// gives the symbol timing, the deviation, the frequency offset and the polarity in one step; the unit behind it is
// then sliced symbol by symbol with slow decision-directed tracking of timing, level and offset. What the symbols
// mean is read with the firmware's own P25 code (core/p25, core/fec), linked from the firmware tree.
//
// No NAC is needed, a unit need not belong to a call, and a unit's length comes from its own NID and, for packets
// and trunking blocks, from its blocks.
#include <errno.h>
#include <math.h>
#include <stdarg.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "air/air_syms.h"
#include "fec/trellis.h"
#include "p25/p25.h"
#include "p25/p25_lsd.h"
#include "p25/p25_tsbk.h"

#include "dsp.h"

#define SYNC_SYMS	24
#define MAX_BLOCKS	128			// a packet's header says up to 127 follow
#define MAX_SYMS	13000			// p25_blocks_syms(128) is 12960
#define UNKNOWN_SYMS	P25_LDU_SYMS		// how far a unit of unknown length is dumped at most
#define FIT_MAX		0.70			// a sync candidate: RMS distance from the fitted line, in symbol levels
#define FIT_GOOD	0.35			// one that would be reported when its NID does not decode
#define NID_ERRS_NEW	4			// bits corrected in the NID of a unit whose NAC was not seen cleanly before
#define NID_ERRS_KNOWN	11			// ... and of one whose NAC was (all the code corrects)
#define LOSS_WINDOW	16			// symbols: an unknown unit ends where the slicer's error over this many ...
#define LOSS_ERR	0.5			// ... reaches this mean (levels, each capped at 1: a signal at 15 dB gives 0.2)
#define LOSS_LAG	6			// ... which is about this many symbols after the signal went
#define BLOCK_ERRS_LOST	12			// bits a trellis decode disagrees with: past this the block is not that code's
#define COAST_MAX	2			// LDUs in a row placed by the call's order when their NID is lost
#define LDU_S		0.18			// an LDU lasts this long
#define LSD_GAP_S	(1.5 * LDU_S)		// LDUs further apart than this: one or more were lost between them
#define LSD_OVER_S	1.0			// ... and than this: another transmission
#define DUID_TSDU	P25_DUID_TSDU

// ── Options and totals ──
static struct {
	bool summary, raw;
	int nac;		// -1: all
	bool iq;
} opt = { .nac = -1 };

static struct {
	unsigned units[16], unknown, other_nac, coasted, truncated, sync_no_nid;
	unsigned voice, voice_bad;
	unsigned nacs[16], nnacs;	// seen with a clean NID
	unsigned inverted, total;
	double *offs, *devs, *fits;
	size_t nsig, capsig;
} tot;

// ── The samples in hand ──
static float *Y;
static size_t Yn, Ycap;
static int64_t Ybase;		// the recording's index of Y[0]
static int64_t scan;		// the next sample to look for a sync at
static double sps, rate, t0_s;	// samples per symbol, the samples' rate, the time of sample 0
static double in_rate;		// of the input file
static double sync_lvl[SYNC_SYMS];
// The scan's interpolator: for sync symbol k, where its sample sits relative to the newest and the weights
static int fit_at[SYNC_SYMS];
static float fit_w[SYNC_SYMS][4];

static void die(const char *fmt, ...)
{
	va_list ap;

	va_start(ap, fmt);
	fprintf(stderr, "p25_sniff: ");
	vfprintf(stderr, fmt, ap);
	fprintf(stderr, "\n");
	va_end(ap);
	exit(2);
}

static void cubic_weights(double f, float w[4])
{
	// Catmull-Rom between the two middle points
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

// The fit of the frame sync with its last symbol's center at t: y = b + a x level. Returns the RMS distance from
// the line in symbol levels (a large number where there is no fit)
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

// ── Slicing a unit ──
typedef struct {
	double t0;		// the center of the unit's first symbol, in samples
	double a, b;		// level and offset, as tracked
	double tau;		// the timing's drift from t0 + k sps, in samples
	int n;			// symbols sliced
	int prev;		// the level of the one before
	uint8_t *unit;		// packed dibits
	float *err;		// per symbol, the slicer's distance (levels), or NULL
} slicer_t;

static void slicer_start(slicer_t *s, double t0, double a, double b, uint8_t *unit, float *err)
{
	s->t0 = t0;
	s->a = a;
	s->b = b;
	s->tau = 0;
	s->n = 0;
	s->prev = 0;
	s->unit = unit;
	s->err = err;
}

// Slice on to `upto` symbols. Returns how many there are now: fewer when the samples end
static int slicer_run(slicer_t *s, int upto)
{
	static const uint8_t DIBIT[4] = { 3, 2, 0, 1 };	// levels -3, -1, +1, +3

	while (s->n < upto) {
		double t = s->t0 + s->n * sps + s->tau, v, e;
		int idx, d;

		if (!y_has(t))
			break;
		v = (y_at(t) - s->b) / s->a;
		idx = v < -2 ? 0 : v < 0 ? 1 : v < 2 ? 2 : 3;
		d = 2 * idx - 3;
		e = v - d;
		air_sym_put(s->unit, (uint16_t)s->n, DIBIT[idx]);
		if (s->err)
			s->err[s->n] = (float)fabs(e);
		// Slow tracking: a wrong decision moves each a little the wrong way and the next ones bring it back.
		// Outer symbols past their level say nothing certain about offset or level, only that they are outer
		if (fabs(e) < 1) {
			s->b += 0.02 * s->a * e;
			s->a *= 1 + 0.01 * e * d / 5;
		}
		// Timing: half way between two different symbols the signal is, on average, half way between their
		// levels. Later than that and it is nearer this one's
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

// ── Heads: a frame sync with a NID behind it ──
typedef struct {
	double t0, a, b, fit;
	uint16_t nac;
	uint8_t duid;
	int nid_errs;		// -1: lost, the unit placed by the call's order
} head_t;

static double last_ldu_end = -1e18;	// where the unit after the last LDU starts, in samples
static uint8_t last_ldu_duid;
static unsigned coasted_run;

static bool nac_listed(uint16_t nac)
{
	for (unsigned i = 0; i < tot.nnacs; i++)
		if (tot.nacs[i] == nac)
			return true;
	return false;
}

static bool nac_known(uint16_t nac)
{
	return nac_listed(nac) || (int)nac == opt.nac;
}

// The first head whose sync ends in [from, to)
static bool find_head(int64_t from, int64_t to, head_t *h)
{
	for (int64_t n = from; n < to; n++) {
		double a, b, e = fit_int(n, &a, &b), em, ep, ea, eb, t, den;
		uint8_t unit[(P25_HEAD_SYMS + 3) / 4 + 1];
		int64_t best = n;
		slicer_t s;
		int errs;

		if (e >= FIT_MAX)
			continue;
		// The bottom of the dip, then between the samples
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
		n = best + (int64_t)(sps / 2);	// past this dip, whatever comes of it
		if (e >= FIT_MAX)
			continue;
		// I/Q input is in Hz: a deviation far from P25's is something else
		if (opt.iq && (fabs(a) * 3 < 900 || fabs(a) * 3 > 3600))
			continue;
		h->t0 = t - (SYNC_SYMS - 1) * sps;
		h->a = a;
		h->b = b;
		h->fit = e;
		slicer_start(&s, h->t0, a, b, unit, NULL);
		if (slicer_run(&s, P25_HEAD_SYMS) < P25_HEAD_SYMS)
			continue;	// the recording ends inside the NID
		errs = p25_nid_get(unit, &h->nac, &h->duid);
		if (errs >= 0 && (errs <= NID_ERRS_NEW || (errs <= NID_ERRS_KNOWN && nac_known(h->nac)))) {
			h->nid_errs = errs;
			return true;
		}
		// In a voice call the LDUs alternate: one whose NID is lost still carries voice and its words
		if (fabs(h->t0 - last_ldu_end) < 1.5 * sps && coasted_run < COAST_MAX) {
			h->duid = last_ldu_duid == P25_DUID_LDU1 ? P25_DUID_LDU2 : P25_DUID_LDU1;
			h->nac = 0;
			h->nid_errs = -1;
			return true;
		}
		if (e < FIT_GOOD) {
			tot.sync_no_nid++;
			if (opt.raw && !opt.summary)
				printf("[%10.4f s] a frame sync (fit %.2f) with no decodable NID behind it\n\n",
				       t0_s + h->t0 / rate, e);
		}
	}
	return false;
}

// ── The summary: distinct values, how often, when first ──
typedef struct {
	char kind[24];
	uint8_t key[16];
	uint8_t len;
	unsigned count;
	double first;
} seen_t;
static seen_t *seen;
static size_t nseen, capseen;

static void note(const char *kind, const uint8_t *key, uint8_t len, double t)
{
	for (size_t i = 0; i < nseen; i++)
		if (seen[i].len == len && !strcmp(seen[i].kind, kind) && !memcmp(seen[i].key, key, len)) {
			seen[i].count++;
			return;
		}
	if (nseen == capseen) {
		capseen = capseen ? 2 * capseen : 64;
		seen = realloc(seen, capseen * sizeof *seen);
		if (seen == NULL)
			die("out of memory");
	}
	memset(&seen[nseen], 0, sizeof *seen);
	snprintf(seen[nseen].kind, sizeof seen[nseen].kind, "%s", kind);
	memcpy(seen[nseen].key, key, len);
	seen[nseen].len = len;
	seen[nseen].count = 1;
	seen[nseen].first = t;
	nseen++;
}

static int cmp_seen(const void *pa, const void *pb)
{
	const seen_t *a = pa, *b = pb;
	int r = strcmp(a->kind, b->kind);

	if (r == 0)
		r = memcmp(a->key, b->key, a->len < b->len ? a->len : b->len);
	return r ? r : (int)a->len - (int)b->len;
}

// ── Printing ──
static bool quiet(void)
{
	return opt.summary;
}

static void out(const char *fmt, ...)
{
	va_list ap;

	if (quiet())
		return;
	va_start(ap, fmt);
	vprintf(fmt, ap);
	va_end(ap);
}

static void out_hex(const uint8_t *p, size_t n)
{
	for (size_t i = 0; i < n; i++)
		out("%s%02X", i ? " " : "", p[i]);
}

static void out_ascii(const uint8_t *p, size_t n)
{
	for (size_t i = 0; i < n; i++)
		out("%c", p[i] >= 0x20 && p[i] < 0x7F ? p[i] : '.');
}

static void out_dibits(const uint8_t *unit, int nsyms)
{
	int nbytes = (nsyms + 3) / 4;

	for (int i = 0; i < nbytes; i += 32) {
		out("      ");
		out_hex(unit + i, (size_t)(nbytes - i < 32 ? nbytes - i : 32));
		out("\n");
	}
}

static const char *duid_name(uint8_t duid)
{
	switch (duid) {
	case P25_DUID_HDU: return "HDU";
	case P25_DUID_TDU: return "TDU";
	case P25_DUID_LDU1: return "LDU1";
	case P25_DUID_LDU2: return "LDU2";
	case DUID_TSDU: return "TSDU";
	case P25_DUID_PDU: return "PDU";
	case P25_DUID_TDULC: return "TDULC";
	default: return NULL;
	}
}

static const char *algid_name(uint8_t algid)
{
	switch (algid) {
	case P25_ALGID_CLEAR: return "clear";
	case P25_ALGID_DES_OFB: return "DES-OFB";
	case 0x84: return "AES-256";	// p25_aes.h's P25_ALGID_AES256
	default: return "not known to the firmware";
	}
}

static void print_status(const uint8_t *unit, int nsyms)
{
	unsigned n[4] = { 0 }, kinds = 0;

	for (int k = 0; 35 + 36 * k < nsyms; k++)
		n[p25_status_get(unit, (uint16_t)k)]++;
	for (int v = 0; v < 4; v++)
		kinds += n[v] != 0;
	out("  status");
	for (int v = 0; v < 4; v++)
		if (n[v])
			out(kinds == 1 ? " %d" : " %d(x%u)", v, n[v]);
}

// A place as degrees and decimal minutes ("40 00.0000 N 075 00.0000 W") from 1e-7 degree
static void out_place(int32_t lat, int32_t lon)
{
	uint32_t la = (uint32_t)(lat < 0 ? -(int64_t)lat : lat), lo = (uint32_t)(lon < 0 ? -(int64_t)lon : lon);

	out("%02u %07.4f %c %03u %07.4f %c", la / 10000000u, (double)(la % 10000000u) * 60.0 / 1e7, lat < 0 ? 'S' : 'N',
	    lo / 10000000u, (double)(lo % 10000000u) * 60.0 / 1e7, lon < 0 ? 'W' : 'E');
}

// A link control word as the firmware reads it. Anything it does not read is flagged. The word some radios say
// where they are with (MFID 90, format 06: found with this tool, docs/p25-capture.md) is read by the firmware's own
// decoder
static void print_lc(const char *kind, const uint8_t lc[P25_LC_BYTES], int rs, double t)
{
	p25_lc_t p;
	bool known = p25_lc_parse(lc, &p);
	int32_t lat, lon;

	note(kind, lc, P25_LC_BYTES, t);
	out("      LC ");
	out_hex(lc, P25_LC_BYTES);
	out("  (rs_errs %d)\n", rs);
	out("         LCF %02X MFID %02X: ", p.lcf, p.mfid);
	if (known && p.lcf == P25_LCF_GROUP)
		out("group call, TG %u, source %u%s\n", p.tgid, (unsigned)p.src, p.emergency ? ", emergency" : "");
	else if (known)
		out("unit to unit call, to %u, source %u\n", (unsigned)p.dst, (unsigned)p.src);
	else if (p25_lc_position(lc, &lat, &lon)) {
		out("position of the sender, flag %02X, ", lc[2]);
		out_place(lat, lon);
		out(" (%.6f, %.6f)\n", lat / 1e7, lon / 1e7);
	} else if (p.mfid != 0)
		out("** MFID %02X: MANUFACTURER-SPECIFIC, not read by the firmware **\n", p.mfid);
	else
		out("** LCO NOT KNOWN TO THE FIRMWARE **\n");
	if (lc[0] & 0xC0)
		out("         octet 0 has high bits set: P %u, SF %u, LCO %02X. With SF set, octet 1 may be data and\n"
		    "         not an MFID (from memory of the standard, not in the firmware, unverified)\n",
		    lc[0] >> 7, (lc[0] >> 6) & 1, lc[0] & 0x3F);
}

// The name some radios repeat in the low speed data (docs/p25-in-call-data.md 3.1), collected over a transmission by
// the firmware's own collector (core/p25/p25_lsd.c): it takes a name when two copies of the message in a row agree
static struct {
	p25_lsd_name_t s;
	char name[P25_LSD_NAME_MAX + 1];
	uint8_t duid;		// of the LDU before, 0xFF: none in this transmission yet
	double t;		// ... and when it started
} lsd_name = { .duid = 0xFF };

// A transmission starts or ends: the next LDU's low speed data begin a stream of their own
static void lsd_name_new(void)
{
	p25_lsd_name_reset(&lsd_name.s);
	lsd_name.name[0] = '\0';
	lsd_name.duid = 0xFF;
}

static void print_lsd(const uint8_t *unit, uint8_t duid, double t)
{
	uint8_t lsd[2];
	int r = p25_ldu_lsd_get(unit, lsd);

	// The stream goes on only from the LDU right before: after a long silence it is another transmission, after
	// a lost LDU (the same kind twice, or too long since the last) the octets in between are missing
	if (lsd_name.duid != 0xFF && t - lsd_name.t > LSD_OVER_S)
		lsd_name_new();
	else if (lsd_name.duid != 0xFF && (duid == lsd_name.duid || t - lsd_name.t > LSD_GAP_S))
		p25_lsd_name_gap(&lsd_name.s);
	lsd_name.duid = duid;
	lsd_name.t = t;
	if (r < 0) {
		out("      LSD undecodable\n");
		p25_lsd_name_gap(&lsd_name.s);
		return;
	}
	note("LSD", lsd, 2, t);
	out("      LSD %02X %02X  (errs %d)\n", lsd[0], lsd[1], r);
	if (p25_lsd_name_put(&lsd_name.s, lsd, lsd_name.name)) {
		// (the collector holds the copy it just took: the name padded to eight, then the check octets)
		note("LSD name", lsd_name.s.last, P25_LSD_NAME_MAX + 2, t);
		out("      LSD name \"%s\": the message 02 08, the name, check octets %02X %02X, twice in a row\n", lsd_name.name,
		    lsd_name.s.last[P25_LSD_NAME_MAX], lsd_name.s.last[P25_LSD_NAME_MAX + 1]);
	}
}

// The 98 dibits of block k of a unit of blocks, one per byte
static void block_dibits(const uint8_t *unit, int k, uint8_t in[FEC_TRELLIS_OUT])
{
	for (unsigned i = 0; i < FEC_TRELLIS_OUT; i++)
		in[i] = (uint8_t)p25_bits_get(unit, (uint16_t)(112 + k * 196 + 2 * i), 2);
}

// Block k both ways: 12 octets of the rate 1/2 code, 18 of the rate 3/4 code. Returns each code's count of
// received bits that disagree with its code word
static void block_both(const uint8_t *unit, int k, uint8_t half[12], int *half_errs, uint8_t tq[18], int *tq_errs)
{
	uint8_t in[FEC_TRELLIS_OUT], sym[FEC_TRELLIS_IN];

	block_dibits(unit, k, in);
	*half_errs = fec_trellis_decode(FEC_TRELLIS_HALF, in, sym);
	for (unsigned i = 0; i < 12; i++)
		half[i] = (uint8_t)(sym[4 * i] << 6 | sym[4 * i + 1] << 4 | sym[4 * i + 2] << 2 | sym[4 * i + 3]);
	*tq_errs = fec_trellis_decode(FEC_TRELLIS_3_4, in, sym);
	memset(tq, 0, 18);
	for (unsigned i = 0; i < 144; i++)
		if ((sym[i / 3] >> (2 - i % 3)) & 1)
			tq[i / 8] |= (uint8_t)(0x80 >> (i % 8));
}

static uint32_t crc32_bits(const uint8_t *p, size_t n, uint32_t init, bool reflect)
{
	uint32_t r = init;

	for (size_t i = 0; i < n; i++) {
		if (reflect) {
			r ^= p[i];
			for (int b = 0; b < 8; b++)
				r = (r & 1) ? (r >> 1) ^ 0xEDB88320u : r >> 1;
		} else {
			r ^= (uint32_t)p[i] << 24;
			for (int b = 0; b < 8; b++)
				r = (r & 0x80000000u) ? (r << 1) ^ 0x04C11DB7u : r << 1;
		}
	}
	return r;
}

// Sentences of NMEA 0183 in a payload: '$' or '!', printable text, '*' and two hex digits that are the XOR of the
// text between. Returns how many were found
static unsigned print_nmea(const uint8_t *p, size_t n)
{
	unsigned found = 0;

	for (size_t i = 0; i < n; i++) {
		uint8_t x = 0;
		size_t j;

		if (p[i] != '$' && p[i] != '!')
			continue;
		for (j = i + 1; j < n && p[j] != '*' && p[j] >= 0x20 && p[j] < 0x7F; j++)
			x ^= p[j];
		if (j + 2 < n && p[j] == '*' && j > i + 5) {
			char hex[3] = { (char)p[j + 1], (char)p[j + 2], 0 }, *end;
			unsigned long v = strtoul(hex, &end, 16);

			if (end == hex + 2 && v == x) {
				out("      NMEA sentence, checksum valid: ");
				out_ascii(p + i, j + 3 - i);
				out("\n");
				found++;
			}
		}
	}
	return found;
}

// ── The units ──
static void print_header_line(const head_t *h, const char *name, const uint8_t *unit, int nsyms, bool truncated)
{
	double t = t0_s + h->t0 / rate;

	if (name)
		out("[%10.4f s] %-5s ", t, name);
	else
		out("[%10.4f s] DUID %X (unknown) ", t, h->duid);
	if (h->nid_errs >= 0)
		out("NAC %03X  nid_errs %d", h->nac, h->nid_errs);
	else
		out("NAC ---  NID lost, placed by the call's order");
	print_status(unit, nsyms);
	if (opt.iq)
		out("  sig[off %+.0f Hz, dev %.0f Hz, fit %.2f%s]", h->b, 3 * fabs(h->a), h->fit,
		    h->a < 0 ? ", inverted" : "");
	else
		out("  sig[off %+.0f, dev %.0f (input counts), fit %.2f%s]", h->b, 3 * fabs(h->a), h->fit,
		    h->a < 0 ? ", inverted" : "");
	if (truncated)
		out("  ** CUT SHORT: the recording ends inside it **");
	out("\n");
}

static void do_hdu(const uint8_t *unit, double t)
{
	uint8_t hdr[P25_HDR_BYTES];
	int r = p25_hdu_get(unit, hdr);

	if (r < 0) {
		out("      header word undecodable\n");
		return;
	}
	note("HDU", hdr, P25_HDR_BYTES, t);
	out("      header ");
	out_hex(hdr, P25_HDR_BYTES);
	out("  (rs_errs %d)\n      MI ", r);
	for (int i = 0; i < 9; i++)
		out("%02X", hdr[i]);
	out("  MFID %02X  ALGID %02X (%s)  KID %02X%02X  TGID %02X%02X (%u)\n", hdr[9], hdr[10], algid_name(hdr[10]),
	    hdr[11], hdr[12], hdr[13], hdr[14], (unsigned)(hdr[13] << 8 | hdr[14]));
	if (hdr[9] != 0)
		out("      ** MFID %02X: MANUFACTURER-SPECIFIC HEADER **\n", hdr[9]);
}

static void do_ldu(const uint8_t *unit, uint8_t duid, double t)
{
	unsigned errs = 0, bad = 0;
	int r;

	for (uint8_t n = 0; n < P25_VOICE_FRAMES; n++) {
		uint8_t imbe[P25_IMBE_BYTES];
		int e = p25_ldu_voice_get(unit, n, imbe);

		errs += P25_VOICE_ERRS_TOTAL(e);
		bad += P25_VOICE_ERRS_BAD(e);
	}
	tot.voice += P25_VOICE_FRAMES;
	tot.voice_bad += bad;
	out("      voice: 9 frames not shown, %u bits corrected, %u flagged bad\n", errs, bad);
	if (duid == P25_DUID_LDU1) {
		uint8_t lc[P25_LC_BYTES];

		r = p25_ldu_lc_get(unit, lc);
		if (r < 0)
			out("      LC undecodable\n");
		else
			print_lc("LC in LDU1", lc, r, t);
	} else {
		uint8_t es[P25_ES_BYTES];

		r = p25_ldu_es_get(unit, es);
		if (r < 0) {
			out("      ES undecodable\n");
		} else {
			note("ES ALGID+KID", es + 9, 3, t);
			out("      ES MI ");
			for (int i = 0; i < 9; i++)
				out("%02X", es[i]);
			out("  ALGID %02X (%s)  KID %02X%02X  (rs_errs %d)\n", es[9], algid_name(es[9]), es[10], es[11], r);
		}
	}
	print_lsd(unit, duid, t);
}

static void do_tdulc(const uint8_t *unit, double t)
{
	uint8_t lc[P25_LC_BYTES];
	int r = p25_tdulc_get(unit, lc);

	if (r < 0)
		out("      LC undecodable\n");
	else
		print_lc("LC in TDULC", lc, r, t);
}

// A packet: the header block as the firmware reads it, then each data block. Returns the symbols of the unit that
// were read as blocks
static int do_pdu(slicer_t *s, uint8_t *unit, double t, bool *truncated)
{
	static uint8_t payload[MAX_BLOCKS * 18], half[MAX_BLOCKS][12], tqs[MAX_BLOCKS][18];
	static int he[MAX_BLOCKS], te[MAX_BLOCKS];
	uint8_t hdr[P25_TSBK_BYTES], tq[18];
	size_t np = 0;
	p25_mbt_t mbt;
	bool hdr_ok, all_half, confirmed;
	int herrs, tqerrs, nblocks, got = 0, resume, sum_he = 0, sum_te = 0;

	if (slicer_run(s, p25_block_end_sym(0)) < p25_block_end_sym(0)) {
		*truncated = true;
		return s->n;
	}
	hdr_ok = p25_block_get(unit, 0, hdr) >= 0;
	block_both(unit, 0, hdr, &herrs, tq, &tqerrs);
	resume = p25_block_end_sym(0);
	out("      header ");
	out_hex(hdr, P25_TSBK_BYTES);
	out("  (trellis_errs %d, header CRC %s)\n", herrs, hdr_ok ? "ok" : "FAILS");
	p25_mbt_parse(hdr, &mbt);
	out("        as the firmware reads it: format 0x%02X, SAP 0x%02X (%u), MFID %02X, blocks to follow %u\n",
	    mbt.format, mbt.sap, mbt.sap, mbt.mfid, mbt.blocks);
	if (p25_mbt_parse(hdr, &mbt))
		out("        the firmware takes it for a trunking multi-block packet, opcode 0x%02X\n", mbt.opcode);
	confirmed = (hdr[0] & 0x40) != 0;
	out("        not in the firmware (octet places from memory of the standard, unverified):\n"
	    "          A/N %u (%s), I/O %u (%s), logical link ID %02X%02X%02X, full message flag %u,\n"
	    "          pad octets %u, octet 8 %02X (sequence fields), data header offset %u\n",
	    (hdr[0] >> 6) & 1, confirmed ? "confirmed" : "unconfirmed", (hdr[0] >> 5) & 1,
	    (hdr[0] & 0x20) ? "outbound" : "inbound", hdr[3], hdr[4], hdr[5], hdr[6] >> 7, hdr[7] & 0x1F, hdr[8],
	    hdr[9] & 0x3F);
	if (mbt.mfid != 0)
		out("        ** MFID %02X: MANUFACTURER-SPECIFIC PACKET **\n", mbt.mfid);
	if (hdr_ok) {
		uint8_t key[3] = { mbt.format, mbt.sap, mbt.mfid };

		note("PDU format+SAP+MFID", key, 3, t);
		note("PDU header", hdr, 10, t);
		nblocks = mbt.blocks;
	} else {
		// The count can't be trusted: blocks are read for as long as one of the codes fits them
		out("        the count is not trusted: reading on while the blocks look like blocks\n");
		nblocks = MAX_BLOCKS - 1;
	}
	// All the data blocks first: a packet is in one code, and the one that fits its blocks best is the one it was
	// sent in (the header's word decides a tie)
	for (int k = 1; k <= nblocks; k++) {
		int end = p25_block_end_sym((uint8_t)k);

		if (slicer_run(s, end) < end) {
			if (hdr_ok)
				*truncated = true;
			break;
		}
		block_both(unit, k, half[got], &he[got], tqs[got], &te[got]);
		if (!hdr_ok && he[got] > BLOCK_ERRS_LOST && te[got] > BLOCK_ERRS_LOST)
			break;
		sum_he += he[got];
		sum_te += te[got];
		resume = end;
		got++;
	}
	all_half = sum_he < sum_te || (sum_he == sum_te && !confirmed);
	for (int k = 0; k < got; k++) {
		out("      block %2d: ", k + 1);
		if (all_half) {
			out_hex(half[k], 12);
			out("  |");
			out_ascii(half[k], 12);
			out("|  (rate 1/2, trellis_errs %d; as rate 3/4: %d)\n", he[k], te[k]);
			memcpy(payload + np, half[k], 12);
			np += 12;
		} else {
			out_hex(tqs[k], 18);
			out("  |");
			out_ascii(tqs[k] + 2, 16);
			out("|  (rate 3/4, trellis_errs %d; as rate 1/2: %d)\n", te[k], he[k]);
			memcpy(payload + np, tqs[k] + 2, 16);
			np += 16;
		}
		if ((all_half ? he[k] : te[k]) > BLOCK_ERRS_LOST)
			out("                ** the code does not fit this block well: it is probably lost **\n");
	}
	if (hdr_ok && got < nblocks)
		out("      ** %d of %d data blocks received **\n", got, nblocks);
	if (np == 0)
		return resume;
	if (!all_half)
		out("      rate 3/4 blocks: the first two octets of each are taken as a serial number and a CRC and\n"
		    "      left out of the payload (from memory of the standard, unverified; the CRC is not checked)\n");
	out("      payload (%zu octets) as text: ", np);
	out_ascii(payload, np);
	out("\n");
	if (all_half && hdr_ok && got == nblocks && np > 4) {
		static const struct {
			uint32_t init, xorout;
			bool reflect;
			const char *name;
		} V[] = {
			{ 0, 0xFFFFFFFFu, false, "polynomial 04C11DB7, first bit first, register from 0, inverted" },
			{ 0, 0, false, "polynomial 04C11DB7, first bit first, register from 0" },
			{ 0xFFFFFFFFu, 0xFFFFFFFFu, false, "polynomial 04C11DB7, first bit first, register from all ones, inverted" },
			{ 0xFFFFFFFFu, 0, false, "polynomial 04C11DB7, first bit first, register from all ones" },
			{ 0xFFFFFFFFu, 0xFFFFFFFFu, true, "the common reflected CRC-32" },
		};
		const uint8_t *c = payload + np - 4;
		uint32_t want = (uint32_t)c[0] << 24 | (uint32_t)c[1] << 16 | (uint32_t)c[2] << 8 | c[3];
		const char *match = NULL;

		for (size_t i = 0; i < sizeof V / sizeof V[0] && !match; i++) {
			uint32_t r = crc32_bits(payload, np - 4, V[i].init, V[i].reflect) ^ V[i].xorout;

			if (r == want || (V[i].reflect && r == (uint32_t)(c[3] << 24 | c[2] << 16 | c[1] << 8 | c[0])))
				match = V[i].name;
		}
		out("      last 4 octets %02X %02X %02X %02X as a CRC-32 of the rest: %s%s\n", c[0], c[1], c[2], c[3],
		    match ? "matches, " : "no match among the forms tried", match ? match : "");
		out("      (the firmware has no packet CRC; the forms tried are guesses)\n");
	}
	if (print_nmea(payload, np))
		note("PDU with NMEA", (const uint8_t *)"", 0, t);
	return resume;
}

// Trunking blocks: read until one says it is the last, three at most (as the firmware does)
static int do_tsdu(slicer_t *s, uint8_t *unit, double t, bool *truncated)
{
	int resume = P25_HEAD_SYMS;

	for (int k = 0; k < P25_TSDU_BLOCKS_MAX; k++) {
		uint8_t blk[P25_TSBK_BYTES], tq[18];
		int end = p25_block_end_sym((uint8_t)k), r, he, te;
		p25_tsbk_t m;

		if (slicer_run(s, end) < end) {
			*truncated = true;
			break;
		}
		r = p25_block_get(unit, (uint8_t)k, blk);
		block_both(unit, k, blk, &he, tq, &te);
		resume = end;
		p25_tsbk_parse(blk, &m);
		out("      block %2d: ", k);
		out_hex(blk, P25_TSBK_BYTES);
		out("  (trellis_errs %d, CRC %s)  opcode 0x%02X, MFID %02X%s\n", he, r >= 0 ? "ok" : "FAILS", m.opcode, m.mfid,
		    m.last ? ", last block" : "");
		if (r >= 0)
			note("TSDU block", blk, 10, t);
		if (m.last)
			break;
	}
	return resume;
}

static void sig_note(const head_t *h)
{
	if (tot.nsig == tot.capsig) {
		tot.capsig = tot.capsig ? 2 * tot.capsig : 256;
		tot.offs = realloc(tot.offs, tot.capsig * sizeof *tot.offs);
		tot.devs = realloc(tot.devs, tot.capsig * sizeof *tot.devs);
		tot.fits = realloc(tot.fits, tot.capsig * sizeof *tot.fits);
		if (tot.offs == NULL || tot.devs == NULL || tot.fits == NULL)
			die("out of memory");
	}
	tot.offs[tot.nsig] = h->b;
	tot.devs[tot.nsig] = 3 * fabs(h->a);
	tot.fits[tot.nsig] = h->fit;
	tot.nsig++;
	tot.total++;
	tot.inverted += h->a < 0;
}

// Slice, read and print the unit behind a head. Returns the sample to look for the next sync from
static int64_t handle_unit(const head_t *h)
{
	static uint8_t unit[MAX_SYMS / 4 + 4];
	static float err[MAX_SYMS];
	double t = t0_s + h->t0 / rate;
	const char *name = duid_name(h->duid);
	uint16_t fixed = p25_unit_syms(h->duid);
	bool truncated = false, show;
	slicer_t s;
	int resume;

	memset(unit, 0, sizeof unit);
	slicer_start(&s, h->t0, h->a, h->b, unit, err);
	slicer_run(&s, P25_HEAD_SYMS);
	show = opt.nac < 0 || h->nid_errs < 0 || h->nac == (unsigned)opt.nac;
	if (!show) {
		// Another system's unit: not shown, but its length is still taken so nothing inside it is read as a sync
		tot.other_nac++;
		if (fixed)
			return (int64_t)(h->t0 + (fixed + SYNC_SYMS - 4) * sps);
		return (int64_t)(h->t0 + (P25_HEAD_SYMS + SYNC_SYMS - 4) * sps);
	}
	if (h->nid_errs >= 0 && h->nid_errs <= NID_ERRS_NEW && !nac_listed(h->nac) && tot.nnacs < 16)
		tot.nacs[tot.nnacs++] = h->nac;
	sig_note(h);

	if (fixed) {
		truncated = slicer_run(&s, fixed) < fixed;
		resume = fixed;
		print_header_line(h, name, unit, s.n, truncated);
		if (!truncated)
			switch (h->duid) {
			case P25_DUID_HDU: lsd_name_new(); do_hdu(unit, t); break;
			case P25_DUID_LDU1:
			case P25_DUID_LDU2: do_ldu(unit, h->duid, t); break;
			case P25_DUID_TDULC: lsd_name_new(); do_tdulc(unit, t); break;
			case P25_DUID_TDU: lsd_name_new(); break;
			default: break;
			}
		tot.units[h->duid]++;
	} else if (h->duid == P25_DUID_PDU || h->duid == DUID_TSDU) {
		// The line with the signal's numbers first: the blocks are sliced as they are read
		print_header_line(h, name, unit, P25_HEAD_SYMS, false);
		resume = h->duid == P25_DUID_PDU ? do_pdu(&s, unit, t, &truncated) : do_tsdu(&s, unit, t, &truncated);
		if (truncated)
			out("      ** CUT SHORT: the recording ends inside it **\n");
		tot.units[h->duid]++;
	} else {
		// Not a unit the firmware knows: its symbols as they came, up to the next unit or the end of the signal
		head_t next;
		int n = UNKNOWN_SYMS, run = 0;
		double sum = 0;
		uint8_t key = h->duid;
		int64_t from = (int64_t)(h->t0 + (P25_HEAD_SYMS + SYNC_SYMS - 1) * sps);
		double save_end = last_ldu_end;

		last_ldu_end = -1e18;	// no coasting inside the look ahead
		if (find_head(from, (int64_t)(h->t0 + (UNKNOWN_SYMS + SYNC_SYMS) * sps), &next))
			n = (int)((next.t0 - h->t0) / sps + 0.5);
		last_ldu_end = save_end;
		n = slicer_run(&s, n);
		for (int k = P25_HEAD_SYMS; k < n; k++) {
			sum += fmin(err[k], 1);
			if (++run > LOSS_WINDOW)
				sum -= fmin(err[k - LOSS_WINDOW], 1);
			if (run >= LOSS_WINDOW && sum / LOSS_WINDOW >= LOSS_ERR) {
				n = k + 1 - LOSS_LAG;
				break;
			}
		}
		if (n < P25_HEAD_SYMS)
			n = P25_HEAD_SYMS;
		s.n = n;
		print_header_line(h, NULL, unit, n, false);
		out("      %d symbols from the frame sync on, two bits each, first symbol first. The end is where the next\n"
		    "      unit starts or the signal goes, give or take a few symbols:\n", n);
		out_dibits(unit, n);
		note("unknown DUID", &key, 1, t);
		tot.unknown++;
		resume = P25_HEAD_SYMS;
	}
	if (truncated)
		tot.truncated++;
	if (opt.raw && name) {
		out("      raw, %d symbols from the frame sync on, two bits each, first symbol first:\n", s.n);
		out_dibits(unit, s.n);
	}
	out("\n");

	if ((h->duid == P25_DUID_LDU1 || h->duid == P25_DUID_LDU2) && !truncated) {
		last_ldu_end = h->t0 + P25_LDU_SYMS * sps + s.tau;
		last_ldu_duid = h->duid;
		coasted_run = h->nid_errs < 0 ? coasted_run + 1 : 0;
		tot.coasted += h->nid_errs < 0;
	} else {
		last_ldu_end = -1e18;
		coasted_run = 0;
	}
	// The next unit's sync ends 24 symbols after this one's last symbol at the earliest
	return (int64_t)(h->t0 + (resume + SYNC_SYMS - 4) * sps);
}

// ── The stream ──
static void process(bool final)
{
	for (;;) {
		int64_t end = Ybase + (int64_t)Yn;
		int64_t limit = final ? end - 2 : end - (int64_t)((MAX_SYMS + 2 * SYNC_SYMS) * sps) - 8;
		head_t h;

		if (scan >= limit)
			break;
		if (!find_head(scan, limit, &h)) {
			scan = limit;
			break;
		}
		scan = handle_unit(&h);
	}
	// Drop what no fit can reach back to any more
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

static int cmp_double(const void *a, const void *b)
{
	double x = *(const double *)a, y = *(const double *)b;

	return x < y ? -1 : x > y;
}

static double median(double *v, size_t n)
{
	qsort(v, n, sizeof *v, cmp_double);
	return v[n / 2];
}

static void print_totals(dsp_t *d)
{
	dsp_stats_t st;
	unsigned known = 0;

	dsp_stats(d, &st);
	process(true);
	if (opt.summary) {
		const char *kind = "";

		qsort(seen, nseen, sizeof *seen, cmp_seen);
		printf("-- summary: distinct values, how many times, first seen --\n");
		for (size_t i = 0; i < nseen; i++) {
			if (strcmp(kind, seen[i].kind)) {
				kind = seen[i].kind;
				printf("%s\n", kind);
			}
			printf("    ");
			for (unsigned k = 0; k < seen[i].len; k++)
				printf("%02X ", seen[i].key[k]);
			printf(" x%u  first at %.4f s", seen[i].count, seen[i].first);
			if (!strncmp(kind, "LC in", 5)) {
				p25_lc_t p;

				int32_t lat, lon;

				if (p25_lc_parse(seen[i].key, &p))
					printf(p.lcf == P25_LCF_GROUP ? "  group call" : "  unit to unit call");
				else if (p25_lc_position(seen[i].key, &lat, &lon))
					printf("  position of the sender (%.6f, %.6f)", lat / 1e7, lon / 1e7);
				else
					printf(p.mfid ? "  ** MANUFACTURER-SPECIFIC **" : "  ** LCO NOT KNOWN TO THE FIRMWARE **");
			}
			if (!strcmp(kind, "LSD name")) {
				// (the name as sent, padded to eight characters; the last two octets are its check octets)
				int len = P25_LSD_NAME_MAX;

				while (len > 0 && seen[i].key[len - 1] == ' ')
					len--;
				printf("  \"%.*s\"", len, (const char *)seen[i].key);
			}
			printf("\n");
		}
		printf("\n");
	}
	printf("-- totals --\n");
	printf("units: HDU %u, LDU1 %u, LDU2 %u, TDU %u, TDULC %u, PDU %u, TSDU %u, unknown %u\n", tot.units[P25_DUID_HDU],
	       tot.units[P25_DUID_LDU1], tot.units[P25_DUID_LDU2], tot.units[P25_DUID_TDU], tot.units[P25_DUID_TDULC],
	       tot.units[P25_DUID_PDU], tot.units[DUID_TSDU], tot.unknown);
	printf("voice frames: %u (not shown), %u flagged bad\n", tot.voice, tot.voice_bad);
	printf("NACs seen:");
	for (unsigned i = 0; i < tot.nnacs; i++)
		printf(" %03X", tot.nacs[i]);
	printf("%s\n", tot.nnacs ? "" : " none");
	if (tot.other_nac)
		printf("units of another NAC, not shown: %u\n", tot.other_nac);
	if (tot.coasted)
		printf("LDUs with a lost NID, placed by the call's order: %u\n", tot.coasted);
	if (tot.truncated)
		printf("units cut short by the end of the recording: %u\n", tot.truncated);
	printf("frame syncs with no decodable NID: %u\n", tot.sync_no_nid);
	for (int i = 0; i < 16; i++)
		known += tot.units[i];
	if (tot.nsig) {
		double off = median(tot.offs, tot.nsig), dev = median(tot.devs, tot.nsig), fit = median(tot.fits, tot.nsig);

		if (opt.iq)
			printf("signal (medians): offset %+.0f Hz, deviation %.0f Hz (nominal 1800), sync fit %.2f; inverted in"
			       " %u of %u units\n", off, dev, fit, tot.inverted, tot.total);
		else
			printf("signal (medians): offset %+.0f, deviation %.0f (input counts), sync fit %.2f; inverted in %u of"
			       " %u units\n", off, dev, fit, tot.inverted, tot.total);
	}
	printf("input: %.2f s, %llu samples", (double)st.samples / in_rate, (unsigned long long)st.samples);
	if (st.samples)
		printf(", %.3f%% of values at full scale", 100.0 * (double)st.full_scale / ((opt.iq ? 2.0 : 1.0) * (double)st.samples));
	printf("\n");
	if (st.samples && (double)st.full_scale / ((opt.iq ? 2.0 : 1.0) * (double)st.samples) > 0.01)
		printf("** more than 1%% of the input is at full scale: the receiver was overloaded. Lower the gain or add"
		       " attenuation **\n");
	if (known + tot.unknown == 0 && st.hint_valid) {
		printf("nothing decoded. The strongest twentieth of the recording sits roughly %+.0f Hz from the center", st.hint_hz);
		if (fabs(st.hint_hz) > 3000)
			printf(": try --offset %.0f\n", st.hint_hz);
		else
			printf(", inside the channel filter: the offset is not the reason\n");
	}
}

static void usage(FILE *f)
{
	fprintf(f,
		"usage: p25_sniff (--iq-u8 | --fm-s16) --rate N [options] [FILE | -]\n"
		"  --iq-u8        FILE is rtl_sdr output: unsigned 8-bit I/Q pairs, the signal near the center\n"
		"  --fm-s16       FILE is rtl_fm output: signed 16-bit little-endian discriminator audio\n"
		"  --rate N       samples per second of FILE (240000 or 1200000 for I/Q, 48000 for audio)\n"
		"  --summary      only the distinct link control words, packet SAPs, low speed data, names read\n"
		"                 from the low speed data and so on,\n"
		"                 with counts and first-seen times, to compare two recordings\n"
		"  --raw          also every unit's symbols, and frame syncs whose NID did not decode\n"
		"  --nac HEX      only units of this NAC\n"
		"  --offset HZ    I/Q: the signal's offset from the center, taken out before the channel filter\n"
		"  --bw HZ        I/Q: the channel filter's passband, default 16000 (offsets up to about 4 kHz)\n"
		"Reads standard input without FILE or with -. Times are seconds from the start of the input.\n");
}

int main(int argc, char **argv)
{
	static uint8_t buf[1 << 16];
	const char *path = NULL;
	double shift = 0, bw = 16000;
	int fmt = -1;
	uint8_t sync_unit[P25_TDU_SYMS / 4];
	FILE *f = stdin;
	dsp_t *d;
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
		else if (!strcmp(a, "--summary"))
			opt.summary = true;
		else if (!strcmp(a, "--raw"))
			opt.raw = true;
		else if (!strcmp(a, "--nac") && more)
			opt.nac = (int)(strtoul(argv[++i], NULL, 16) & 0xFFF);
		else if (!strcmp(a, "--offset") && more)
			shift = atof(argv[++i]);
		else if (!strcmp(a, "--bw") && more)
			bw = atof(argv[++i]);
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

	// The frame sync's levels, from the firmware's own unit builder
	p25_unit_begin(sync_unit, P25_TDU_SYMS, 0, 0, 0);
	for (int k = 0; k < SYNC_SYMS; k++) {
		double back = (SYNC_SYMS - 1 - k) * sps, fl = floor(-back);

		sync_lvl[k] = air_sym_level(air_sym_get(sync_unit, (uint16_t)k));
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
	print_totals(d);
	dsp_close(d);
	return 0;
}
