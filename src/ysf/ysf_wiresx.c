/* SPDX-License-Identifier: GPL-3.0-or-later */
/* WIRES-X node control over YSF Data FR, radio side (ysf_wiresx.h).
 *
 * Message layouts after YSFGateway's WiresX.cpp (Copyright (C) 2016-2025
 * Jonathan Naylor G4KLX, GPL-2.0-or-later): requests as CWiresX::process()
 * and its processXxx() read them, replies as sendDXReply(),
 * sendConnectReply(), sendDisconnectReply(), sendAllReply(),
 * sendSearchReply() and sendSearchNotFoundReply() write them, carried as
 * createReply() lays a message over the Data FR frames. */
#include "ysf_wiresx.h"
#include <string.h>

enum { WX_END = 0x03 };

/* Command bytes 1..3 (requests) and 1..4 (replies) */
static const uint8_t REQ_DX[3] = { 0x5D, 0x71, 0x5F };
static const uint8_t REQ_CONN[3] = { 0x5D, 0x23, 0x5F };
static const uint8_t REQ_DISC[3] = { 0x5D, 0x2A, 0x5F };
static const uint8_t REQ_ALL[3] = { 0x5D, 0x66, 0x5F };
static const uint8_t RESP_DX[4] = { 0x5D, 0x51, 0x5F, 0x26 };
static const uint8_t RESP_LINK[4] = { 0x5D, 0x41, 0x5F, 0x26 };
static const uint8_t RESP_ALL[4] = { 0x5D, 0x46, 0x5F, 0x26 };

/* ── Requests ── */
static void req_start(uint8_t *out, uint8_t seq, const uint8_t cmd[3], uint8_t radio, unsigned fill)
{
    memset(out, 0, YSF_WX_REQ_MAX);
    memset(out, ' ', fill);
    out[0] = seq;
    memcpy(out + 1, cmd, 3);
    out[4] = radio;
}

/* The end marker at `end`, the checksum behind it. YSFGateway looks for the
 * marker from the back of the message, so a checksum that is itself 0x03
 * would be taken for the marker and the request dropped: the sequence number
 * is free, one more moves the sum off it. */
static unsigned req_seal(uint8_t *out, unsigned end)
{
    uint8_t sum;

    out[end] = WX_END;
    for (;;) {
        sum = 0;
        for (unsigned i = 0; i <= end; i++)
            sum = (uint8_t)(sum + out[i]);
        if (sum != WX_END)
            break;
        out[0]++;
    }
    out[end + 1] = sum;
    return end + 2 <= 20 ? 20 : 60;
}

static void put_dec3(uint8_t *out, unsigned v)
{
    if (v > 999)
        v = 999;
    out[0] = (uint8_t)('0' + v / 100);
    out[1] = (uint8_t)('0' + v / 10 % 10);
    out[2] = (uint8_t)('0' + v % 10);
}

unsigned ysf_wx_req_dx(uint8_t seq, uint8_t radio, uint8_t out[YSF_WX_REQ_MAX])
{
    req_start(out, seq, REQ_DX, radio, 15);
    return req_seal(out, 15);
}

unsigned ysf_wx_req_disconnect(uint8_t seq, uint8_t radio, uint8_t out[YSF_WX_REQ_MAX])
{
    req_start(out, seq, REQ_DISC, radio, 15);
    return req_seal(out, 15);
}

unsigned ysf_wx_req_connect(uint8_t seq, uint8_t radio, const char id[YSF_WX_ID_LEN],
                            uint8_t out[YSF_WX_REQ_MAX])
{
    req_start(out, seq, REQ_CONN, radio, 15);
    memcpy(out + 5, id, YSF_WX_ID_LEN);
    return req_seal(out, 15);
}

unsigned ysf_wx_req_all(uint8_t seq, uint8_t radio, unsigned start, uint8_t out[YSF_WX_REQ_MAX])
{
    req_start(out, seq, REQ_ALL, radio, 15);
    out[5] = '0';
    out[6] = '1';
    put_dec3(out + 7, start ? start : 1);
    return req_seal(out, 15);
}

unsigned ysf_wx_req_search(uint8_t seq, uint8_t radio, unsigned start, const char *text,
                           uint8_t out[YSF_WX_REQ_MAX])
{
    req_start(out, seq, REQ_ALL, radio, 26);
    out[5] = '1';
    out[6] = '1';
    put_dec3(out + 7, start ? start : 1);
    for (unsigned i = 0; i < YSF_WX_NAME_LEN && text[i]; i++)
        out[10 + i] = (uint8_t)text[i];
    return req_seal(out, 26);
}

