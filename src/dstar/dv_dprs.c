// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (c) 2026 Jeff Gustafson
// A station's position in a D-STAR voice stream's slow data (dv_dprs.h)
#include "dv_dprs.h"

#include <string.h>

#define CRC_AT 10u	// a D-PRS line's CRC starts behind "$$CRCxxxx,"

static uint16_t crc_step(uint16_t crc, uint8_t ch)
{
	crc ^= ch;
	for (unsigned i = 0; i < 8; i++)
		crc = (uint16_t)((crc >> 1) ^ ((crc & 1u) ? 0x8408u : 0u));
	return crc;
}

uint16_t dstar_dprs_crc(const uint8_t *bytes, unsigned len)
{
	uint16_t crc = 0xFFFF;
	for (unsigned i = 0; i < len; i++)
		crc = crc_step(crc, bytes[i]);
	return (uint16_t)~crc;
}

// ── Our line ──
static char *put_num(char *p, uint32_t v, unsigned digits)
{
	for (unsigned i = digits; i != 0; i--) {
		p[i - 1] = (char)('0' + v % 10u);
		v /= 10u;
	}
	return p + digits;
}

// Degrees and minutes to a hundredth, as APRS writes them: "ddmm.hhN", "dddmm.hhE"
static char *put_coord(char *p, int32_t v, unsigned deg_digits, uint32_t max_deg, char pos, char neg)
{
	uint32_t a = v < 0 ? 0u - (uint32_t)v : (uint32_t)v;
	uint32_t t = a / 10000000u * 6000u + (a % 10000000u * 6u + 5000u) / 10000u;	// hundredths of a minute

	if (t > max_deg * 6000u)
		t = max_deg * 6000u;
	p = put_num(p, t / 6000u, deg_digits);
	p = put_num(p, t % 6000u / 100u, 2);
	*p++ = '.';
	p = put_num(p, t % 100u, 2);
	*p++ = v < 0 ? neg : pos;
	return p;
}

unsigned dstar_dprs_encode(char out[DSTAR_DPRS_LINE], const uint8_t my[8], const char *to, int32_t lat, int32_t lon,
	uint16_t speed_kmh, uint16_t course, int32_t alt_m)
{
	static const char hex[] = "0123456789ABCDEF";
	char *p = out + CRC_AT;
	unsigned n = 0;

	while (n < 7 && my[n] != ' ')
		n++;
	if (n == 0)
		return 0;
	memcpy(p, my, n);
	p += n;
	if (my[7] != ' ') {
		if (n < 7)
			*p++ = '-';
		*p++ = (char)my[7];
	}
	*p++ = '>';
	for (unsigned i = 0; i < 6 && to[i] != '\0'; i++)
		*p++ = to[i];
	memcpy(p, ",DSTAR*:!", 9);
	p += 9;
	p = put_coord(p, lat, 2, 90, 'N', 'S');
	*p++ = '/';
	p = put_coord(p, lon, 3, 180, 'E', 'W');
	*p++ = '[';
	if (speed_kmh != DSTAR_DPRS_NONE && course != DSTAR_DPRS_NONE) {
		uint32_t knots = ((uint32_t)speed_kmh * 250u + 231u) / 463u;

		// (a course of 000 says "unknown": north is 360)
		p = put_num(p, course % 360u == 0 ? 360u : course % 360u, 3);
		*p++ = '/';
		p = put_num(p, knots > 999u ? 999u : knots, 3);
	}
	if (alt_m != DSTAR_DPRS_NO_ALT) {
		int64_t feet = (int64_t)alt_m * 328084 / 100000;

		memcpy(p, "/A=", 3);
		p += 3;
		if (feet < 0) {
			*p++ = '-';
			p = put_num(p, feet < -99999 ? 99999u : (uint32_t)-feet, 5);
		} else {
			p = put_num(p, feet > 999999 ? 999999u : (uint32_t)feet, 6);
		}
	}
	*p++ = '\r';
	unsigned len = (unsigned)(p - out);
	uint16_t crc = dstar_dprs_crc((const uint8_t *)out + CRC_AT, len - CRC_AT);
	memcpy(out, "$$CRC", 5);
	for (unsigned i = 0; i < 4; i++)
		out[5 + i] = hex[(crc >> (12u - 4u * i)) & 15u];
	out[9] = ',';
	return len;
}

// ── Lines received ──
void dstar_dprs_reset(dstar_dprs_t *d)
{
	memset(d, 0, sizeof(*d));
	d->crc = 0xFFFF;
}

static int hex_digit(uint8_t ch)
{
	if (ch >= '0' && ch <= '9')
		return ch - '0';
	if (ch >= 'A' && ch <= 'F')
		return ch - 'A' + 10;
	if (ch >= 'a' && ch <= 'f')
		return ch - 'a' + 10;
	return -1;
}

