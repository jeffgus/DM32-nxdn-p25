/* SPDX-License-Identifier: GPL-3.0-or-later */
/* WIRES-X node control over YSF Data FR, radio side, host prototype
 * (docs/ysf-wiresx.md): build the requests a radio sends to a node (a
 * repeater or an MMDVM hotspot running YSFGateway) and take apart what the
 * node answers.
 *
 *   radio -> node   DX (node status), ALL (room list page), SEARCH,
 *                   CONNECT (room id), DISCONNECT
 *   node -> radio   DX reply, CONNECT/DISCONNECT reply, room list
 *
 * Message formats follow YSFGateway's WiresX.cpp (G4KLX, GPL-2.0-or-later),
 * the node side of the same exchange: the request layout is what its
 * CWiresX::process() parses, the reply layout is what its send*Reply()
 * functions build. No Yaesu document describes these messages; nothing here
 * is checked against a real Yaesu radio or an HRI-200 node.
 *
 * A message rides in the DT units of a Data FR transmission (ysf_frame.h):
 * header, FN0 (CSD1/CSD2), FN1 (CSD3 + the first 20 bytes), FN2..7 (40 bytes
 * each), terminator. FICH FT is the last FN of the block; a message longer
 * than 260 bytes continues in further blocks (BN 1..BT), each starting again
 * at FN0 and carrying 259 bytes (the first byte of FN1's unit is a 0 that is
 * not part of the message).
 *
 * Every message is [seq][3-byte command][...][0x03][sum], the sum being the
 * 8-bit sum of everything up to and including the 0x03.
 *
 * Integer arithmetic only, no allocation, no libc beyond memcpy/memset. */
#ifndef YSF_WIRESX_H
#define YSF_WIRESX_H
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include "ysf_frame.h"

