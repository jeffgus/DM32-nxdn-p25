// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (c) 2026 Jeff Gustafson
// The self-test's recordings for ysf_sniff. Four made-up YSF transmissions, every frame built by the firmware's own
// transmit sequence builder (core/ysf/ysf_tx.c), with made-up Q-prefix call signs (never issued):
//
//   DN (V/D mode 2), wide, group call to ALL (sent as ten asterisks), DG-ID 5, two cycles with data units that
//     carry a position message from the firmware's own encoder (40 N 75 W, not a place anybody was)
//   V/D mode 1, narrow, radio-ID call, SQL bit set, two cycles, with the remarks in CSD3
//   VW (voice full rate), wide, with the CSD3 sub-header, ten communication frames
//   Data FR, wide, one cycle, with text in the data units
//
// with 300 ms of no carrier between them. Each transmission is shaped as C4FM (raised cosine 0.2 with the inverse
// sinc shaper, which the receiver's integrate filter undoes: +-2700 / +-900 Hz wide, +-1350 / +-450 Hz narrow at
// the symbol centres) or, in one recording, with a plain root raised cosine 0.2, and written as rtl_sdr would
// (unsigned 8-bit I/Q with a frequency offset and noise, one recording driven hard into clipping) and as rtl_fm would
// (signed 16-bit discriminator audio). expect.txt gets the lines the tool's dump must contain; dev.txt the nominal
// outer deviation of each transmission.
#include <math.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "air/air_syms.h"
#include "ysf/ysf_frame.h"
#include "ysf/ysf_gps.h"
#include "ysf/ysf_tx.h"

#define SYM_RATE	4800.0
#define MAX_SYMS	40000
#define SPAN		8		// symbols each side of the shaping filter
#define FINE		64		// table steps per symbol
#define LAT		400000000	// 40 N, 1e-7 degree
#define LON		(-750000000)	// 75 W

static int8_t level[MAX_SYMS];
static float outer_hz[MAX_SYMS];	// the deviation of +3 at each symbol (0: carrier off)
static int nsyms;
static FILE *expect, *devs;
static double shape_c4fm[2 * SPAN * FINE + 1], shape_rrc[2 * SPAN * FINE + 1];

static uint32_t rng_state = 0x1234567u;
static uint32_t rng(void)
{
	rng_state ^= rng_state << 13;
	rng_state ^= rng_state >> 17;
	rng_state ^= rng_state << 5;
	return rng_state;
}

static double gauss(void)
{
	double u = (rng() + 1.0) / 4294967297.0, v = rng() / 4294967296.0;

	return sqrt(-2 * log(u)) * cos(2 * M_PI * v);
}

static void put_sym(uint8_t dibit, double outer)
{
	if (nsyms >= MAX_SYMS) {
		fprintf(stderr, "gen_test: too many symbols\n");
		exit(1);
	}
	level[nsyms] = air_sym_level(dibit);
	outer_hz[nsyms++] = (float)outer;
}

static void carrier_off(int ms)
{
	nsyms += (int)(ms * SYM_RATE / 1000);
	if (nsyms >= MAX_SYMS) {
		fprintf(stderr, "gen_test: too many symbols\n");
		exit(1);
	}
}

// Fixed text for the call-sign fields: ten characters, space padded
static void call(char dst[YSF_CALLSIGN_LEN], const char *s)
{
	memset(dst, ' ', YSF_CALLSIGN_LEN);
	memcpy(dst, s, strlen(s) < YSF_CALLSIGN_LEN ? strlen(s) : YSF_CALLSIGN_LEN);
}

static void gps_data(void *ctx, unsigned index, uint8_t out[20])
{
	static uint8_t msg[YSF_GPS_LEN];

	(void)ctx;
	ysf_gps_encode(YSF_GPS_RADIO_DEFAULT, LAT, LON, YSF_GPS_NO_SPEED, YSF_GPS_NO_SPEED, msg);
	// DN: ten octets a unit, DT1 then DT2
	memset(out, 0, 20);
	if (index < 2)
		memcpy(out, msg + 10 * index, 10);
}

static void text_data(void *ctx, unsigned index, uint8_t out[20])
{
	(void)ctx;
	memset(out, 0, 20);
	snprintf((char *)out, 20, "QDATA UNIT %02u", index);
}

static void voice(void *ctx, unsigned frame_no, unsigned block, uint8_t *vch, unsigned len)
{
	(void)ctx;
	(void)frame_no;
	(void)block;
	for (unsigned i = 0; i < len; i++)
		vch[i] = (uint8_t)rng();
}