// Degrees and minutes ("ddmm.hh", "dddmm.mmmm": two digits of minutes before the point, the degrees before them)
// with its hemisphere letter, to 1e-7 degree. A space counts as 0: APRS blanks the digits a station does not give
static bool coord(const char *s, unsigned len, char hemi, uint32_t max_deg, char pos, char neg, int32_t *out)
{
	unsigned whole = 0;
	uint32_t deg = 0, min_e4 = 0;

	while (whole < len && s[whole] != '.')
		whole++;
	if (whole < 3 || whole > 5 || (hemi != pos && hemi != neg))
		return false;
	for (unsigned i = 0; i < len && i < whole + 5u; i++) {
		uint32_t v;

		if (i == whole)
			continue;
		if (s[i] == ' ')
			v = 0;
		else if (s[i] >= '0' && s[i] <= '9')
			v = (uint32_t)(s[i] - '0');
		else
			return false;
		if (i + 2u < whole)
			deg = deg * 10u + v;
		else
			min_e4 = min_e4 * 10u + v;
	}
	for (unsigned i = len; i < whole + 5u; i++)	// fewer than four decimals
		if (i != whole)
			min_e4 *= 10u;
	if (min_e4 >= 600000u || deg > max_deg || (deg == max_deg && min_e4 != 0))
		return false;
	int32_t v = (int32_t)(deg * 10000000u + (min_e4 * 50u + 1u) / 3u);
	*out = hemi == neg ? -v : v;
	return true;
}

// A number as NMEA writes it ("22.4", "545", "-12.5"), in tenths, rounded down. False: an empty field or no number
static bool tenths(const char *s, unsigned len, int32_t *out)
{
	bool neg = len != 0 && s[0] == '-';
	unsigned i = neg ? 1 : 0, digits = 0;
	int32_t v = 0;

	for (; i < len && s[i] >= '0' && s[i] <= '9' && digits < 7; i++, digits++)
		v = v * 10 + (s[i] - '0');
	if (digits == 0 || (i < len && s[i] != '.'))
		return false;
	v *= 10;
	if (i + 1u < len && s[i + 1] >= '0' && s[i + 1] <= '9')
		v += s[i + 1] - '0';
	*out = neg ? -v : v;
	return true;
}

// n decimal digits. False: something else among them
static bool digits(const char *s, unsigned n, uint32_t *out)
{
	uint32_t v = 0;

	for (unsigned i = 0; i < n; i++) {
		if (s[i] < '0' || s[i] > '9')
			return false;
		v = v * 10u + (uint32_t)(s[i] - '0');
	}
	*out = v;
	return true;
}

static uint16_t knots10_to_kmh(uint32_t knots10)
{
	uint32_t kmh = (knots10 * 1852u + 5000u) / 10000u;
	return (uint16_t)(kmh > 0xFFFEu ? 0xFFFEu : kmh);
}

// A course as it is written, 1 to 360 with 360 for north and 0 for "not known", to 0 to 359
static uint16_t course_of(uint32_t deg)
{
	return (uint16_t)(deg == 0 || deg > 360u ? DSTAR_DPRS_NONE : deg % 360u);
}

// "$$CRCxxxx,CALL>TO,PATH:" and an APRS position report: "!" or "=" and the position, "/" or "@" with seven
// characters of time before it
static bool dprs_line(const dstar_dprs_t *d, unsigned kept, dstar_dprs_pos_t *out)
{
	const char *l = d->line;
	uint16_t want = 0;
	unsigned gt, at;

	if (d->line[9] != ',')
		return false;
	for (unsigned i = 5; i < 9; i++) {
		int h = hex_digit((uint8_t)l[i]);
		if (h < 0)
			return false;
		want = (uint16_t)(want << 4 | (unsigned)h);
	}
	if (want != (uint16_t)~d->crc)
		return false;
	for (gt = CRC_AT; gt < kept && l[gt] != '>'; gt++)
		;
	if (gt == CRC_AT || gt - CRC_AT > DSTAR_DPRS_CALL)
		return false;
	for (at = gt; at < kept && l[at] != ':'; at++)
		;
	at++;
	if (at >= kept)
		return false;
	if (l[at] == '!' || l[at] == '=')
		at += 1;
	else if (l[at] == '/' || l[at] == '@')
		at += 8;
	else
		return false;
	if (at + 19u > kept || !coord(l + at, 7, l[at + 7], 90, 'N', 'S', &out->lat) ||
	    !coord(l + at + 9, 8, l[at + 17], 180, 'E', 'W', &out->lon))
		return false;
	memset(out->call, 0, sizeof(out->call));
	memcpy(out->call, l + CRC_AT, gt - CRC_AT);
	// Behind the symbol: "ccc/sss", course and speed in knots (blanks or dots where a station has none)
	uint32_t deg, knots;
	at += 19u;
	if (at + 7u <= kept && l[at + 3] == '/' && digits(l + at, 3, &deg) && digits(l + at + 4, 3, &knots)) {
		out->course = course_of(deg);
		out->speed_kmh = knots10_to_kmh(knots * 10u);
	}
	// In the comment: "/A=aaaaaa", feet; below sea level "/A=-aaaaa"
	for (; at + 9u <= kept; at++) {
		uint32_t feet;
		bool neg = l[at + 3] == '-';

		if (memcmp(l + at, "/A=", 3) != 0 || !digits(l + at + 3 + neg, neg ? 5 : 6, &feet))
			continue;
		out->alt_m = (int32_t)((feet * 3048u + 5000u) / 10000u);
		if (neg)
			out->alt_m = -out->alt_m;
		break;
	}
	return true;
}

