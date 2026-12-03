// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (c) 2026 Jeff Gustafson
// The one zlib routine the UI simulator uses (sim/ui_sim.c: storage_crc32), for its WebAssembly build, which has no
// zlib: rt.c has it. The same CRC-32 as zlib's (reflected 0xEDB88320, the running value in and out)
#ifndef UI_WEB_ZLIB_H
#define UI_WEB_ZLIB_H
unsigned long crc32(unsigned long crc, const unsigned char *buf, unsigned int len);
#endif