// The carrier comes up with a few symbols of the alternating preamble before the first frame
static void transmission(const ysf_tx_config *c)
{
	double outer = c->dev ? 1350 : 2700;
	unsigned total = ysf_tx_total_frames(c);
	uint8_t frame[YSF_FRAME_BYTES], dib[YSF_FRAME_DIBITS];

	for (int i = 0; i < 48; i++)
		put_sym(i & 1 ? 3 : 1, outer);
	for (unsigned n = 0; n < total; n++) {
		if (!ysf_tx_frame_build(c, n, frame)) {
			fprintf(stderr, "gen_test: frame %u not built\n", n);
			exit(1);
		}
		ysf_bytes_to_dibits(frame, YSF_FRAME_BYTES, dib);
		for (unsigned k = 0; k < YSF_FRAME_DIBITS; k++)
			put_sym(dib[k], outer);
	}
	for (int i = 0; i < 8; i++)
		put_sym(1, outer);
	fprintf(devs, "%.0f\n", outer);
	fprintf(expect, "  frames: %u\n", total);
}

static void base(ysf_tx_config *c)
{
	memset(c, 0, sizeof *c);
	c->cs = YSF_CS_CSD;
	c->cycles = 1;
	call(c->dest, "ALL");
	call(c->down, "");
	call(c->up, "");
	call(c->rem1, "");
	call(c->rem2, "");
	call(c->rem3, "");
	call(c->rem4, "");
	c->voice = voice;
}

