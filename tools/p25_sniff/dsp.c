// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (c) 2026 Jeff Gustafson
// The front end of p25_sniff (dsp.h).
//
// I/Q: minus the receiver's DC, an optional frequency shift, one low-pass FIR (Hamming windowed sinc) that is the
// channel filter and decimates to the working rate, then a polar discriminator scaled to Hz. Audio: averaged down
// to the working rate when it is far above it. Both: a boxcar one symbol long (the integrate filter a C4FM
// receiver uses: with the transmitter's shaping it gives a raised cosine pulse), centered, so it adds no delay
// beyond its warm-up.
#include "dsp.h"

#include <math.h>
#include <stdlib.h>
#include <string.h>

#define WORK_RATE	48000.0
#define IN_BLOCK	4096	// input samples filtered at a time
#define OUT_BLOCK	1024
#define TRANSITION_HZ	4000.0	// of the channel filter
#define HINT_PER_S	50	// blocks a second for the frequency hint

struct dsp {
	int fmt;
	double rate, out_rate, t0;
	unsigned dec;
	dsp_sink_t sink;
	void *ctx;
	uint8_t carry[4];
	unsigned ncarry;
	dsp_stats_t st;
	// I/Q
	float *taps;
	unsigned ntaps;
	float *bi, *bq;		// the filter's input: the last ntaps - 1 samples and the block in hand
	size_t nb;
	unsigned skip;		// input samples until the next output
	double nco, nco_step;
	double dc_i, dc_q, dc_k;
	float pi, pq;		// the filter output before this one
	bool have_prev;
	// The frequency hint: per block, the lag-one product and the power
	double hr, hi, hp;
	unsigned hn, hlen;
	float *hint;		// triples: re, im, power
	size_t nhint, caphint;
	// Audio
	double acc;
	unsigned nacc;
	// The integrate filter
	float *box, *hist;
	unsigned nbox, hist_at;
	float out[OUT_BLOCK];
	size_t nout;
};

static void emit(dsp_t *d, float x)
{
	float y = 0;
	unsigned at;

	d->hist[d->hist_at] = x;
	d->hist_at = (d->hist_at + 1) % d->nbox;
	at = d->hist_at;	// the oldest
	for (unsigned j = 0; j < d->nbox; j++) {
		y += d->box[j] * d->hist[at];
		if (++at == d->nbox)
			at = 0;
	}
	d->out[d->nout++] = y;
	if (d->nout == OUT_BLOCK) {
		d->sink(d->out, d->nout, d->ctx);
		d->nout = 0;
	}
}

static void hint_add(dsp_t *d, float re, float im, float p)
{
	d->hr += re;
	d->hi += im;
	d->hp += p;
	if (++d->hn < d->hlen)
		return;
	if (d->nhint == d->caphint) {
		size_t cap = d->caphint ? 2 * d->caphint : 1024;
		float *h = realloc(d->hint, cap * 3 * sizeof *h);

		if (h == NULL)
			goto out;	// no hint past this point: not worth stopping for
		d->hint = h;
		d->caphint = cap;
	}
	d->hint[3 * d->nhint] = (float)d->hr;
	d->hint[3 * d->nhint + 1] = (float)d->hi;
	d->hint[3 * d->nhint + 2] = (float)d->hp;
	d->nhint++;
out:
	d->hr = d->hi = d->hp = 0;
	d->hn = 0;
}

