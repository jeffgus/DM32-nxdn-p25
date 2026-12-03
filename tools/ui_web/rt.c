// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (c) 2026 Jeff Gustafson
// The one compiler support routine the C library needs that the system has no WebAssembly build of: the product of
// two 128-bit numbers (strtol and its kin use it). Built from 32-bit pieces, so that it does not call itself.
#include <stdint.h>

typedef unsigned __int128 u128;

u128 __multi3(u128 a, u128 b)
{
	uint64_t al = (uint64_t)a, ah = (uint64_t)(a >> 64), bl = (uint64_t)b, bh = (uint64_t)(b >> 64);
	uint64_t a0 = al & 0xFFFFFFFFu, a1 = al >> 32, b0 = bl & 0xFFFFFFFFu, b1 = bl >> 32;
	uint64_t p00 = a0 * b0, p01 = a0 * b1, p10 = a1 * b0, p11 = a1 * b1;
	uint64_t mid = (p00 >> 32) + (p01 & 0xFFFFFFFFu) + (p10 & 0xFFFFFFFFu);
	uint64_t lo = (p00 & 0xFFFFFFFFu) | (mid << 32);
	uint64_t hi = p11 + (p01 >> 32) + (p10 >> 32) + (mid >> 32) + al * bh + ah * bl;
	return ((u128)hi << 64) | lo;
}

// zlib's crc32 (include/zlib.h), bit by bit: the simulator checks a few small records with it
unsigned long crc32(unsigned long crc, const unsigned char *buf, unsigned int len)
{
	uint32_t c = ~(uint32_t)crc;
	if (buf == 0)
		return 0;
	while (len--) {
		c ^= *buf++;
		for (int k = 0; k < 8; k++)
			c = (c >> 1) ^ (0xEDB88320u & (0u - (c & 1u)));
	}
	return ~c;
}