// Field n of a sentence, counting its name as 0. NULL unless all of it was kept
static const char *field(const char *l, unsigned kept, unsigned n, unsigned *len)
{
	unsigned at = 0, end;

	for (; n != 0; n--) {
		while (at < kept && l[at] != ',')
			at++;
		at++;
	}
	for (end = at; end < kept && l[end] != ','; end++)
		;
	if (end >= kept)
		return NULL;
	*len = end - at;
	return l + at;
}

// $xxRMC with status A, $xxGGA with a fix quality other than 0
static bool nmea_line(const dstar_dprs_t *d, unsigned kept, dstar_dprs_pos_t *out)
{
	const char *l = d->line, *f[5];
	unsigned n[5], first;

	if (kept < 7 || l[0] != '$' || l[6] != ',' || d->star != 3 || d->check != d->sum)
		return false;
	if (memcmp(l + 3, "RMC", 3) == 0)
		first = 2;
	else if (memcmp(l + 3, "GGA", 3) == 0)
		first = 1;
	else
		return false;
	// RMC: status, latitude, N/S, longitude, E/W. GGA: time, latitude, N/S, longitude, E/W, quality
	for (unsigned i = 0; i < 5; i++) {
		f[i] = field(l, kept, first + i, &n[i]);
		if (f[i] == NULL)
			return false;
	}
	if (first == 2) {
		if (n[0] != 1 || f[0][0] != 'A')
			return false;
	} else {
		unsigned qn;
		const char *q = field(l, kept, 6, &qn);

		if (q == NULL || qn != 1 || q[0] < '1' || q[0] > '9')
			return false;
	}
	for (unsigned i = 0; i < 4; i++) {
		f[i] = f[i + 1];
		n[i] = n[i + 1];
	}
	if (n[1] != 1 || n[3] != 1 || !coord(f[0], n[0], f[1][0], 90, 'N', 'S', &out->lat) ||
	    !coord(f[2], n[2], f[3][0], 180, 'E', 'W', &out->lon))
		return false;
	out->call[0] = '\0';
	// RMC: the speed in knots and the course behind the position. GGA: the altitude in meters, three fields behind
	// its quality. A field that is empty or was not kept leaves its value unknown
	int32_t v;
	unsigned vn;
	const char *q;
	if (first == 2) {
		if ((q = field(l, kept, 7, &vn)) != NULL && tenths(q, vn, &v) && v >= 0)
			out->speed_kmh = knots10_to_kmh(v > 99990 ? 99990u : (uint32_t)v);
		if ((q = field(l, kept, 8, &vn)) != NULL && tenths(q, vn, &v) && v >= 0 && v < 3600)
			out->course = (uint16_t)(v / 10);
	} else if ((q = field(l, kept, 9, &vn)) != NULL && tenths(q, vn, &v)) {
		out->alt_m = (v >= 0 ? v + 5 : v - 5) / 10;
	}
	return true;
}

bool dstar_dprs_byte(dstar_dprs_t *d, uint8_t ch, dstar_dprs_pos_t *out)
{
	if (ch == '\r' || ch == '\n') {
		unsigned kept = d->len < DSTAR_DPRS_KEEP ? d->len : DSTAR_DPRS_KEEP;
		bool got = false;

		out->speed_kmh = out->course = DSTAR_DPRS_NONE;
		out->alt_m = DSTAR_DPRS_NO_ALT;

		if (kept > CRC_AT && memcmp(d->line, "$$CRC", 5) == 0) {
			d->crc = crc_step(d->crc, ch);		// (the line's end is under the CRC)
			got = ch == '\r' && dprs_line(d, kept, out);
		} else {
			got = nmea_line(d, kept, out);
		}
		dstar_dprs_reset(d);
		return got;
	}
	if (d->len < DSTAR_DPRS_KEEP)
		d->line[d->len] = (char)ch;
	if (d->len >= CRC_AT)
		d->crc = crc_step(d->crc, ch);
	if (d->star != 0) {
		int h = hex_digit(ch);

		if (d->star <= 2 && h >= 0) {
			d->check = (uint8_t)(d->check << 4 | (unsigned)h);
			d->star++;
		} else {
			d->star = 4;	// not two hex digits and the end
		}
	} else if (ch == '*') {
		d->star = 1;
	} else if (d->len != 0) {
		d->sum ^= ch;
	}
	if (d->len != 255)
		d->len++;
	return false;
}

bool dstar_dprs_from(const char *call, const uint8_t my[8])
{
	unsigned n = 0, b = 0;

	while (n < 8 && my[n] != ' ')
		n++;
	if (n == 0)
		return memcmp(my, "        ", 8) == 0;
	while (call[b] != '\0' && call[b] != '-')
		b++;
	// (a call sign of seven with an ID is eight characters in the header and may come with another ID here)
	return b <= 8 && memcmp(call, my, b) == 0 && (b == n || (b == 7 && n == 8));
}
