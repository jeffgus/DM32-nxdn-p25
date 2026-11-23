// SPDX-License-Identifier: GPL-3.0-or-later
// Wires-X radio side (src/ysf/ysf_wiresx.c) against the node side it has to talk to: YSFGateway's own CWiresX
// (research/protocol/YSFClients, tools/build_validators.sh), with its FICH, payload and FEC classes. Our request
// frames go into CWiresX::process() exactly as YSFGateway hands it a repeater packet; the packets CWiresX writes back
// to the repeater are decoded by our frame layer and taken apart by ysf_wx_rx. What the reply says is compared with
// the reflector table the test gave the node.
//
// This proves the two ends agree frame for frame. It does not prove a Yaesu radio or an HRI-200 node would: CWiresX
// is itself reverse engineered.
#include "WiresX.h"
#include "YSFFICH.h"
#include "ysfgateway_stubs.h"
extern "C" {
#include "ysf_frame.h"
#include "ysf_wiresx.h"
}
#include <cstdio>
#include <cstring>
#include <string>

static unsigned checks, failures;
#define CHECK(c) do { checks++; if (!(c)) { failures++; fprintf(stderr, "FAIL %s:%d: %s\n", __FILE__, __LINE__, #c); } } while (0)

static const ysf_wx_station me = { { 'N', '0', 'C', 'A', 'L', 'L', ' ', ' ', ' ', ' ' }, 0, 0 };
static uint8_t seq;

// Our request, frame by frame, into the node. The status of the frame that completed it.
static WX_STATUS send(CWiresX& wx, const uint8_t *msg, unsigned len)
{
	WX_STATUS st = WX_STATUS::NONE;

	for (unsigned i = 0; i < ysf_wx_tx_frames(len); i++) {
		uint8_t frame[YSF_FRAME_BYTES];
		CYSFFICH fich;

		CHECK(ysf_wx_tx_frame(&me, msg, len, i, frame));
		CHECK(fich.decode(frame));
		WX_STATUS s = wx.process(frame, (const unsigned char *)me.src, fich, false);
		if (s != WX_STATUS::NONE)
			st = s;
	}
	return st;
}

// Let the node answer (it waits a second, then paces the frames), and take its packets apart. Replies in `out`,
// returns how many messages completed.
static unsigned answers(CWiresX& wx, ysf_wx_rx *rx, ysf_wx_reply out[4], unsigned drop = ~0u)
{
	unsigned n = 0;

	gw_written.clear();
	wx.clock(1100U);
	for (unsigned i = 0; i < 400; i++)
		wx.clock(1U);
	for (unsigned i = 0; i < gw_written.size(); i++) {
		const unsigned char *frame = gw_written[i].data() + 35;
		ysf_fich f;
		uint8_t dch[20], dch2[20];
		unsigned len;

		if (i == drop)
			continue;	// a frame lost on the air
		CHECK(ysf_frame_decode(frame, &f, dch, dch2, &len));
		if (ysf_wx_rx_frame(rx, &f, dch, dch2) && n < 4)
			CHECK(ysf_wx_rx_reply(rx, &out[n++]));
	}
	return n;
}

static std::string pad(const std::string& s, size_t n)
{
	std::string r = s;
	r.resize(n, ' ');
	return r;
}

