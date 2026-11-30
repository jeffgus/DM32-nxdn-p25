// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (c) 2026 Jeff Gustafson
// A station's position in a D-STAR voice stream's slow data (JARL, "Digitalization Technology Standard for Amateur
// Radio, D-STAR", version 6.0a, chapter 6). It travels as "simple data": blocks of type 0x31 to 0x35 (dv_slow.h),
// whose bytes in order are lines of text. Two forms are in the standard:
//
//   D-PRS (6.8)   $$CRCxxxx,CALL>APxyyy,DSTAR*:!ddmm.hhN/dddmm.hhEs...<CR>
//                 An APRS position report behind a 16-bit CRC: four hex digits, of everything from the first
//                 character of the call sign through the <CR>. The CRC is the header's (Ap2: 0x8408, started at
//                 0xFFFF, inverted); the range it covers and a line to check against are in P. Loveall AE5PL,
//                 "APRS and D-STAR = D-PRS", TAPR/ARRL DCC 2007. The report may carry a time ("/hhmmssh", "@ddhhmmz")
//                 before the latitude, and behind the symbol "ccc/sss" (course in degrees, 360 for north; speed
//                 in knots) and anywhere in the comment "/A=aaaaaa" (altitude in feet)
//   NMEA (6.7)    $GPRMC,...*hh<CR><LF>, $GPGGA,...*hh<CR><LF>, then a line with the call sign and a message. The
//                 sentences are a GPS receiver's, each with its own XOR check
//
// The slow data has no error correction, so a line counts only when its check holds. A line is read as it arrives:
// its first DSTAR_DPRS_KEEP characters are kept, which is where the position, the course, the speed and the altitude
// are, and the checks run over all of it.
//
// Integer arithmetic only, no allocation, no libc beyond memset and memcmp.
#ifndef DSTAR_DV_DPRS_H
#define DSTAR_DV_DPRS_H

#include <stdbool.h>
#include <stdint.h>

#define DSTAR_DPRS_KEEP		80	// characters of a line kept
#define DSTAR_DPRS_LINE		72	// the longest line dstar_dprs_encode makes, its <CR> included
#define DSTAR_DPRS_CALL		9	// a station as a D-PRS line names it: a call sign and "-" and an ID
#define DSTAR_DPRS_NONE		0xFFFFu	// speed or course unknown
#define DSTAR_DPRS_NO_ALT	INT32_MIN

// The CRC of a D-PRS line: over len bytes, from the call sign's first character through the <CR>
uint16_t dstar_dprs_crc(const uint8_t *bytes, unsigned len);

// Our line. my: the header's MY call sign, eight characters padded with spaces (an ID in the eighth is added as
// Icom's radios add it: "-A", or with no hyphen behind a call sign of seven). to: the APRS destination, six
// characters at most. lat, lon: 1e-7 degree, north and east positive; sent to a hundredth of a minute. speed_kmh,
// course: DSTAR_DPRS_NONE when unknown (both are left out then). alt_m: DSTAR_DPRS_NO_ALT when unknown. The symbol
// is a person (primary table, "["). Returns the length, the <CR> included; 0 when my is empty
unsigned dstar_dprs_encode(char out[DSTAR_DPRS_LINE], const uint8_t my[8], const char *to, int32_t lat, int32_t lon,
	uint16_t speed_kmh, uint16_t course, int32_t alt_m);

typedef struct {
	char line[DSTAR_DPRS_KEEP];
	uint8_t len;		// characters of the line so far, 255: that many or more
	uint8_t sum;		// NMEA: the XOR of what is between "$" and "*"
	uint8_t star;		// NMEA: characters since the "*", 0: not seen
	uint8_t check;		// NMEA: the two hex digits behind the "*"
	uint16_t crc;		// D-PRS: the register, over what is behind "$$CRCxxxx,"
} dstar_dprs_t;

typedef struct {
	int32_t lat, lon;	// 1e-7 degree
	// What else the line says, DSTAR_DPRS_NONE and DSTAR_DPRS_NO_ALT where it does not: a D-PRS line its course
	// (0 to 359), speed and altitude; $xxRMC its speed and course; $xxGGA its altitude
	uint16_t speed_kmh, course;
	int32_t alt_m;
	char call[DSTAR_DPRS_CALL + 1];	// the station a D-PRS line names; empty for NMEA, which names none
} dstar_dprs_pos_t;

void dstar_dprs_reset(dstar_dprs_t *d);
// One byte of simple data, in order. True when it ends a line whose check holds and which says where its station
// is: a D-PRS line with a position report, or a $xxRMC or $xxGGA sentence with a fix
bool dstar_dprs_byte(dstar_dprs_t *d, uint8_t ch, dstar_dprs_pos_t *out);
// Whether a D-PRS line's station is the one whose header says my (eight characters): the same call sign, with the
// header's ID, another ("-7") or none. A header that was missed (my all spaces) matches every station
bool dstar_dprs_from(const char *call, const uint8_t my[8]);

#endif
