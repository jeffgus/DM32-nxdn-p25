// SPDX-License-Identifier: GPL-3.0-or-later
// What the YSFGateway oracle stubs expose to the test (ysfgateway_stubs.cc).
#ifndef YSFGATEWAY_STUBS_H
#define YSFGATEWAY_STUBS_H
#include <vector>
class CYSFReflector;
extern std::vector<std::vector<unsigned char>> gw_written;	// every 155-byte packet CWiresX sent to the repeater
extern std::vector<CYSFReflector*> gw_rooms;			// the reflector table
#endif