/* ── Transmit ── */
unsigned ysf_wx_tx_frames(unsigned len)
{
    if (len < 20 || len > YSF_WX_REQ_MAX || (len - 20) % 40)
        return 0;
    return 2 + 2 + (len - 20) / 40;   /* header, FN0, FN1, FN2.., terminator */
}

bool ysf_wx_tx_frame(const ysf_wx_station *st, const uint8_t *msg, unsigned len, unsigned frame_no,
                     uint8_t frame[YSF_FRAME_BYTES])
{
    unsigned total = ysf_wx_tx_frames(len);
    uint8_t csd1[20], csd2[20];
    ysf_fich f;

    if (!total || frame_no >= total)
        return false;
    memset(&f, 0, sizeof f);
    f.cs = 2;                       /* all three CSD blocks follow (as the node sends) */
    f.cm = YSF_CM_GROUP;
    f.dev = st->dev;
    f.mr = YSF_MR_DIRECT;
    f.dt = YSF_DT_DATA_FR;
    f.sc = st->dgid;
    f.ft = (uint8_t)(total - 3);    /* the last FN */
    memset(csd1, '*', 10);          /* Dest: everyone */
    memcpy(csd1 + 10, st->src, 10);
    memset(csd2, ' ', 20);          /* Downlink / Uplink: not through a repeater yet */
    if (frame_no == 0 || frame_no == total - 1) {
        f.fi = frame_no == 0 ? YSF_FI_HEADER : YSF_FI_TERMINATOR;
        /* MMDVMHost reads FN from the terminator too; a node sends the FN after the last */
        f.fn = frame_no == 0 ? 0 : (uint8_t)((f.ft + 1) & 7);
        ysf_frame_build(&f, csd1, csd2, frame);
        return true;
    }
    f.fi = YSF_FI_COMMUNICATION;
    f.fn = (uint8_t)(frame_no - 1);
    if (f.fn == 0) {
        ysf_frame_build(&f, csd1, csd2, frame);
    } else if (f.fn == 1) {
        memset(csd1, ' ', 20);      /* CSD3: no radio id */
        ysf_frame_build(&f, csd1, msg, frame);
    } else {
        const uint8_t *p = msg + 20 + (f.fn - 2u) * 40u;

        ysf_frame_build(&f, p, p + 20, frame);
    }
    return true;
}

/* ── Receive ── */
void ysf_wx_rx_reset(ysf_wx_rx *r)
{
    memset(r, 0, sizeof *r);
}

/* A list reply: 29 bytes of head, then one 50-byte record per room:
 * [0] a type character, [1..5] id, [6..21] name, [22..24] members,
 * [25..48] spaces and description, [49] CR. Only the first 25 are kept. */
enum { LIST_AT = 29, LIST_REC = 50, LIST_KEEP = 25 };

static void take(ysf_wx_rx *r, unsigned off, uint8_t b)
{
    if (off != r->next) {
        r->hole = true;
        r->marked = false;
    } else {
        if (r->marked && b == r->sum)
            r->sum_ok = true;
        r->sum = (uint8_t)(r->sum + b);
        r->marked = b == WX_END;
    }
    r->next = (uint16_t)(off + 1);
    if (off < YSF_WX_HEAD && off == r->head_n)
        r->head[r->head_n++] = b;
    if (off >= LIST_AT) {
        unsigned n = (off - LIST_AT) / LIST_REC, pos = (off - LIST_AT) % LIST_REC;
        ysf_wx_room *room;

        if (n >= YSF_WX_ROOMS || pos >= LIST_KEEP)
            return;
        room = &r->rooms[n];
        if (pos >= 1 && pos <= 5)
            room->id[pos - 1] = (char)b;
        else if (pos >= 6 && pos <= 21)
            room->name[pos - 6] = (char)b;
        else if (pos >= 22)
            r->count[n][pos - 22] = b;
        r->got[n]++;
    }
}

static void take_unit(ysf_wx_rx *r, unsigned off, const uint8_t *p, unsigned n)
{
    for (unsigned i = 0; i < n; i++)
        take(r, off + i, p[i]);
}