static void make_all(void)
{
	ysf_tx_config c;
	uint8_t msg[YSF_GPS_LEN];
	int32_t lat, lon;

	// 1: DN with a position
	base(&c);
	c.dt = YSF_DT_VD_MODE2;
	c.cm = YSF_CM_GROUP;
	c.dgid = 5;
	c.cycles = 2;
	call(c.src, "QA1AAA");
	c.data = gps_data;
	transmission(&c);
	fprintf(expect, "HC fi=0 cs=2 cm=group bn=0 bt=0 fn=0 ft=0 dev=wide mr=0 voip=0 dt=DN sql=0 dgid=5 fich=ok\n");
	fprintf(expect, "CC fi=1 cs=2 cm=group bn=0 bt=0 fn=7 ft=7 dev=wide mr=0 voip=0 dt=DN sql=0 dgid=5 fich=ok\n");
	fprintf(expect, "TC fi=2 cs=2 cm=group bn=0 bt=0 fn=0 ft=0 dev=wide mr=0 voip=0 dt=DN sql=0 dgid=5 fich=ok\n");
	fprintf(expect, "dest \"**********\"  2A 2A 2A 2A 2A 2A 2A 2A 2A 2A\n");
	fprintf(expect, "src  \"QA1AAA....\"  51 41 31 41 41 41 20 20 20 20\n");
	fprintf(expect, "down \"..........\"  20 20 20 20 20 20 20 20 20 20\n");
	ysf_gps_encode(YSF_GPS_RADIO_DEFAULT, LAT, LON, YSF_GPS_NO_SPEED, YSF_GPS_NO_SPEED, msg);
	if (!ysf_gps_decode(msg, YSF_GPS_LEN, &lat, &lon)) {
		fprintf(stderr, "gen_test: the position message does not read back\n");
		exit(1);
	}
	fprintf(expect, "position message (the firmware's reader): %.6f %.6f, speed unknown, course unknown, model code %02X\n",
		lat / 1e7, lon / 1e7, YSF_GPS_RADIO_DEFAULT);
	fprintf(expect, "  gps: 2 messages, last %.6f %.6f\n", lat / 1e7, lon / 1e7);
	fprintf(expect, "  data_type: \"DN, V/D mode 2 (DT 2)\" x18\n");
	fprintf(expect, "  dgid: \"5\" x18\n");
	fprintf(expect, "  cc_fn_ft: \"0/7\" x2, \"1/7\" x2, \"2/7\" x2, \"3/7\" x2, \"4/7\" x2, \"5/7\" x2\n");
	carrier_off(300);

	// 2: V/D mode 1, narrow, radio-ID call with remarks
	base(&c);
	c.dt = YSF_DT_VD_MODE1;
	c.dev = 1;
	c.cm = YSF_CM_RADIO_ID;
	c.sql = 1;
	c.cycles = 2;
	call(c.dest, "*****QZ9AB");
	call(c.src, "QB2BBB");
	call(c.down, "QRPT1");
	call(c.up, "QRPT2");
	memcpy(c.rem1, "QREM1", 5);
	memcpy(c.rem2, "QREM2", 5);
	memcpy(c.rem3, "QREM3", 5);
	memcpy(c.rem4, "QZ9AB", 5);
	transmission(&c);
	fprintf(expect, "CC fi=1 cs=2 cm=radio-id bn=0 bt=0 fn=2 ft=2 dev=narrow mr=0 voip=0 dt=V/D-1 sql=1 dgid=0 fich=ok\n");
	fprintf(expect, "dest \"*****QZ9AB\"  2A 2A 2A 2A 2A 51 5A 39 41 42\n");
	fprintf(expect, "down \"QRPT1.....\"  51 52 50 54 31 20 20 20 20 20\n");
	fprintf(expect, "up   \"QRPT2.....\"  51 52 50 54 32 20 20 20 20 20\n");
	fprintf(expect, "rem1 \"QREM1\"  51 52 45 4D 31\n");
	fprintf(expect, "rem4 \"QZ9AB\"  51 5A 39 41 42\n");
	fprintf(expect, "  rem3: \"QREM3\" x2\n");
	fprintf(expect, "  sql: \"1\" x8\n");
	fprintf(expect, "  dev: \"narrow\" x8\n");
	carrier_off(300);

	// 3: VW with the sub-header
	base(&c);
	c.dt = YSF_DT_VOICE_FR;
	c.cm = YSF_CM_GROUP;
	c.vw_subheader = true;
	c.cycles = 1;
	call(c.src, "QC3CCC");
	memcpy(c.rem1, "QVW01", 5);
	transmission(&c);
	fprintf(expect, "CC fi=1 cs=2 cm=group bn=0 bt=0 fn=0 ft=1 dev=wide mr=0 voip=0 dt=VW sql=0 dgid=0 fich=ok\n");
	fprintf(expect, "sub-header CSD3 CRC ok, 0 bits corrected\n");
	fprintf(expect, "rem1 \"QVW01\"  51 56 57 30 31\n");
	fprintf(expect, "reserved 9 octets after it: 00 00 00 00 00 00 00 00 00\n");
	fprintf(expect, "src  \"QC3CCC....\"  51 43 33 43 43 43 20 20 20 20\n");
	carrier_off(300);

	// 4: Data FR with text
	base(&c);
	c.dt = YSF_DT_DATA_FR;
	c.cm = YSF_CM_GROUP;
	c.data = text_data;
	call(c.src, "QD4DDD");
	transmission(&c);
	fprintf(expect, "DCH-2 51 44 41 54 41 20 55 4E 49 54 20 30 30 00 00 00 00 00 00 00  |QDATA UNIT 00.......|\n");
	// (FN 7: DCH-1 is DT12, DCH-2 DT13, which the builder's data callback numbers 11 and 12)
	fprintf(expect, "DCH-1 51 44 41 54 41 20 55 4E 49 54 20 31 31 00 00 00 00 00 00 00  |QDATA UNIT 11.......|\n");
	fprintf(expect, "DCH-2 51 44 41 54 41 20 55 4E 49 54 20 31 32 00 00 00 00 00 00 00  |QDATA UNIT 12.......|\n");
	fprintf(expect, "  data_type: \"Data FR (DT 1)\" x10\n");
	carrier_off(200);
	fprintf(expect, "transmissions: 4\n");
	fprintf(expect, "firmware rx layer: 46 frames taken, 0 FICH failed, 0 DCH failed\n");
}

// The pulse each symbol makes, from its spectrum: C4FM (raised cosine 0.2 times x / sin x, so the receiver's
// one-symbol integrate filter leaves a raised cosine) or a plain root raised cosine 0.2. Both 1 at DC
static void make_shapes(void)
{
	const int steps = 600;

	for (int i = 0; i <= 2 * SPAN * FINE; i++) {
		double x = (double)i / FINE - SPAN, h = 0, r = 0;

		for (int s = 0; s < steps; s++) {
			double nu = (s + 0.5) * 0.6 / steps;
			double rc = nu < 0.4 ? 1 : 0.5 * (1 + cos(M_PI * (nu - 0.4) / 0.2));

			h += rc * (M_PI * nu / sin(M_PI * nu)) * cos(2 * M_PI * nu * x);
			r += sqrt(rc) * cos(2 * M_PI * nu * x);
		}
		shape_c4fm[i] = 2 * h * 0.6 / steps;
		shape_rrc[i] = 2 * r * 0.6 / steps;
	}
}

