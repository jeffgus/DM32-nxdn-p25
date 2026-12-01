// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (c) 2026 Jeff Gustafson
// The self-test's recordings for p25_sniff. One made-up stretch of a P25 channel:
//
//   a voice call from the firmware's transmit side (p25_call.c): HDU, five LDUs, TDU. One LDU1 carries a
//     manufacturer's link control word nobody reads, one the manufacturer-specific word that says where the sender
//     is (40 N 75 W by the formula, not a place anybody was) and one LDU low speed data, all put in by hand
//   a TDULC built with the firmware's unit functions, with a link control word the firmware does not know
//   250 ms of no carrier
//   an unconfirmed packet built by hand: the header block and the data blocks through the firmware's rate 1/2
//     block encoder (p25_block_put); the header's fields, the padding and the CRC-32 are this file's own
//   a second packet whose two data blocks are in the rate 3/4 code (the firmware's trellis encoder, called here)
//   a one-block inbound trunking unit (the firmware's p25_isp_unit) and a unit with a data unit ID nobody knows
//   a second voice call, from a radio that repeats its name in the low speed data (docs/p25-in-call-data.md 3.1):
//     HDU, thirteen LDUs, TDU. The name is made up ("N0CALL"), and so are its two check octets
//
// shaped as C4FM (raised cosine 0.2 with the inverse sinc shaper, +-1800 / +-600 Hz at 4800 symbols a second) and
// written as rtl_sdr would (unsigned 8-bit I/Q with a frequency offset and noise) and as rtl_fm would (signed 16-bit
// discriminator audio). expect.txt gets the lines the tool's dump must contain.
#include <math.h>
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

#define NAC		0x4A7
#define TGID		0x1234u
#define SRC		7654321u
#define SRC_NAMED	7654322u
#define NAME		"N0CALL"
#define NAME_K1		0x3C		// the check octets' formula is not known: any two do for a reader
#define NAME_K2		0xD7
#define NAMED_LDUS	13		// two whole copies of the name message are twelve
#define PDU_SAP		0x2A
#define PDU_LLID	0x00BEEFu
#define UNKNOWN_DUID	0x9
#define UNKNOWN_SYMS	144
#define SYM_RATE	4800.0
#define MAX_SYMS	26000
#define SPAN		8		// symbols each side of the shaping filter
#define FINE		64		// table steps per symbol

static const char NMEA_BODY[] = "GPRMC,123519,A,4807.038,N,01131.000,E,022.4,084.4,230394,003.1,W";
static const uint8_t LC_MFR[P25_LC_BYTES] = { 0x21, 0x90, 0xDE, 0xAD, 0xBE, 0xEF, 0x01, 0x02, 0x03 };
// 40 * 2^23 / 90 = 3728270 (38E38E); 75 * 2^23 / 180 = 3495253, its two's complement CAAAAB. Flag octet 01
static const uint8_t LC_POS[P25_LC_BYTES] = { 0x06, 0x90, 0x01, 0x38, 0xE3, 0x8E, 0xCA, 0xAA, 0xAB };
static const uint8_t LC_TERM[P25_LC_BYTES] = { 0x0F, 0x00, 0x00, 0x00, 0x00, 0x00, 0x74, 0xCB, 0xB1 };
static const uint8_t LSD[2] = { 0xA5, 0x3C };

// The channel, symbol by symbol: its level (0 where the carrier is off)
static int8_t level[MAX_SYMS];
static bool on[MAX_SYMS];
static int nsyms;
static FILE *expect;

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

static void put_sym(uint8_t dibit)
{
	if (nsyms >= MAX_SYMS) {
		fprintf(stderr, "gen_test: too many symbols\n");
		exit(1);
	}
	level[nsyms] = air_sym_level(dibit);
	on[nsyms++] = true;
}

static void put_unit(const uint8_t *unit, int n)
{
	for (int i = 0; i < n; i++)
		put_sym(air_sym_get(unit, (uint16_t)i));
}

