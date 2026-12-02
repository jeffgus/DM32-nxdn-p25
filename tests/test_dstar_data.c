// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (c) 2026 lyra XE1POC
// Copyright (c) 2026 Jeff Gustafson
#include "dv_data.h"
#include "dv_frame.h"

#include <assert.h>
#include <stdio.h>
#include <string.h>

static dstar_position_result_t parse(const char *line, const char *source, int32_t *lat, int32_t *lon)
{
	return dstar_position_parse((const uint8_t *)line, strlen(line), source, lat, lon);
}

static void test_gpsa(void)
{
	// Fixed wire fixture from the independently checked TX GPS-A regression.
	static const char packet[] = "$$CRC7A44,XE1POC>APRS,DSTAR*:!1929.00N/09852.00W[\r";
	int32_t lat = 1, lon = 2;
	assert(parse(packet, "XE1POC", &lat, &lon) == DSTAR_POSITION_FIX);
	assert(lat == 194833333 && lon == -988666666);
	assert(parse(packet, "N0CALL", &lat, &lon) == DSTAR_POSITION_NONE);
	assert(parse(packet, "", &lat, &lon) == DSTAR_POSITION_NONE);
	assert(parse(packet, "????????", &lat, &lon) == DSTAR_POSITION_NONE);

	char bad[sizeof packet];
	memcpy(bad, packet, sizeof bad);
	bad[8] = '5';
	assert(parse(bad, "XE1POC", &lat, &lon) == DSTAR_POSITION_NONE);
	for (size_t n = 0; n < sizeof packet - 1u; n++)
		assert(dstar_position_parse((const uint8_t *)packet, n, "XE1POC", &lat, &lon) == DSTAR_POSITION_NONE);
	uint8_t wire[DSTAR_DPRS_BYTES];
	unsigned length = dstar_dprs_packet(wire, (const uint8_t *)"N0CALL  ", "!0000.00N/00000.00E[");
	assert(dstar_position_parse(wire, length, "N0CALL", &lat, &lon) == DSTAR_POSITION_FIX && lat == 0 && lon == 0);
	length = dstar_dprs_packet(wire, (const uint8_t *)"N0CALL  ", "!9160.00N/18100.00E[");
	lat = 123; lon = 456;
	assert(dstar_position_parse(wire, length, "N0CALL", &lat, &lon) == DSTAR_POSITION_NONE && lat == 123 && lon == 456);
	length = dstar_dprs_packet(wire, (const uint8_t *)"N0CALL-7", "!0000.00N/00000.00E[");
	assert(dstar_position_parse(wire, length, "N0CALL", &lat, &lon) == DSTAR_POSITION_FIX);
	assert(dstar_position_parse(wire, length, "N0CAL", &lat, &lon) == DSTAR_POSITION_NONE);
	length = dstar_dprs_packet(wire, (const uint8_t *)"N0CALL-X", "!0000.00N/00000.00E[");
	assert(dstar_position_parse(wire, length, "N0CALL X", &lat, &lon) == DSTAR_POSITION_FIX);
	// APRS101 chapter 9's compressed example, enclosed in a GPS-A report.
	length = dstar_dprs_packet(wire, (const uint8_t *)"N0CALL  ", "=/5L!!<*e7>7P[");
	assert(dstar_position_parse(wire, length, "N0CALL", &lat, &lon) == DSTAR_POSITION_FIX);
	assert(lat == 495000000 && lon == -727500039);
	length = dstar_dprs_packet(wire, (const uint8_t *)"N0CALL  ", "=/5L$!<*e7>7P[");
	assert(dstar_position_parse(wire, length, "N0CALL", &lat, &lon) == DSTAR_POSITION_FIX);
	length = dstar_dprs_packet(wire, (const uint8_t *)"N0CALL  ", "!1929.00N/09852.00W[$");
	assert(dstar_position_parse(wire, length, "N0CALL", &lat, &lon) == DSTAR_POSITION_FIX);
	uint8_t joined[2 * DSTAR_DPRS_BYTES];
	memcpy(joined, wire, 12);
	memcpy(joined + 12, wire, length);
	assert(dstar_position_parse(joined, length + 12u, "N0CALL", &lat, &lon) == DSTAR_POSITION_NONE);
	length = dstar_dprs_packet(wire, (const uint8_t *)"N0CALL  ", "@011225z1929.00N/09852.00W[");
	assert(dstar_position_parse(wire, length, "N0CALL", &lat, &lon) == DSTAR_POSITION_FIX);
	assert(lat == 194833333 && lon == -988666666);
}

