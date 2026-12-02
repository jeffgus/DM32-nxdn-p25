// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (c) 2026 lyra XE1POC
// Copyright (c) 2026 Jeff Gustafson
#ifndef DSTAR_DV_DATA_H
#define DSTAR_DV_DATA_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

typedef enum { DSTAR_POSITION_NONE, DSTAR_POSITION_FIX, DSTAR_POSITION_NO_FIX } dstar_position_result_t;

// A received MY callsign, trimmed and NUL-terminated in a nine-byte field.
bool dstar_source_valid(const char *source);
// A complete GPS-A or NMEA line. GPS-A must identify the header's source; NMEA
// relies on that header. Bad checksums, truncated fields and unsupported reports
// leave the outputs unchanged. NO_FIX is a checked NMEA loss-of-fix report.
dstar_position_result_t dstar_position_parse(const uint8_t *line, size_t length, const char *source,
	int32_t *lat_e7, int32_t *lon_e7);

// What else a line says about the station, for the call line: speed in km/h and
// course in degrees (0 to 359), DSTAR_MOTION_NONE where not said; altitude in meters, DSTAR_ALT_NONE where not said.
// A GPS-A line says all three at once (course and speed behind the symbol, "/A=" in the comment); $xxRMC says the
// speed and course and $xxGGA the altitude. nmea: the line was an NMEA sentence, which says a part only
#define DSTAR_MOTION_NONE	0xFFFFu
#define DSTAR_ALT_NONE		INT32_MIN
typedef struct {
	uint16_t speed_kmh, course;
	int32_t alt_m;
	bool nmea;
} dstar_position_extra_t;
// dstar_position_parse, and when it returns DSTAR_POSITION_FIX, extra filled (extra may be NULL)
dstar_position_result_t dstar_position_parse_extra(const uint8_t *line, size_t length, const char *source,
	int32_t *lat_e7, int32_t *lon_e7, dstar_position_extra_t *extra);
// Our report for a D-PRS line (dstar_dprs_packet), with all the position says: lat, lon in 1e-7 degree; course
// (0 to 359) and speed in km/h, DSTAR_MOTION_NONE when not known (both go, or neither); altitude in meters,
// DSTAR_ALT_NONE when not known. A person's symbol. Returns the length, 0 when it does not fit in max
size_t dstar_dprs_report(char *out, size_t max, int32_t lat_e7, int32_t lon_e7, uint16_t speed_kmh, uint16_t course,
	int32_t alt_m);

#endif