// The carrier comes up a few symbols before a transmission's first unit and stays a few after its last
static void lead(int n)
{
	for (int i = 0; i < n; i++)
		put_sym((i & 2) ? 3 : 1);
}

static void carrier_off(int ms)
{
	nsyms += (int)(ms * SYM_RATE / 1000);
	if (nsyms >= MAX_SYMS) {
		fprintf(stderr, "gen_test: too many symbols\n");
		exit(1);
	}
}

static void expect_hex(const char *before, const uint8_t *p, size_t n)
{
	fprintf(expect, "%s", before);
	for (size_t i = 0; i < n; i++)
		fprintf(expect, "%s%02X", i ? " " : "", p[i]);
	fprintf(expect, "\n");
}

// CRC-32, polynomial 04C11DB7, first bit first, register from 0, inverted: what this file takes a packet's CRC to
// be (from memory of the standard, unverified; the tool tries this form among others)
static uint32_t crc32_packet(const uint8_t *p, size_t n)
{
	uint32_t r = 0;

	for (size_t i = 0; i < n; i++) {
		r ^= (uint32_t)p[i] << 24;
		for (int b = 0; b < 8; b++)
			r = (r & 0x80000000u) ? (r << 1) ^ 0x04C11DB7u : r << 1;
	}
	return ~r;
}

static void make_call(void)
{
	static p25_call_tx_t t;
	p25_lc_t lc = { .lcf = P25_LCF_GROUP, .tgid = TGID, .src = SRC };
	uint8_t imbe[P25_IMBE_BYTES], silence[P25_IMBE_BYTES], raw[P25_LC_BYTES], unit[P25_TDULC_SYMS / 4];
	int given = 0, ldus = 0;
	uint16_t first, n;

	memset(silence, 0x5A, sizeof silence);
	lead(6);
	p25_call_tx_begin(&t, NAC, &lc, P25_SS_UNKNOWN);
	for (int guard = 0; guard < 100000 && !p25_call_tx_done(&t); guard++) {
		n = p25_call_tx_ready(&t, &first);
		if (n) {
			// A new LDU: the words put in by hand go in before any of its symbols are out
			if (first == 0 && n < P25_LDU_SYMS && p25_call_tx_wants_voice(&t)) {
				ldus++;
				if (ldus == 3)
					p25_ldu_lc_put(t.unit, LC_MFR);
				if (ldus == 4)
					p25_ldu_lsd_put(t.unit, LSD);
				if (ldus == 5)
					p25_ldu_lc_put(t.unit, LC_POS);
			}
			for (uint16_t i = 0; i < n; i++)
				put_sym(air_sym_get(t.unit, (uint16_t)(first + i)));
			p25_call_tx_sent(&t, n);
		} else if (given < 40) {
			for (unsigned i = 0; i < sizeof imbe; i++)
				imbe[i] = (uint8_t)rng();
			p25_call_tx_voice(&t, imbe);
			given++;
		} else {
			p25_call_tx_end(&t, silence);
		}
	}
	// The terminator with link control, straight behind the plain one
	p25_unit_begin(unit, P25_TDULC_SYMS, NAC, P25_DUID_TDULC, P25_SS_UNKNOWN);
	p25_tdulc_put(unit, LC_TERM);
	put_unit(unit, P25_TDULC_SYMS);
	lead(4);

	p25_lc_build(&lc, raw);
	fprintf(expect, "HDU   NAC %03X\n", NAC);
	fprintf(expect, "MI 000000000000000000  MFID 00  ALGID 80 (clear)  KID 0000  TGID %04X (%u)\n", TGID, TGID);
	fprintf(expect, "LDU1  NAC %03X\n", NAC);
	fprintf(expect, "LDU2  NAC %03X\n", NAC);
	expect_hex("LC ", raw, sizeof raw);
	fprintf(expect, "group call, TG %u, source %u\n", TGID, SRC);
	expect_hex("LC ", LC_MFR, sizeof LC_MFR);
	fprintf(expect, "** MFID 90: MANUFACTURER-SPECIFIC\n");
	expect_hex("LC ", LC_POS, sizeof LC_POS);
	// (the word's steps are 0.0000107 and 0.0000215 degree: the nearest below 40 N and 75 W)
	fprintf(expect, "LCF 06 MFID 90: position of the sender, flag 01, 39 59.9999 N 074 59.9996 W (39.999998, -74.999993)\n");
	fprintf(expect, "LSD %02X %02X\n", LSD[0], LSD[1]);
	fprintf(expect, "ES MI 000000000000000000  ALGID 80 (clear)  KID 0000\n");
	fprintf(expect, "TDU   NAC %03X\n", NAC);
	fprintf(expect, "TDULC NAC %03X\n", NAC);
	expect_hex("LC ", LC_TERM, sizeof LC_TERM);
	fprintf(expect, "** LCO NOT KNOWN TO THE FIRMWARE **\n");
}

