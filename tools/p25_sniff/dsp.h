// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (c) 2026 Jeff Gustafson
// The front end of p25_sniff: bytes of a recording to discriminator samples that went through a one-symbol
// integrate filter, at a working rate near 48 kHz. Two inputs: raw I/Q from rtl_sdr (unsigned 8-bit pairs) and
// discriminator audio from rtl_fm (signed 16-bit little-endian).
#ifndef P25_SNIFF_DSP_H
#define P25_SNIFF_DSP_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#define DSP_SYM_RATE	4800.0

enum { DSP_IQ_U8, DSP_FM_S16 };

// n filtered samples. I/Q input: in Hz (positive = above the tuned frequency). Audio input: in input counts
typedef void (*dsp_sink_t)(const float *y, size_t n, void *ctx);

typedef struct {
	uint64_t samples;	// input samples (I/Q pairs or audio samples)
	uint64_t full_scale;	// I/Q: values at 0 or 255; audio: at -32768 or 32767
	bool hint_valid;	// I/Q only: hint_hz is the mean frequency of the strongest twentieth of the recording
	double hint_hz;
} dsp_stats_t;

typedef struct dsp dsp_t;

// rate: of the input, samples per second. shift_hz: I/Q only, the signal's offset from the center to take out
// before the channel filter. bw_hz: I/Q only, the channel filter's passband (both sides together). NULL when the
// rate can't be used
dsp_t *dsp_open(int fmt, double rate, double shift_hz, double bw_hz, dsp_sink_t sink, void *ctx);
void dsp_push(dsp_t *d, const uint8_t *bytes, size_t n);
// The rate of the samples handed to the sink, and the time in the recording of the first of them
double dsp_out_rate(const dsp_t *d);
double dsp_out_t0(const dsp_t *d);
void dsp_stats(dsp_t *d, dsp_stats_t *st);
void dsp_close(dsp_t *d);

#endif
