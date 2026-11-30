// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (c) 2026 Jeff Gustafson
// The 20-character message of a D-STAR voice stream (dv_slow.h)
#include "dv_slow.h"

#include <string.h>

#define TYPE_TEXT 0x40u
#define TYPE_DATA 0x30u
#define FILLER 0x66u

static const uint8_t scramble[DSTAR_SLOW_DATA_BYTES] = { 0x70, 0x4F, 0x93 };

void dstar_slow_reset(dstar_slow_t *s)
{
	memset(s, 0, sizeof(*s));
}

bool dstar_slow_frame(dstar_slow_t *s, const uint8_t slow[DSTAR_SLOW_DATA_BYTES], uint8_t index,
	char out[DSTAR_TEXT_CHARS + 1])
{
	s->data = 0;
	if (index == 0 || index >= DSTAR_SUPERFRAME_FRAMES) {
		s->first = 0;
		return false;
	}
	if (index & 1u) {
		for (unsigned i = 0; i < DSTAR_SLOW_DATA_BYTES; i++)
			s->block[i] = slow[i] ^ scramble[i];
		s->first = index;
		return false;
	}
	if (s->first != index - 1u) {
		s->first = 0;	// its first half was lost
		return false;
	}
	s->first = 0;
	for (unsigned i = 0; i < DSTAR_SLOW_DATA_BYTES; i++)
		s->block[DSTAR_SLOW_DATA_BYTES + i] = slow[i] ^ scramble[i];
	unsigned n = s->block[0] & 0x0Fu;
	if ((s->block[0] & 0xF0u) == TYPE_DATA && n >= 1u && n <= 5u)
		s->data = (uint8_t)n;
	if ((s->block[0] & 0xF0u) != TYPE_TEXT || n > 3u)
		return false;
	for (unsigned i = 0; i < 5; i++) {
		uint8_t ch = s->block[1u + i];
		s->text[n * 5u + i] = ch >= ' ' && ch <= '~' ? (char)ch : ' ';
	}
	s->have |= (uint8_t)(1u << n);
	if (s->have != 0x0Fu)
		return false;
	s->have = 0;
	memcpy(out, s->text, DSTAR_TEXT_CHARS);
	out[DSTAR_TEXT_CHARS] = '\0';
	return true;
}

void dstar_slow_text_frame(const char *text, uint8_t index, uint8_t slow[DSTAR_SLOW_DATA_BYTES])
{
	uint8_t block[6] = { FILLER, FILLER, FILLER, FILLER, FILLER, FILLER };
	unsigned n = (index - 1u) / 2u;		// the block this frame is half of
	size_t len = strlen(text);

	if (index >= 1 && n < 4u) {
		block[0] = (uint8_t)(TYPE_TEXT | n);
		for (unsigned i = 0; i < 5; i++)
			block[1u + i] = n * 5u + i < len ? (uint8_t)text[n * 5u + i] : (uint8_t)' ';
	}
	memcpy(slow, block + ((index & 1u) ? 0 : DSTAR_SLOW_DATA_BYTES), DSTAR_SLOW_DATA_BYTES);
}

unsigned dstar_slow_data(const dstar_slow_t *s, uint8_t out[5])
{
	memcpy(out, s->block + 1, s->data);
	return s->data;
}

void dstar_slow_data_frame(const uint8_t *data, unsigned n, uint8_t index, uint8_t slow[DSTAR_SLOW_DATA_BYTES])
{
	uint8_t block[6] = { FILLER, FILLER, FILLER, FILLER, FILLER, FILLER };

	if (n > 5u)
		n = 5u;
	block[0] = (uint8_t)(TYPE_DATA | n);
	memcpy(block + 1, data, n);
	memcpy(slow, block + ((index & 1u) ? 0 : DSTAR_SLOW_DATA_BYTES), DSTAR_SLOW_DATA_BYTES);
}