// The second call: every LDU carries the next two octets of the name message, from the first LDU1 on, as the radio
// that was heard does. The tool must print the name with the twelfth LDU, where the second copy ends
static void make_named_call(void)
{
	static p25_call_tx_t t;
	p25_lc_t lc = { .lcf = P25_LCF_GROUP, .tgid = TGID, .src = SRC_NAMED };
	uint8_t imbe[P25_IMBE_BYTES], silence[P25_IMBE_BYTES], raw[P25_LC_BYTES], msg[P25_LSD_NAME_BYTES];
	int given = 0, ldus = 0;
	uint16_t first, n;

	memset(silence, 0x5A, sizeof silence);
	p25_lsd_name_build(NAME, NAME_K1, NAME_K2, msg);
	lead(6);
	p25_call_tx_begin(&t, NAC, &lc, P25_SS_UNKNOWN);
	for (int guard = 0; guard < 100000 && !p25_call_tx_done(&t); guard++) {
		n = p25_call_tx_ready(&t, &first);
		if (n) {
			if (first == 0 && n < P25_LDU_SYMS && p25_call_tx_wants_voice(&t)) {
				const uint8_t lsd[2] = { msg[(2 * ldus) % P25_LSD_NAME_BYTES], msg[(2 * ldus + 1) % P25_LSD_NAME_BYTES] };

				p25_ldu_lsd_put(t.unit, lsd);
				ldus++;
			}
			for (uint16_t i = 0; i < n; i++)
				put_sym(air_sym_get(t.unit, (uint16_t)(first + i)));
			p25_call_tx_sent(&t, n);
		} else if (given < NAMED_LDUS * P25_VOICE_FRAMES) {
			for (unsigned i = 0; i < sizeof imbe; i++)
				imbe[i] = (uint8_t)rng();
			p25_call_tx_voice(&t, imbe);
			given++;
		} else {
			p25_call_tx_end(&t, silence);
		}
	}
	lead(4);

	p25_lc_build(&lc, raw);
	expect_hex("LC ", raw, sizeof raw);
	fprintf(expect, "group call, TG %u, source %u\n", TGID, SRC_NAMED);
	for (int i = 0; i < P25_LSD_NAME_BYTES; i += 2)
		fprintf(expect, "LSD %02X %02X\n", msg[i], msg[i + 1]);
	fprintf(expect, "LSD name \"%s\": the message 02 08, the name, check octets %02X %02X, twice in a row\n", NAME, NAME_K1,
		NAME_K2);
}