static void test_nmea(void)
{
	static const char rmc[] = "$GPRMC,123519,A,4807.038,N,01131.000,E,022.4,084.4,230394,003.1,W*6A\r";
	int32_t lat = 1, lon = 2;
	assert(parse(rmc, "N0CALL", &lat, &lon) == DSTAR_POSITION_FIX);
	assert(lat == 481173000 && lon == 115166666);
	assert(parse(rmc, "", &lat, &lon) == DSTAR_POSITION_NONE);
	assert(parse("$GPRMC,123519,V,,,,,,,230394,,,N*51\r", "N0CALL", &lat, &lon) == DSTAR_POSITION_NO_FIX);
	assert(parse("$GPGGA,123519,,,,,0,00,99.9,,,,,,*7C\r", "N0CALL", &lat, &lon) == DSTAR_POSITION_NO_FIX);
	assert(parse("$GPRMC,123519,X,,,,,,,230394,,,N*5F\r", "N0CALL", &lat, &lon) == DSTAR_POSITION_NONE);
	assert(parse("$GPGGA,123519,,,,,,00,99.9,,,,,,*4C\r", "N0CALL", &lat, &lon) == DSTAR_POSITION_NONE);
	assert(parse("$GPGGA,123519,0000.000,N,00000.000,E,1,08,0.9,0.0,M,0.0,M,,*7E\r", "N0CALL", &lat, &lon) == DSTAR_POSITION_FIX);
	assert(lat == 0 && lon == 0);
	char bad[sizeof rmc];
	memcpy(bad, rmc, sizeof bad);
	bad[sizeof bad - 3u] = 'B';
	assert(parse(bad, "N0CALL", &lat, &lon) == DSTAR_POSITION_NONE);
	assert(parse("$GPRMC,123519,A,4807.038,N,01131.000,E", "N0CALL", &lat, &lon) == DSTAR_POSITION_NONE);
	assert(parse("$GPRMC,,,,*00\r", "N0CALL", &lat, &lon) == DSTAR_POSITION_NONE);
}

// A GPS-A line of N0CALL with the report pos, parsed with what else it says
// (built here: dstar_dprs_packet takes reports of our own length only)
static dstar_position_result_t motion(const char *pos, dstar_position_extra_t *x)
{
	char line[160];
	int n = snprintf(line, sizeof line, "$$CRC0000,N0CALL>API510,DSTAR*:%s\r", pos);
	char crc[5];
	snprintf(crc, sizeof crc, "%04X", dstar_fcs((const uint8_t *)line + 10, (unsigned)n - 10u));
	memcpy(line + 5, crc, 4);
	int32_t lat, lon;
	return dstar_position_parse_extra((const uint8_t *)line, (size_t)n, "N0CALL", &lat, &lon, x);
}

// An NMEA sentence (between "$" and "*") with its check, parsed with what else it says
static dstar_position_result_t sentence(const char *body, dstar_position_extra_t *x)
{
	char line[128];
	uint8_t sum = 0;
	for (const char *p = body; *p; p++)
		sum ^= (uint8_t)*p;
	int n = snprintf(line, sizeof line, "$%s*%02X\r", body, sum);
	int32_t lat, lon;
	return dstar_position_parse_extra((const uint8_t *)line, (size_t)n, "N0CALL", &lat, &lon, x);
}