#ifdef __cplusplus
extern "C" {
#endif

enum {
    YSF_WX_REQ_MAX = 60,     /* longest request: SEARCH, 20 + 40 bytes */
    YSF_WX_ROOMS = 20,       /* rooms per list page (the node's page size) */
    YSF_WX_HEAD = 132,       /* message bytes kept verbatim: a whole DX reply */
    YSF_WX_ID_LEN = 5,
    YSF_WX_NAME_LEN = 16,
    YSF_WX_RADIO_DEFAULT = 0x20  /* request byte 4; Yaesu radios send a model code here */
};

/* ── Requests ──
 * Each writes one request, zero-padded to a whole number of DT units, and
 * returns its length (20 or 60). seq is the sender's message counter. radio
 * is byte 4 (YSFGateway ignores it). */
unsigned ysf_wx_req_dx(uint8_t seq, uint8_t radio, uint8_t out[YSF_WX_REQ_MAX]);
unsigned ysf_wx_req_disconnect(uint8_t seq, uint8_t radio, uint8_t out[YSF_WX_REQ_MAX]);
/* id: the room's 5-character id, as a list or DX reply gave it */
unsigned ysf_wx_req_connect(uint8_t seq, uint8_t radio, const char id[YSF_WX_ID_LEN],
                            uint8_t out[YSF_WX_REQ_MAX]);
/* start: the first room wanted, counted from 1; the node answers with up to
 * YSF_WX_ROOMS rooms from there */
unsigned ysf_wx_req_all(uint8_t seq, uint8_t radio, unsigned start, uint8_t out[YSF_WX_REQ_MAX]);
/* text: up to 16 characters of a room name, NUL-terminated */
unsigned ysf_wx_req_search(uint8_t seq, uint8_t radio, unsigned start, const char *text,
                           uint8_t out[YSF_WX_REQ_MAX]);

/* ── Transmit: a request as Data FR frames ── */
typedef struct {
    char src[YSF_CALLSIGN_LEN];   /* our callsign, space-padded */
    uint8_t dev;                  /* 0 = Wide, 1 = Narrow */
    uint8_t dgid;                 /* FICH SC */
} ysf_wx_station;

/* Frames of a request of len bytes: header + FN0..FT + terminator (4 for a
 * 20-byte request, 5 for 60). 0 when len is not 20 + 40k or too long. */
unsigned ysf_wx_tx_frames(unsigned len);
/* Frame frame_no (0 = header ... last = terminator) of the request. False
 * when frame_no or len is out of range. */
bool ysf_wx_tx_frame(const ysf_wx_station *st, const uint8_t *msg, unsigned len, unsigned frame_no,
                     uint8_t frame[YSF_FRAME_BYTES]);

/* ── Receive: a reply from its Data FR frames ──
 * The reassembly does not keep the message: it keeps the first YSF_WX_HEAD
 * bytes (every fixed field) and, of a room list, the id, name and member
 * count of each room, taken as the bytes arrive. A room list is 1031 bytes
 * on the air and about 700 here. A frame that fails its CRC leaves a hole:
 * the rooms outside the hole are still good (each DCH has its own CRC-16),
 * but the message checksum can't be confirmed (checked = false). */
typedef struct {
    char id[YSF_WX_ID_LEN + 1];
    char name[YSF_WX_NAME_LEN + 1];   /* trailing spaces trimmed */
    uint16_t members;
} ysf_wx_room;

typedef enum {
    YSF_WX_NONE = 0,
    YSF_WX_DX,           /* node status: answers DX */
    YSF_WX_LINK,         /* answers CONNECT and DISCONNECT: state says which */
    YSF_WX_LIST,         /* a page of rooms: answers ALL */
    YSF_WX_FOUND,        /* a page of rooms: answers SEARCH */
    YSF_WX_NOT_FOUND     /* SEARCH matched nothing */
} ysf_wx_kind;

/* The node's link state (byte 35 of a DX or LINK reply) */
enum { YSF_WX_STATE_FAILED = '0', YSF_WX_STATE_BUSY = '1', YSF_WX_STATE_IDLE = '2',
       YSF_WX_STATE_LINKED = '3' };

typedef struct {
    ysf_wx_kind kind;
    bool checked;                         /* the whole message arrived and its checksum is right */
    char node_id[YSF_WX_ID_LEN + 1];
    char node_call[YSF_CALLSIGN_LEN + 1];
    char node_name[15];                   /* DX and LINK only */
    char state;                           /* DX and LINK: YSF_WX_STATE_xxx */
    ysf_wx_room room;                     /* DX and LINK, state LINKED: the room the node is in */
    uint16_t total;                       /* LIST/FOUND: rooms the node has in all */
    uint8_t count;                        /* LIST/FOUND: rooms in rooms[] */
    const ysf_wx_room *rooms;             /* LIST/FOUND: points into the ysf_wx_rx */
} ysf_wx_reply;

typedef struct {
    uint8_t head[YSF_WX_HEAD];
    uint16_t head_n;                      /* bytes of head[] in hand, from 0, no holes */
    uint16_t next;                        /* the offset the next byte should have */
    uint8_t sum;                          /* of bytes 0..next-1 */
    bool hole;                            /* a byte did not arrive */
    bool marked;                          /* the last byte was a 0x03: the next one is its checksum */
    bool sum_ok;
    bool closed;                          /* complete: ignore the rest of this transmission */
    bool open;                            /* a message is being received */
    ysf_wx_room rooms[YSF_WX_ROOMS];
    uint8_t got[YSF_WX_ROOMS];            /* bytes of each room's 25-byte record in hand */
    uint8_t count[YSF_WX_ROOMS][3];       /* its member count, as digits */
} ysf_wx_rx;

void ysf_wx_rx_reset(ysf_wx_rx *r);
/* One decoded Data FR frame (ysf_frame_decode: fich, DCH-1, DCH-2). Frames of
 * other modes are ignored. True when the frame ends a message (the
 * terminator, or the last FN of the last block): call ysf_wx_rx_reply. */
bool ysf_wx_rx_frame(ysf_wx_rx *r, const ysf_fich *f, const uint8_t dch[20], const uint8_t dch2[20]);
/* What the message was. False when it is not a reply this layer knows (a
 * request from another radio, or too little of it arrived). Trims the room
 * names in place; calling it again gives the same answer. */
bool ysf_wx_rx_reply(ysf_wx_rx *r, ysf_wx_reply *out);

#ifdef __cplusplus
}
#endif
#endif