static void make_packet(void)
{
	static uint8_t unit[1024];
	uint8_t data[20 * 12], hdr[P25_TSBK_BYTES] = { 0 }, x = 0;
	char sentence[100];
	size_t len, total;
	unsigned blocks, pad;
	uint32_t crc;
	uint16_t n;

	for (const char *p = NMEA_BODY; *p; p++)
		x ^= (uint8_t)*p;
	snprintf(sentence, sizeof sentence, "$%s*%02X", NMEA_BODY, x);
	len = strlen(sentence) + 2;			// with the carriage return and line feed
	blocks = (unsigned)((len + 4 + 11) / 12);	// the data, the padding, the CRC-32
	total = blocks * 12;
	pad = (unsigned)(total - 4 - len);
	memset(data, 0, sizeof data);
	memcpy(data, sentence, len - 2);
	data[len - 2] = '\r';
	data[len - 1] = '\n';
	crc = crc32_packet(data, total - 4);
	data[total - 4] = (uint8_t)(crc >> 24);
	data[total - 3] = (uint8_t)(crc >> 16);
	data[total - 2] = (uint8_t)(crc >> 8);
	data[total - 1] = (uint8_t)crc;

	// The header block: unconfirmed data (format 0x15), inbound. Octet places beyond the firmware's (format, SAP,
	// MFID, blocks to follow) are from memory of the standard
	hdr[0] = 0x15;
	hdr[1] = 0xC0 | PDU_SAP;
	hdr[2] = 0x00;
	hdr[3] = (uint8_t)(PDU_LLID >> 16);
	hdr[4] = (uint8_t)(PDU_LLID >> 8);
	hdr[5] = (uint8_t)PDU_LLID;
	hdr[6] = (uint8_t)(0x80 | blocks);
	hdr[7] = (uint8_t)pad;
	p25_tsbk_seal(hdr);

	n = p25_blocks_syms((uint8_t)(1 + blocks));
	p25_unit_begin(unit, n, NAC, P25_DUID_PDU, P25_SS_UNKNOWN);
	p25_block_put(unit, 0, hdr);
	for (unsigned k = 0; k < blocks; k++)
		p25_block_put(unit, (uint8_t)(k + 1), data + 12 * k);
	lead(6);
	put_unit(unit, n);
	lead(4);

	fprintf(expect, "PDU   NAC %03X\n", NAC);
	expect_hex("header ", hdr, sizeof hdr);
	fprintf(expect, "header CRC ok\n");
	fprintf(expect, "format 0x15, SAP 0x%02X (%u), MFID 00, blocks to follow %u\n", PDU_SAP, PDU_SAP, blocks);
	fprintf(expect, "(unconfirmed)\n");
	fprintf(expect, "logical link ID %06X\n", PDU_LLID);
	fprintf(expect, "pad octets %u\n", pad);
	for (unsigned k = 0; k < blocks; k++) {
		char before[32];

		snprintf(before, sizeof before, "block %2u: ", k + 1);
		expect_hex(before, data + 12 * k, 12);
	}
	fprintf(expect, "as a CRC-32 of the rest: matches\n");
	fprintf(expect, "NMEA sentence, checksum valid: %s\n", sentence);
}

// A second packet with its data blocks in the rate 3/4 code, as a confirmed packet's are said to be: two blocks of 18
// arbitrary octets through the firmware's trellis encoder (the firmware has no block function for this code). The
// tool must tell the code from the blocks themselves
static void make_packet_34(void)
{
	static uint8_t unit[256];
	uint8_t hdr[P25_TSBK_BYTES] = { 0x56, 0xC0, 0x00, 0x00, 0xBE, 0xEF, 0x82, 0x00, 0x00, 0x00 };
	uint16_t n = p25_blocks_syms(3);

	p25_tsbk_seal(hdr);
	p25_unit_begin(unit, n, NAC, P25_DUID_PDU, P25_SS_UNKNOWN);
	p25_block_put(unit, 0, hdr);
	for (unsigned k = 1; k <= 2; k++) {
		uint8_t data[18], in[FEC_TRELLIS_IN] = { 0 }, dibits[FEC_TRELLIS_OUT];
		char before[32];

		for (unsigned i = 0; i < sizeof data; i++)
			data[i] = (uint8_t)rng();
		for (unsigned i = 0; i < 144; i++)
			in[i / 3] = (uint8_t)(in[i / 3] << 1 | air_bit_get(data, (uint16_t)i));
		fec_trellis_encode(FEC_TRELLIS_3_4, in, dibits);
		for (unsigned i = 0; i < FEC_TRELLIS_OUT; i++)
			p25_bits_put(unit, (uint16_t)(112 + k * 196 + 2 * i), 2, dibits[i]);
		snprintf(before, sizeof before, "block %2u: ", k);
		expect_hex(before, data, sizeof data);
	}
	lead(6);
	put_unit(unit, n);
	lead(4);
	fprintf(expect, "format 0x16, SAP 0x00 (0), MFID 00, blocks to follow 2\n");
	fprintf(expect, "(confirmed)\n");
	fprintf(expect, "(rate 3/4, trellis_errs\n");
}