// Filter the block in hand: outputs where the decimation puts them, each through the discriminator
static void iq_block(dsp_t *d)
{
	size_t n = d->nb, at = d->skip;
	const double hz = d->out_rate / (2 * M_PI);

	for (; at + d->ntaps <= n; at += d->dec) {
		const float *xi = d->bi + at, *xq = d->bq + at, *h = d->taps;
		float si = 0, sq = 0;

		for (unsigned k = 0; k < d->ntaps; k++) {
			si += h[k] * xi[k];
			sq += h[k] * xq[k];
		}
		if (d->have_prev) {
			float re = si * d->pi + sq * d->pq, im = sq * d->pi - si * d->pq;

			emit(d, (float)(atan2f(im, re) * hz));
			hint_add(d, re, im, si * si + sq * sq);
		}
		d->have_prev = true;
		d->pi = si;
		d->pq = sq;
	}
	// Keep what the next outputs still need
	if (at < n) {
		memmove(d->bi, d->bi + at, (n - at) * sizeof *d->bi);
		memmove(d->bq, d->bq + at, (n - at) * sizeof *d->bq);
		d->nb = n - at;
		d->skip = 0;
	} else {
		d->nb = 0;
		d->skip = (unsigned)(at - n);
	}
}

static void iq_in(dsp_t *d, uint8_t bi, uint8_t bq)
{
	double i = (bi - 127.5) / 127.5, q = (bq - 127.5) / 127.5;

	d->st.samples++;
	d->st.full_scale += (bi == 0 || bi == 255) + (bq == 0 || bq == 255);
	d->dc_i += (i - d->dc_i) * d->dc_k;
	d->dc_q += (q - d->dc_q) * d->dc_k;
	i -= d->dc_i;
	q -= d->dc_q;
	if (d->nco_step != 0) {
		double c = cos(d->nco), s = sin(d->nco), t = i * c - q * s;

		q = i * s + q * c;
		i = t;
		d->nco += d->nco_step;
		if (d->nco > M_PI)
			d->nco -= 2 * M_PI;
		else if (d->nco < -M_PI)
			d->nco += 2 * M_PI;
	}
	d->bi[d->nb] = (float)i;
	d->bq[d->nb] = (float)q;
	if (++d->nb == d->ntaps - 1 + IN_BLOCK)
		iq_block(d);
}

static void fm_in(dsp_t *d, int16_t v)
{
	d->st.samples++;
	d->st.full_scale += v == INT16_MIN || v == INT16_MAX;
	d->acc += v;
	if (++d->nacc == d->dec) {
		emit(d, (float)(d->acc / d->dec));
		d->acc = 0;
		d->nacc = 0;
	}
}

dsp_t *dsp_open(int fmt, double rate, double shift_hz, double bw_hz, dsp_sink_t sink, void *ctx)
{
	dsp_t *d;
	double sps, half, sum = 0;
	int j;

	if (rate < 4 * DSP_SYM_RATE || rate > 20e6)
		return NULL;
	d = calloc(1, sizeof *d);
	if (d == NULL)
		return NULL;
	d->fmt = fmt;
	d->rate = rate;
	d->sink = sink;
	d->ctx = ctx;
	d->dec = (unsigned)(rate / WORK_RATE + 0.5);
	if (d->dec == 0)
		d->dec = 1;
	d->out_rate = rate / d->dec;

	// The integrate filter: each sample's share of a window one symbol wide around the center one
	sps = d->out_rate / DSP_SYM_RATE;
	half = sps / 2;
	j = (int)ceil(half - 0.5);
	d->nbox = (unsigned)(2 * j + 1);
	d->box = calloc(d->nbox, sizeof *d->box);
	d->hist = calloc(d->nbox, sizeof *d->hist);
	if (d->box == NULL || d->hist == NULL)
		goto fail;
	for (int k = -j; k <= j; k++) {
		double lo = fmax(k - 0.5, -half), hi = fmin(k + 0.5, half);

		d->box[k + j] = (float)(hi > lo ? (hi - lo) / sps : 0);
	}

	if (fmt == DSP_IQ_U8) {
		double fc, w;

		if (bw_hz < 6000)
			bw_hz = 6000;
		// The passband may not reach past what the working rate carries
		if (bw_hz / 2 + TRANSITION_HZ > d->out_rate / 2)
			bw_hz = d->out_rate - 2 * TRANSITION_HZ;
		if (bw_hz < 6000)
			goto fail;
		d->ntaps = (unsigned)(3.3 * rate / TRANSITION_HZ) | 1;
		d->taps = malloc(d->ntaps * sizeof *d->taps);
		d->bi = malloc((d->ntaps + IN_BLOCK) * sizeof *d->bi);
		d->bq = malloc((d->ntaps + IN_BLOCK) * sizeof *d->bq);
		if (d->taps == NULL || d->bi == NULL || d->bq == NULL)
			goto fail;
		fc = (bw_hz / 2 + TRANSITION_HZ / 2) / rate;	// the -6 dB point, in cycles per sample
		for (unsigned k = 0; k < d->ntaps; k++) {
			double x = (double)k - (d->ntaps - 1) / 2.0;

			w = 0.54 - 0.46 * cos(2 * M_PI * k / (d->ntaps - 1));
			w *= x == 0 ? 2 * fc : sin(2 * M_PI * fc * x) / (M_PI * x);
			d->taps[k] = (float)w;
			sum += w;
		}
		for (unsigned k = 0; k < d->ntaps; k++)
			d->taps[k] = (float)(d->taps[k] / sum);
		d->nco_step = -2 * M_PI * shift_hz / rate;
		d->dc_k = 1 / (0.25 * rate);
		d->hlen = (unsigned)(d->out_rate / HINT_PER_S);
		// Output i is centered on input i dec + (ntaps - 1) / 2; the discriminator sits half an output sample
		// before the later of its two; the integrate filter's output m is centered on discriminator sample m - j
		d->t0 = ((d->ntaps - 1) / 2.0 - 0.5 * d->dec - (double)j * d->dec) / rate + 1.0 / d->out_rate;
	} else {
		d->t0 = ((d->dec - 1) / 2.0 - (double)j * d->dec) / rate;
	}
	return d;
fail:
	dsp_close(d);
	return NULL;
}