// What a line says besides the position, for the call line: course, speed and altitude, and the forms that say none
static void test_motion(void)
{
	dstar_position_extra_t x;
	// The standard's example (JARL 6.8.1): course 275, 18 knots (33 km/h), no altitude
	assert(motion("/012345z3545.00N/13536.00E>275/018/TEST MESSAGE", &x) == DSTAR_POSITION_FIX);
	assert(x.course == 275 && x.speed_kmh == 33 && x.alt_m == DSTAR_ALT_NONE && !x.nmea);
	// 220 degrees, 1 knot (2 km/h), 518 feet (158 m)
	assert(motion("!3104.33N/09723.58W>220/001 IC-91AD/A=000518", &x) == DSTAR_POSITION_FIX);
	assert(x.course == 220 && x.speed_kmh == 2 && x.alt_m == 158);
	// None of them
	assert(motion("!3302.39N/09644.66W>/", &x) == DSTAR_POSITION_FIX);
	assert(x.course == DSTAR_MOTION_NONE && x.speed_kmh == DSTAR_MOTION_NONE && x.alt_m == DSTAR_ALT_NONE);
	// Altitude alone; course 360 is north; course 000 is not known while its speed is
	assert(motion("!4807.04N/01131.00E[/A=001702", &x) == DSTAR_POSITION_FIX);
	assert(x.course == DSTAR_MOTION_NONE && x.speed_kmh == DSTAR_MOTION_NONE && x.alt_m == 519);
	assert(motion("!4807.04N/01131.00E[360/100hi /A=-00131", &x) == DSTAR_POSITION_FIX);
	assert(x.course == 0 && x.speed_kmh == 185 && x.alt_m == -40);
	assert(motion("!4807.04N/01131.00E[000/000/A=000000", &x) == DSTAR_POSITION_FIX);
	assert(x.course == DSTAR_MOTION_NONE && x.speed_kmh == 0 && x.alt_m == 0);
	// The parse without extra still works
	int32_t lat, lon;
	uint8_t wire[DSTAR_DPRS_BYTES];
	unsigned length = dstar_dprs_packet(wire, (const uint8_t *)"N0CALL  ", "!4807.04N/01131.00E[090/019");
	assert(dstar_position_parse_extra(wire, length, "N0CALL", &lat, &lon, NULL) == DSTAR_POSITION_FIX);
	assert(motion("!4807.04N/01131.00E[090/019/A=001703", &x) == DSTAR_POSITION_FIX);
	assert(x.course == 90 && x.speed_kmh == 35 && x.alt_m == 519);

	// NMEA: RMC has the speed in knots and the course, GGA the altitude in meters; each leaves the other's unknown
	assert(sentence("GPRMC,123519,A,4807.038,N,01131.000,E,022.4,084.4,230394,003.1,W", &x) == DSTAR_POSITION_FIX);
	assert(x.speed_kmh == 41 && x.course == 84 && x.alt_m == DSTAR_ALT_NONE && x.nmea);
	assert(sentence("GPGGA,123519,4807.038,N,01131.000,E,1,08,0.9,545.4,M,46.9,M,,", &x) == DSTAR_POSITION_FIX);
	assert(x.speed_kmh == DSTAR_MOTION_NONE && x.course == DSTAR_MOTION_NONE && x.alt_m == 545 && x.nmea);
	assert(sentence("GNGGA,123519.00,4807.03800,N,01131.00000,E,1,08,0.9,-12.6,M,46.9,M,,", &x) == DSTAR_POSITION_FIX);
	assert(x.alt_m == -12 || x.alt_m == -13);
	assert(sentence("GPRMC,123519,A,4807.038,N,01131.000,E,0.0,,230394,,", &x) == DSTAR_POSITION_FIX);
	assert(x.speed_kmh == 0 && x.course == DSTAR_MOTION_NONE);
	assert(sentence("GPRMC,123519,A,4807.038,N,01131.000,E,,,230394,,", &x) == DSTAR_POSITION_FIX);
	assert(x.speed_kmh == DSTAR_MOTION_NONE && x.course == DSTAR_MOTION_NONE);
	assert(sentence("GPGGA,123519,4807.038,N,01131.000,E,1,08,0.9,,M,,M,,", &x) == DSTAR_POSITION_FIX);
	assert(x.alt_m == DSTAR_ALT_NONE);
	// Ours: all the fix says goes in the line, and reads back
	char report[48];
	size_t n = dstar_dprs_report(report, sizeof report, 482300000, 116750000, 36, 90, 519);
	assert(n && strcmp(report, "!4813.80N/01140.50E[090/019/A=001703") == 0);
	length = dstar_dprs_packet(wire, (const uint8_t *)"N0CALL-7", report);
	assert(length && dstar_position_parse_extra(wire, length, "N0CALL", &lat, &lon, &x) == DSTAR_POSITION_FIX);
	assert(lat == 482300000 && lon == 116750000 && x.speed_kmh == 35 && x.course == 90 && x.alt_m == 519);
	// North is 360 in APRS; without a speed there is no course either; no altitude, none sent
	n = dstar_dprs_report(report, sizeof report, 482300000, 116750000, 72, 0, DSTAR_ALT_NONE);
	assert(n && strcmp(report, "!4813.80N/01140.50E[360/039") == 0);
	n = dstar_dprs_report(report, sizeof report, 482300000, 116750000, DSTAR_MOTION_NONE, 90, DSTAR_ALT_NONE);
	assert(n && strcmp(report, "!4813.80N/01140.50E[") == 0);
	// South and west, and below sea level
	n = dstar_dprs_report(report, sizeof report, -338566667, -1512091667, DSTAR_MOTION_NONE, DSTAR_MOTION_NONE, -40);
	length = dstar_dprs_packet(wire, (const uint8_t *)"N0CALL  ", report);
	assert(n && length && dstar_position_parse_extra(wire, length, "N0CALL", &lat, &lon, &x) == DSTAR_POSITION_FIX);
	assert(lat < -338500000 && lon < -1512000000 && x.alt_m == -40);
}

int main(void)
{
	test_gpsa();
	test_nmea();
	test_motion();
	puts("D-STAR GPS-A/NMEA metadata tests passed");
	return 0;
}