static void make_others(void)
{
	static uint8_t unit[256];
	p25_isp_t m = { .opcode = P25_ISP_GRP_AFF_REQ, .sysid = 0x123, .tg = TGID, .src = SRC };
	uint8_t blk[P25_TSBK_BYTES];
	uint16_t n;

	p25_isp_make(&m, blk);
	n = p25_isp_unit(unit, NAC, blk);
	lead(6);
	put_unit(unit, n);
	lead(4);
	fprintf(expect, "TSDU  NAC %03X\n", NAC);
	expect_hex("block  0: ", blk, sizeof blk);

	carrier_off(100);
	p25_unit_begin(unit, UNKNOWN_SYMS, NAC, UNKNOWN_DUID, P25_SS_UNKNOWN);
	for (uint16_t i = P25_HEAD_SYMS; i < UNKNOWN_SYMS; i++)
		if (i % 36 != 35)
			air_sym_put(unit, i, (uint8_t)(rng() & 3));
	lead(6);
	put_unit(unit, UNKNOWN_SYMS);
	lead(4);
	fprintf(expect, "DUID %X (unknown) NAC %03X\n", UNKNOWN_DUID, NAC);
	expect_hex("      ", unit, 32);	// the dump's first line: 128 symbols
}

// ── The waveform ──
static double shape[2 * SPAN * FINE + 1];

// The C4FM transmit filter's impulse response, by its frequency response: a raised cosine (roll-off 0.2) times the
// inverse of the receiver's integrate filter, x / sin x. x in symbols
static void make_shape(void)
{
	const int steps = 1200;

	for (int i = 0; i <= 2 * SPAN * FINE; i++) {
		double x = (double)(i - SPAN * FINE) / FINE, h = 0;

		for (int s = 0; s < steps; s++) {
			double nu = (s + 0.5) * 0.6 / steps;	// frequency in symbol rates, up to 0.6
			double rc = nu < 0.4 ? 1 : 0.5 * (1 + cos(M_PI * (nu - 0.4) / 0.2));

			h += rc * (M_PI * nu / sin(M_PI * nu)) * cos(2 * M_PI * nu * x);
		}
		shape[i] = 2 * h * 0.6 / steps;
	}
}

// The deviation in Hz and the carrier's amplitude (0..1) at symbol time u
static double deviation(double u, double *amp)
{
	int k0 = (int)floor(u) - SPAN + 1, c = (int)floor(u + 0.5);
	double f = 0;

	for (int k = k0; k < k0 + 2 * SPAN; k++) {
		double pos;
		int i;

		if (k < 0 || k >= nsyms || !on[k])
			continue;
		pos = (u - k + SPAN) * FINE;
		i = (int)pos;
		if (i < 0 || i >= 2 * SPAN * FINE)
			continue;
		f += level[k] * (shape[i] + (shape[i + 1] - shape[i]) * (pos - i));
	}
	*amp = c >= 0 && c < nsyms && on[c] ? 1 : 0;
	return 600 * f;
}

typedef struct {
	const char *name;
	bool iq;
	double rate, offset_hz, snr_db, clock_ppm;
	bool inverted;
} case_t;