void dsp_push(dsp_t *d, const uint8_t *bytes, size_t n)
{
	size_t at = 0;

	// Both formats take two bytes at a time
	if (d->ncarry && n) {
		uint8_t a = d->carry[0], b = bytes[at++];

		d->ncarry = 0;
		if (d->fmt == DSP_IQ_U8)
			iq_in(d, a, b);
		else
			fm_in(d, (int16_t)(a | b << 8));
	}
	for (; at + 2 <= n; at += 2) {
		if (d->fmt == DSP_IQ_U8)
			iq_in(d, bytes[at], bytes[at + 1]);
		else
			fm_in(d, (int16_t)(bytes[at] | bytes[at + 1] << 8));
	}
	if (at < n)
		d->carry[d->ncarry++] = bytes[at];
}

double dsp_out_rate(const dsp_t *d)
{
	return d->out_rate;
}

double dsp_out_t0(const dsp_t *d)
{
	return d->t0;
}

static int cmp_power(const void *a, const void *b)
{
	float pa = ((const float *)a)[2], pb = ((const float *)b)[2];

	return pa < pb ? 1 : pa > pb ? -1 : 0;
}

void dsp_stats(dsp_t *d, dsp_stats_t *st)
{
	// What is left in the filters is under a millisecond of the recording: flush what was made of it
	if (d->nout) {
		d->sink(d->out, d->nout, d->ctx);
		d->nout = 0;
	}
	*st = d->st;
	st->hint_valid = false;
	if (d->nhint >= 20) {
		size_t top = d->nhint / 20;
		double re = 0, im = 0;

		qsort(d->hint, d->nhint, 3 * sizeof *d->hint, cmp_power);
		for (size_t i = 0; i < top; i++) {
			re += d->hint[3 * i];
			im += d->hint[3 * i + 1];
		}
		st->hint_hz = atan2(im, re) * d->out_rate / (2 * M_PI) - d->nco_step * d->rate / (2 * M_PI);
		st->hint_valid = true;
	}
}

void dsp_close(dsp_t *d)
{
	if (d == NULL)
		return;
	free(d->taps);
	free(d->bi);
	free(d->bq);
	free(d->hint);
	free(d->box);
	free(d->hist);
	free(d);
}