static double deviation(double u, const double *shape, double *amp)
{
	int k0 = (int)floor(u) - SPAN + 1, c = (int)floor(u + 0.5);
	double f = 0;

	for (int k = k0; k < k0 + 2 * SPAN; k++) {
		double pos;
		int i;

		if (k < 0 || k >= nsyms || outer_hz[k] == 0)
			continue;
		pos = (u - k + SPAN) * FINE;
		i = (int)pos;
		if (i < 0 || i >= 2 * SPAN * FINE)
			continue;
		f += level[k] * outer_hz[k] / 3 * (shape[i] + (shape[i + 1] - shape[i]) * (pos - i));
	}
	*amp = c >= 0 && c < nsyms && outer_hz[c] != 0 ? 1 : 0;
	return f;
}

typedef struct {
	const char *name;
	bool iq, rrc;
	double rate, offset_hz, snr_db, clock_ppm, amplitude;	// amplitude: of the carrier, 1 = full scale
} case_t;

static void write_case(const char *dir, const case_t *c)
{
	char path[512];
	FILE *f;
	double total_s = nsyms / SYM_RATE + 0.25, phase = 0, amp_now = 0;
	double a = c->amplitude, sigma = 0.15 * sqrt(c->rate / 12500 / pow(10, c->snr_db / 10) / 2);
	double pi_ = 0, pq_ = 1e-9;
	long n = (long)(total_s * c->rate);

	snprintf(path, sizeof path, "%s/%s", dir, c->name);
	f = fopen(path, "wb");
	if (f == NULL) {
		perror(path);
		exit(1);
	}
	for (long s = 0; s < n; s++) {
		double u = ((double)s / c->rate - 0.15) * SYM_RATE * (1 + c->clock_ppm * 1e-6), amp, i, q;
		double dev = deviation(u, c->rrc ? shape_rrc : shape_c4fm, &amp);

		amp_now += (amp - amp_now) * (SYM_RATE * 2 / c->rate);
		phase += 2 * M_PI * (c->offset_hz + dev) / c->rate;
		phase = remainder(phase, 2 * M_PI);
		i = a * amp_now * cos(phase) + sigma * gauss();
		q = a * amp_now * sin(phase) + sigma * gauss();
		if (c->iq) {
			double bi = floor(127.5 + 127.5 * i + 0.5), bq = floor(127.5 + 127.5 * q + 0.5);

			fputc((int)(bi < 0 ? 0 : bi > 255 ? 255 : bi), f);
			fputc((int)(bq < 0 ? 0 : bq > 255 ? 255 : bq), f);
		} else {
			double ang = atan2(q * pi_ - i * pq_, i * pi_ + q * pq_);
			int v = (int)lrint(ang / M_PI * 16384);

			fputc(v & 0xFF, f);
			fputc((v >> 8) & 0xFF, f);
			pi_ = i;
			pq_ = q;
		}
	}
	fclose(f);
}

int main(int argc, char **argv)
{
	static const case_t CASES[] = {
		{ "iq240.u8", true, false, 240000, 2000, 15, 0, 0.15 },
		// (rtl_sdr -f 445900000 for a signal on 446.000 MHz; and the same driven past full scale: about a third of
		// the values clip, as in a real recording of a strong signal)
		{ "iq240_100k.u8", true, false, 240000, 100000, 18, 30, 0.15 },
		{ "iq240_clip.u8", true, false, 240000, 100000, 25, -20, 1.6 },
		{ "iq240_rrc.u8", true, true, 240000, 100000, 18, 0, 0.15 },
		{ "fm48.s16", false, false, 48000, 300, 20, 20, 0.15 },
	};
	char path[512];
	const char *dir = argc > 1 ? argv[1] : "out";

	snprintf(path, sizeof path, "%s/expect.txt", dir);
	expect = fopen(path, "w");
	snprintf(path, sizeof path, "%s/dev.txt", dir);
	devs = fopen(path, "w");
	if (expect == NULL || devs == NULL) {
		perror(path);
		return 1;
	}
	carrier_off(100);
	make_all();
	fclose(expect);
	fclose(devs);
	make_shapes();
	for (size_t i = 0; i < sizeof CASES / sizeof CASES[0]; i++) {
		rng_state = 0x9E3779B9u + (uint32_t)i;
		write_case(dir, &CASES[i]);
	}
	return 0;
}
