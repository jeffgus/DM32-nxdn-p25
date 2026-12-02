// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (c) 2026 Jeff Gustafson
// The 20-character message in a D-STAR voice stream's slow data. Each voice frame carries three bytes of slow data.
// The frame after every 21st is the sync frame, whose three bytes are the sync pattern; the twenty frames between
// two sync frames are ten pairs, and a pair's six bytes, taken off the scrambler, are a block: a type byte and five
// bytes of payload. Type 0x40 to 0x43 is a quarter of the message: characters 5n to 5n+4 for type 0x40 + n. A
// gateway answers a link command with such a message ("LINKED TO REF001 C"), which is how a radio can show the
// link as the gateway states it. Type 0x31 to 0x35 is "simple data": that many bytes of a stream of text, which is
// where a station's position travels (dv_data.h). The firmware receives with dv_stream.h; what is here builds
// slow data for the Link screen's simulated gateway and for tests, and reads it back in tests
#ifndef DSTAR_DV_SLOW_H
#define DSTAR_DV_SLOW_H

#include <stdbool.h>
#include <stdint.h>
#include "dv_frame.h"

#define DSTAR_TEXT_CHARS 20

typedef struct {
	uint8_t block[6];
	uint8_t first;		// the frame the first half of block came with, 0: none in hand
	uint8_t have;		// bit n: quarter n is in text
	uint8_t data;		// bytes of simple data in the block the last frame completed (block[1] on), else 0
	char text[DSTAR_TEXT_CHARS];
} dstar_slow_t;

void dstar_slow_reset(dstar_slow_t *s);
// One voice frame's slow data, as received. index: the frames since the sync frame, 1 to 20. True when it completes
// a message: out is its 20 characters, anything that is not printable ASCII a space, and a terminating NUL
bool dstar_slow_frame(dstar_slow_t *s, const uint8_t slow[DSTAR_SLOW_DATA_BYTES], uint8_t index,
	char out[DSTAR_TEXT_CHARS + 1]);
// The simple data of the block the frame just given to dstar_slow_frame completed: its bytes, in out. 0: that frame
// completed no such block
unsigned dstar_slow_data(const dstar_slow_t *s, uint8_t out[5]);
// The other way, for a test or a sender: the slow data of frame index (1 to 20) of a superframe that carries text
// (20 characters, shorter ones padded with spaces), before the scrambler, as dstar_frame_encode takes it. Frames past
// the message's eight carry filler
void dstar_slow_text_frame(const char *text, uint8_t index, uint8_t slow[DSTAR_SLOW_DATA_BYTES]);
// The same for simple data: frame index (1 to 20) of the block that carries the n bytes at data (1 to 5). The
// sender gives both frames of a block the same bytes
void dstar_slow_data_frame(const uint8_t *data, unsigned n, uint8_t index, uint8_t slow[DSTAR_SLOW_DATA_BYTES]);

#endif
