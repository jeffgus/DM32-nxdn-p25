// SPDX-License-Identifier: GPL-3.0-or-later
// Decode captured NXDN frames with MMDVMHost's NXDN decoder.
#include "NXDNDefines.h"
#include "NXDNFACCH1.h"
#include "NXDNLICH.h"
#include "NXDNLayer3.h"
#include "NXDNSACCH.h"

#include <array>
#include <cassert>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <iterator>
#include <vector>

static constexpr unsigned sync_symbols = 10;
static constexpr unsigned frame_symbols = 192;

static unsigned sync_at(const unsigned char* symbols)
{
	unsigned word = 0;
	for (unsigned i = 0; i < sync_symbols; i++)
		word = (word << 2) | symbols[i];
	return word;
}

static void pack_frame(const unsigned char* symbols, unsigned char* frame)
{
	for (unsigned i = 0; i < frame_symbols; i++)
		frame[i / 4] |= symbols[i] << (6 - 2 * (i % 4));
}

static void scramble(unsigned char* frame)
{
	// NXDN TS 1-A 4.6: reset PN9 at the LICH and invert the sign bit only.
	unsigned pn = 0x0E4;
	for (unsigned i = sync_symbols; i < frame_symbols; i++) {
		frame[i / 4] ^= (pn & 1u) << (7 - 2 * (i % 4));
		pn = (pn >> 1) | (((pn ^ (pn >> 4)) & 1u) << 8);
	}
}

int main(int argc, char** argv)
{
	assert(argc == 3 || argc == 4);
	const bool narrow = std::strcmp(argv[1], "nxdn48") == 0;
	assert(narrow || std::strcmp(argv[1], "nxdn96") == 0);
	std::ofstream echo;
	if (argc == 4) {
		assert(narrow);
		echo.open(argv[3], std::ios::binary);
		assert(echo);
		const unsigned char preamble[] = { 0x5F, 0x5F, 0x5F, 0x57, 0x75, 0xFD };
		echo.write(reinterpret_cast<const char*>(preamble), sizeof preamble);
	}
	const std::array<unsigned char, 10> header = narrow
	    ? std::array<unsigned char, 10>{ 0x01, 0x00, 0x20, 0x44, 0x97, 0x00, 0x0A, 0, 0, 0 }
	    : std::array<unsigned char, 10>{ 0x01, 0x00, 0x22, 0x11, 0xD7, 0x00, 0x7B, 0, 0, 0 };
	auto trailer = header;
	trailer[0] = NXDN_MESSAGE_TYPE_TX_REL;
	trailer[2] = 0x20;
	const unsigned src = narrow ? 17559 : 4567;
	const unsigned dst = narrow ? 10 : 123;
	std::ifstream stream(argv[2], std::ios::binary);
	assert(stream);
	std::vector<unsigned char> symbols{std::istreambuf_iterator<char>(stream), {}};
	unsigned pos = 0;
	while (pos + frame_symbols <= symbols.size() && sync_at(&symbols[pos]) != 0xCDF59)
		pos++;
	assert(pos >= sync_symbols && pos + frame_symbols <= symbols.size());

	unsigned frames = 0, voice_frames = 0, superframes = 0;
	CNXDNLayer3 superframe;
	bool released = false;
	const auto write_echo = [&echo](CNXDNLICH& lich, const CNXDNSACCH& sacch, unsigned char* frame) {
		if (!echo.is_open())
			return;
		lich.setDirection(NXDN_LICH_DIRECTION_OUTBOUND);
		lich.encode(frame);
		sacch.encode(frame);
		scramble(frame);
		echo.write(reinterpret_cast<const char*>(frame), NXDN_FRAME_LENGTH_BYTES);
	};
	for (; pos + frame_symbols <= symbols.size(); pos += frame_symbols, frames++) {
		assert(!released && sync_at(&symbols[pos]) == 0xCDF59);
		unsigned char frame[frame_symbols / 4]{};
		pack_frame(&symbols[pos], frame);
		scramble(frame);
		CNXDNLICH lich;
		assert(lich.decode(frame) && lich.getRFCT() == NXDN_LICH_RFCT_RDCH &&
		       lich.getDirection() == NXDN_LICH_DIRECTION_INBOUND);
		CNXDNSACCH sacch;
		assert(sacch.decode(frame) && sacch.getRAN() == 1);
		unsigned char sacch_data[3]{};
		sacch.getData(sacch_data);

		if (lich.getFCT() == NXDN_LICH_USC_SACCH_SS) {
			assert(frames > 0);
			assert(!narrow || lich.getOption() == NXDN_LICH_STEAL_NONE);
			const unsigned part = voice_frames % 4;
			assert(sacch.getStructure() == 3 - part);
			superframe.decode(sacch_data, 18, 18 * part);
			voice_frames++;
			if (part == 3) {
				unsigned char data[9]{};
				superframe.encode(data, 72);
				assert(std::memcmp(data, header.data(), sizeof data) == 0);
				assert(superframe.getIsGroup());
				superframes++;
			}
			write_echo(lich, sacch, frame);
			continue;
		}
		assert(lich.getFCT() == NXDN_LICH_USC_SACCH_NS);
		assert(lich.getOption() == NXDN_LICH_STEAL_FACCH);
		assert(sacch.getStructure() == NXDN_SR_SINGLE);
		assert(std::memcmp(sacch_data, SACCH_IDLE, sizeof sacch_data) == 0);
		const auto& expected = frames == 0 ? header : trailer;
		for (unsigned half = 0; half < 2; half++) {
			CNXDNFACCH1 facch;
			assert(facch.decode(frame, NXDN_FSW_LICH_SACCH_LENGTH_BITS + half * NXDN_FACCH1_LENGTH_BITS));
			std::array<unsigned char, 10> data{};
			facch.getData(data.data());
			assert(data == expected);
			CNXDNLayer3 call;
			call.decode(data.data(), data.size() * 8);
			assert(call.getMessageType() == expected[0] && call.getIsGroup());
			assert(call.getSourceUnitId() == src && call.getDestinationGroupId() == dst);
			if (echo.is_open())
				facch.encode(frame, NXDN_FSW_LICH_SACCH_LENGTH_BITS + half * NXDN_FACCH1_LENGTH_BITS);
		}
		write_echo(lich, sacch, frame);
		released = frames != 0;
	}
	assert(superframes > 0 && released);
	if (echo.is_open()) {
		echo.close();
		assert(echo);
	}
	std::printf("MMDVMHost decoded %s: VCALL %u -> TG %u, RAN 1, %u traffic frames, TX_REL in both halves\n",
	            argv[1], src, dst, voice_frames);
}