bool ysf_wx_rx_frame(ysf_wx_rx *r, const ysf_fich *f, const uint8_t dch[20], const uint8_t dch2[20])
{
    unsigned base;

    if (f->dt != YSF_DT_DATA_FR)
        return false;
    switch (f->fi) {
    case YSF_FI_HEADER:
        ysf_wx_rx_reset(r);
        r->open = true;
        return false;
    case YSF_FI_TERMINATOR:
        if (r->closed || !r->open) {
            r->closed = false;
            return false;
        }
        r->open = false;
        return r->next != 0;
    case YSF_FI_COMMUNICATION:
        break;
    default:
        return false;
    }
    /* A message of several blocks is complete: what follows up to the terminator is padding. YSFGateway */
    /* sends a fifth block after a full list, and BN is two bits: it arrives as block 0 again and would pass */
    /* for a new message */
    if (r->closed)
        return false;
    /* The header was missed: the first block's FN0 or FN1 still starts a message */
    if (!r->open) {
        if (f->bn != 0 || f->fn > 1)
            return false;
        ysf_wx_rx_reset(r);
        r->open = true;
    }
    if (f->fn == 0)
        return false;               /* CSD1/CSD2 */
    /* Block 0 carries 260 bytes, every later one 259 */
    base = f->bn ? 260u + (f->bn - 1u) * 259u : 0;
    if (f->fn == 1) {
        if (f->bn)
            take_unit(r, base, dch2 + 1, 19);
        else
            take_unit(r, base, dch2, 20);
    } else {
        base += (f->bn ? 19u : 20u) + (f->fn - 2u) * 40u;
        take_unit(r, base, dch, 20);
        take_unit(r, base + 20, dch2, 20);
    }
    if (f->fn == f->ft && f->bn == f->bt) {
        r->open = false;            /* the terminator adds nothing: don't report twice */
        r->closed = f->bt != 0;    /* only a message of several blocks has the padding */
        return true;
    }
    return false;
}

static void copy_trim(char *dst, const uint8_t *src, unsigned n)
{
    while (n && (src[n - 1] == ' ' || src[n - 1] == 0))
        n--;
    memcpy(dst, src, n);
    dst[n] = '\0';
}

static bool dec(const uint8_t *p, unsigned n, uint16_t *out)
{
    uint16_t v = 0;

    for (unsigned i = 0; i < n; i++) {
        if (p[i] < '0' || p[i] > '9')
            return false;
        v = (uint16_t)(v * 10 + (p[i] - '0'));
    }
    *out = v;
    return true;
}

static void trim(char *s, unsigned n)
{
    while (n && (s[n - 1] == ' ' || s[n - 1] == 0))
        n--;
    s[n] = '\0';
}

bool ysf_wx_rx_reply(ysf_wx_rx *r, ysf_wx_reply *out)
{
    const uint8_t *h = r->head;

    memset(out, 0, sizeof *out);
    out->checked = r->sum_ok && !r->hole;
    if (r->head_n < 29)
        return false;
    if (!memcmp(h + 1, RESP_DX, 4) || !memcmp(h + 1, RESP_LINK, 4)) {
        if (r->head_n < 60)
            return false;
        out->kind = h[2] == RESP_DX[1] ? YSF_WX_DX : YSF_WX_LINK;
        copy_trim(out->node_id, h + 5, 5);
        copy_trim(out->node_call, h + 10, 10);
        copy_trim(out->node_name, h + 20, 14);
        out->state = (char)h[35];
        if (out->state == YSF_WX_STATE_LINKED) {
            copy_trim(out->room.id, h + 36, 5);
            copy_trim(out->room.name, h + 41, 16);
            dec(h + 57, 3, &out->room.members);
        }
        return true;
    }
    if (memcmp(h + 1, RESP_ALL, 4))
        return false;
    copy_trim(out->node_id, h + 7, 5);
    copy_trim(out->node_call, h + 12, 10);
    if (h[5] == '0' && h[6] == '1') {
        out->kind = YSF_WX_NOT_FOUND;
        return true;
    }
    out->kind = h[5] == '0' ? YSF_WX_FOUND : YSF_WX_LIST;
    dec(h + 25, 3, &out->total);
    /* The node pads the page with blank records: the rooms are the leading
     * records that arrived whole and carry an id. A hole ends the page there
     * (rooms[] stays an unbroken run). */
    {
        ysf_wx_room *rooms = r->rooms;   /* filled by take(); trimmed here */
        unsigned n = 0;

        for (; n < YSF_WX_ROOMS; n++) {
            if (r->got[n] != LIST_KEEP || rooms[n].id[0] == ' ' || rooms[n].id[0] == 0)
                break;
            rooms[n].id[YSF_WX_ID_LEN] = '\0';
            trim(rooms[n].name, YSF_WX_NAME_LEN);
            if (!dec(r->count[n], 3, &rooms[n].members))
                rooms[n].members = 0;
        }
        out->count = (uint8_t)n;
        out->rooms = r->rooms;
    }
    return true;
}
