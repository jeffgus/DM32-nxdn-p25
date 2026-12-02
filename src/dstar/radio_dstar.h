// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (c) 2026 lyra XE1POC
#ifndef RADIO_DSTAR_H
#define RADIO_DSTAR_H

#include "config.h"
#include "hal_audio.h"
#include "codeplug/codeplug.h"
#include "radio/radio_air.h"
#include "dv_frame.h"

typedef struct {
	char source[9], destination[9], message[DSTAR_MESSAGE_CHARS + 1];
	bool rx, played;
} radio_dstar_view_t;

typedef struct {
	char source[9], message[DSTAR_MESSAGE_CHARS + 1];
	int32_t lat_e7, lon_e7;
	uint32_t message_ms, position_ms;
	bool has_message, has_position;
} radio_dstar_received_t;

// The latest caller that supplied checked metadata, retained in RAM across call
// end and mode changes. Ages are separate; a new source never inherits fields.
// False before any metadata, or if a concurrent update prevents a stable copy.
bool radio_dstar_received(radio_dstar_received_t *out);

void radio_dstar_init(const hal_audio_t *audio);
bool radio_dstar_fits(void);
bool radio_dstar_running(void);
bool radio_dstar_streaming(void);
void radio_dstar_begin(void);
bool radio_dstar_set_tx_route(const channel_t *channel, uint16_t number);
// The route for a repeater being tried (no stored channel: the repeater list's Try): rpt1, the repeater with its
// module, and rpt2, its gateway, 8 characters each, to CQCQCQ; both blank (or NUL): direct. False: not running
bool radio_dstar_set_tx_repeater(const char rpt1[8], const char rpt2[8]);
void radio_dstar_end(void);
bool radio_dstar_poll(radio_dstar_view_t *view);
// The last 20-character message received in a call's slow data (dv_stream.h), trailing spaces off; out has room for
// 21. Returns a count that moves with each whole message, 0: none since the channel was selected. Any task
uint8_t radio_dstar_text(char out[21]);
// Radio task: a command to the gateway. ur: the eight characters sent as the destination ("REF001CL", "       U") in
// place of the channel's, with silence for voice, until it is called with NULL
void radio_dstar_cmd(const char *ur);
#if CONFIG_DSTAR_GPS
// Radio task, before a transmission is prepared: our position for it (Settings > Location > Send in calls, as on
// every mode), or none (have false). lat, lon: 1e-7 degree; speed_kmh, course: 0xFFFF unknown; alt_m: INT32_MIN
// unknown. It goes out as a D-PRS line with all of them that are known
void radio_dstar_tx_position(bool have, int32_t lat, int32_t lon, uint16_t speed_kmh, uint16_t course, int32_t alt_m);
// Radio task: where the caller heard now or last is, when its slow data said (dv_data.h: a GPS-A line of its own
// call sign, or NMEA sentences), and with it its speed in km/h, course in degrees (0 to 359) and altitude in meters where it said
// those too (0xFFFF, 0xFFFF, INT32_MIN where not). False: it has not said, or nothing was heard
bool radio_dstar_heard(int32_t *lat, int32_t *lon, uint16_t *speed_kmh, uint16_t *course, int32_t *alt_m);
#endif
extern const radio_air_ops_t radio_dstar_air;

#endif