int main()
{
	// 45 rooms: more than two pages
	for (unsigned i = 0; i < 45; i++) {
		char id[8], name[24], count[8];
		CYSFReflector *r = new CYSFReflector;

		snprintf(id, sizeof id, "%05u", 10000 + i * 7);
		snprintf(name, sizeof name, "%s-ROOM-%02u", i % 5 == 0 ? "ALPHA" : "OTHER", i);
		snprintf(count, sizeof count, "%03u", i * 3);
		r->m_id = id;
		r->m_name = pad(name, 16);
		r->m_desc = pad("Description", 14);
		r->m_count = count;
		gw_rooms.push_back(r);
	}

	CYSFReflectors table("", 0U);
	CYSFNetwork net(0U, "N0NODE", false);
	CWiresX wx("N0NODE", "ND", &net, table);
	wx.setInfo("TestNode", 438800000U, 438800000U);
	CHECK(wx.start());

	static ysf_wx_rx rx;
	ysf_wx_reply rep[4];
	uint8_t msg[YSF_WX_REQ_MAX];
	unsigned len;

	// DX on an idle node
	len = ysf_wx_req_dx(seq++, YSF_WX_RADIO_DEFAULT, msg);
	CHECK(send(wx, msg, len) == WX_STATUS::RECONNECT_CURRENT);
	CHECK(answers(wx, &rx, rep) == 1);
	CHECK(rep[0].kind == YSF_WX_DX && rep[0].checked);
	CHECK(rep[0].state == YSF_WX_STATE_IDLE);
	CHECK(!strcmp(rep[0].node_call, "N0NODE-ND"));
	CHECK(!strcmp(rep[0].node_name, "TestNode"));
	CHECK(strlen(rep[0].node_id) == 5);

	// ALL: page 1, page 3 (the short one)
	len = ysf_wx_req_all(seq++, YSF_WX_RADIO_DEFAULT, 1, msg);
	send(wx, msg, len);
	CHECK(answers(wx, &rx, rep) == 1);
	CHECK(rep[0].kind == YSF_WX_LIST && rep[0].checked);
	CHECK(rep[0].total == 45 && rep[0].count == 20);
	for (unsigned i = 0; i < rep[0].count; i++) {
		CHECK(gw_rooms[i]->m_id == rep[0].rooms[i].id);
		CHECK(pad(rep[0].rooms[i].name, 16) == gw_rooms[i]->m_name);
		CHECK(rep[0].rooms[i].members == i * 3);
	}
	len = ysf_wx_req_all(seq++, YSF_WX_RADIO_DEFAULT, 41, msg);
	send(wx, msg, len);
	CHECK(answers(wx, &rx, rep) == 1);
	CHECK(rep[0].kind == YSF_WX_LIST && rep[0].checked && rep[0].count == 5);
	CHECK(rep[0].count == 5 && gw_rooms[40]->m_id == rep[0].rooms[0].id && gw_rooms[44]->m_id == rep[0].rooms[4].id);

	// ALL with one frame lost on the air (packet 12: block 1, FN2): the rooms before the hole survive
	len = ysf_wx_req_all(seq++, YSF_WX_RADIO_DEFAULT, 1, msg);
	send(wx, msg, len);
	CHECK(answers(wx, &rx, rep, 12) == 1);
	CHECK(rep[0].kind == YSF_WX_LIST && !rep[0].checked);
	CHECK(rep[0].count >= 4 && rep[0].count < 20);
	for (unsigned i = 0; i < rep[0].count; i++)
		CHECK(gw_rooms[i]->m_id == rep[0].rooms[i].id);

	// SEARCH (a 60-byte request, FT 2), found and not found
	len = ysf_wx_req_search(seq++, YSF_WX_RADIO_DEFAULT, 1, "ALPHA", msg);
	CHECK(len == 60);
	send(wx, msg, len);
	CHECK(answers(wx, &rx, rep) == 1);
	CHECK(rep[0].kind == YSF_WX_FOUND && rep[0].checked && rep[0].count == 9 && rep[0].total == 9);
	CHECK(!strncmp(rep[0].rooms[8].name, "ALPHA-ROOM-40", 13));
	len = ysf_wx_req_search(seq++, YSF_WX_RADIO_DEFAULT, 1, "NOSUCH", msg);
	send(wx, msg, len);
	CHECK(answers(wx, &rx, rep) == 1);
	CHECK(rep[0].kind == YSF_WX_NOT_FOUND && rep[0].checked);

	// CONNECT to room 7, then DX says so
	len = ysf_wx_req_connect(seq++, YSF_WX_RADIO_DEFAULT, gw_rooms[7]->m_id.c_str(), msg);
	CHECK(send(wx, msg, len) == WX_STATUS::CONNECT_YSF);
	CHECK(wx.getReflector() == gw_rooms[7]);
	CHECK(answers(wx, &rx, rep) == 1);
	CHECK(rep[0].kind == YSF_WX_LINK && rep[0].checked && rep[0].state == YSF_WX_STATE_LINKED);
	CHECK(gw_rooms[7]->m_id == rep[0].room.id && rep[0].room.members == 21);
	CHECK(!strcmp(rep[0].room.name, "OTHER-ROOM-07"));
	len = ysf_wx_req_dx(seq++, YSF_WX_RADIO_DEFAULT, msg);
	send(wx, msg, len);
	CHECK(answers(wx, &rx, rep) == 1);
	CHECK(rep[0].kind == YSF_WX_DX && rep[0].state == YSF_WX_STATE_LINKED && gw_rooms[7]->m_id == rep[0].room.id);

	// DISCONNECT
	len = ysf_wx_req_disconnect(seq++, YSF_WX_RADIO_DEFAULT, msg);
	CHECK(send(wx, msg, len) == WX_STATUS::DISCONNECT);
	CHECK(wx.getReflector() == nullptr);
	CHECK(answers(wx, &rx, rep) == 1);
	CHECK(rep[0].kind == YSF_WX_LINK && rep[0].checked && rep[0].state == YSF_WX_STATE_IDLE);

	// CONNECT to a room the node does not know: refused at once, then reported idle
	len = ysf_wx_req_connect(seq++, YSF_WX_RADIO_DEFAULT, "99999", msg);
	CHECK(send(wx, msg, len) == WX_STATUS::DISCONNECT);
	CHECK(answers(wx, &rx, rep) == 2);
	CHECK(rep[0].kind == YSF_WX_LINK && rep[0].state == YSF_WX_STATE_FAILED);
	CHECK(rep[1].kind == YSF_WX_LINK && rep[1].state == YSF_WX_STATE_IDLE);

	// Every sequence number: the node accepts the request whatever its checksum comes to
	for (unsigned s = 0; s < 256; s++) {
		len = ysf_wx_req_connect((uint8_t)s, YSF_WX_RADIO_DEFAULT, gw_rooms[s % 45]->m_id.c_str(), msg);
		CHECK(send(wx, msg, len) == WX_STATUS::CONNECT_YSF);
		CHECK(wx.getReflector() == gw_rooms[s % 45]);
	}

	printf("test_ysf_wiresx_gw: %u checks, %u failures\n", checks, failures);
	return failures ? 1 : 0;
}