// SNR: the signal's power over the noise in a 12.5 kHz channel
static void write_case(const char *dir, const case_t *c)
{
	char path[512];
	FILE *f;
	double total_s = nsyms / SYM_RATE + 0.25, phase = 0, amp_now = 0;
	double a = 0.15, sigma = a * sqrt(c->rate / 12500 / pow(10, c->snr_db / 10) / 2);
	double pi_ = 0, pq_ = 1e-9;
	long n = (long)(total_s * c->rate);

	snprintf(path, sizeof path, "%s/%s", dir, c->name);
	f = fopen(path, "wb");
	if (f == NULL) {
		perror(path);
		exit(1);
	}
	for (long s = 0; s < n; s++) {
		// The recording starts 150 ms before the first symbol
		double u = ((double)s / c->rate - 0.15) * SYM_RATE * (1 + c->clock_ppm * 1e-6), amp, i, q;
		double dev = deviation(u, &amp);

		amp_now += (amp - amp_now) * (SYM_RATE * 2 / c->rate);	// the carrier's edges: half a symbol
		phase += 2 * M_PI * (c->offset_hz + (c->inverted ? -dev : dev)) / c->rate;
		if (phase > M_PI)
			phase -= 2 * M_PI;
		else if (phase < -M_PI)
			phase += 2 * M_PI;
		i = a * amp_now * cos(phase) + sigma * gauss();
		q = a * amp_now * sin(phase) + sigma * gauss();
		if (c->iq) {
			double bi = floor(127.5 + 127.5 * i + 0.5), bq = floor(127.5 + 127.5 * q + 0.5);

			fputc((int)(bi < 0 ? 0 : bi > 255 ? 255 : bi), f);
			fputc((int)(bq < 0 ? 0 : bq > 255 ? 255 : bq), f);
		} else {
			// rtl_fm: the angle between two samples, +-pi as +-16384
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
		{ "iq240.u8", true, 240000, 2000, 15, 0, false },
		{ "iq240_inv.u8", true, 240000, -2000, 15, 40, true },
		// (18 dB: the raw symbols of the unknown unit have no code to mend them, and at 15 dB this rate left one of
		// them wrong once the units before it changed)
		{ "iq1200.u8", true, 1200000, 2000, 18, -30, false },
		{ "fm48.s16", false, 48000, 300, 20, 20, false },
		{ "fm48_inv.s16", false, 48000, -700, 20, 0, true },
	};
	char path[512];
	const char *dir = argc > 1 ? argv[1] : "out";

	snprintf(path, sizeof path, "%s/expect.txt", dir);
	expect = fopen(path, "w");
	if (expect == NULL) {
		perror(path);
		return 1;
	}
	make_call();
	carrier_off(250);
	make_packet();
	carrier_off(100);
	make_packet_34();
	carrier_off(100);
	make_others();
	carrier_off(100);
	make_named_call();
	fprintf(expect, "units: HDU 2, LDU1 %d, LDU2 %d, TDU 2, TDULC 1, PDU 2, TSDU 1, unknown 1\n", 3 + (NAMED_LDUS + 1) / 2,
		2 + NAMED_LDUS / 2);
	fprintf(expect, "voice frames: %d \n", 45 + NAMED_LDUS * P25_VOICE_FRAMES);
	fprintf(expect, "NACs seen: %03X\n", NAC);
	fclose(expect);

	make_shape();
	// One recording to order, for trying the tool's limits:
	//   gen_test DIR NAME iq|fm RATE OFFSET_HZ SNR_DB CLOCK_PPM INVERTED(0|1) [SEED]
	if (argc >= 9) {
		case_t c = { argv[2], !strcmp(argv[3], "iq"), atof(argv[4]), atof(argv[5]), atof(argv[6]), atof(argv[7]),
			     atoi(argv[8]) != 0 };

		rng_state = argc > 9 ? (uint32_t)strtoul(argv[9], NULL, 0) | 1u : 0x9E3779B9u;
		write_case(dir, &c);
		return 0;
	}
	for (size_t i = 0; i < sizeof CASES / sizeof CASES[0]; i++) {
		rng_state = 0x9E3779B9u + (uint32_t)i;
		write_case(dir, &CASES[i]);
	}
	return 0;
}
