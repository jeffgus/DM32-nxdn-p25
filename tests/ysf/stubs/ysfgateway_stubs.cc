// SPDX-License-Identifier: GPL-3.0-or-later
// Stubs for the YSFGateway Wires-X oracle (tests/ysf/test_ysf_wiresx_gw.cc). CWiresX is YSFGateway's own; what it
// talks to is replaced: the network keeps what was written, the reflector table is the test's, the stopwatch always
// says the 90 ms frame pacing has passed, and nothing is logged.
#include "ysfgateway_stubs.h"
#include "YSFNetwork.h"
#include "YSFReflectors.h"
#include "StopWatch.h"
#include <cstring>

std::vector<std::vector<unsigned char>> gw_written;
std::vector<CYSFReflector*> gw_rooms;
static std::vector<CYSFReflector*> gw_found;

void Log(unsigned int, const char*, ...) {}

CStopWatch::CStopWatch() : m_startMS(0ULL) {}
CStopWatch::~CStopWatch() {}
unsigned long long CStopWatch::time() const { return 0ULL; }
unsigned long long CStopWatch::start() { return 0ULL; }
unsigned int CStopWatch::elapsed() { return 100U; }

CYSFNetwork::CYSFNetwork(unsigned short port, const std::string&, bool debug) :
m_socket(port), m_debug(debug), m_reflector(), m_poll(nullptr), m_options(nullptr), m_opt(), m_unlink(nullptr),
m_buffer(1000U, "stub"), m_pollTimer(1000U, 5U), m_linked(false), m_ipV6(false) {}
CYSFNetwork::~CYSFNetwork() {}
void CYSFNetwork::write(const unsigned char* data) { gw_written.emplace_back(data, data + 155); }

CYSFReflectors::CYSFReflectors(const std::string& hostsFile, unsigned int) :
m_hostsFile(hostsFile), m_parrotAddress(), m_parrotPort(0U), m_YSF2DMRAddress(), m_YSF2DMRPort(0U),
m_YSF2NXDNAddress(), m_YSF2NXDNPort(0U), m_YSF2P25Address(), m_YSF2P25Port(0U), m_fcsRooms(), m_newReflectors(),
m_currReflectors(), m_search(), m_timer(1000U, 60U) {}
CYSFReflectors::~CYSFReflectors() {}
void CYSFReflectors::setParrot(const std::string&, unsigned short) {}
void CYSFReflectors::setYSF2DMR(const std::string&, unsigned short) {}
void CYSFReflectors::setYSF2NXDN(const std::string&, unsigned short) {}
void CYSFReflectors::setYSF2P25(const std::string&, unsigned short) {}
void CYSFReflectors::addFCSRoom(const std::string&, const std::string&) {}
bool CYSFReflectors::load() { return true; }
bool CYSFReflectors::reload() { return true; }
void CYSFReflectors::clock(unsigned int) {}
std::vector<CYSFReflector*>& CYSFReflectors::current() { return gw_rooms; }
CYSFReflector* CYSFReflectors::findById(const std::string& id)
{
	for (auto r : gw_rooms)
		if (r->m_id == id)
			return r;
	return nullptr;
}
CYSFReflector* CYSFReflectors::findByName(const std::string&) { return nullptr; }
// A simpler match than YSFGateway's own (which finds the text anywhere in the name): names that start with it
std::vector<CYSFReflector*>& CYSFReflectors::search(const std::string& name)
{
	std::string t = name;
	while (!t.empty() && t.back() == ' ')
		t.pop_back();
	gw_found.clear();
	for (auto r : gw_rooms)
		if (!t.empty() && r->m_name.compare(0, t.size(), t) == 0)
			gw_found.push_back(r);
	return gw_found;
}
