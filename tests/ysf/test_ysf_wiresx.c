/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Wires-X radio side (src/ysf/ysf_wiresx.c), self-contained: request layout,
 * request frames through our own frame decoder, and reply reassembly from
 * hand-laid messages (one block, several blocks, holes, a missed header).
 * The node here is this file's own lay-out of a message over Data FR units;
 * the test against the real node code is test_ysf_wiresx_gw.cc. */
#include "ysf_frame.h"
#include "ysf_wiresx.h"
#include <stdio.h>
#include <string.h>

static unsigned checks, failures;
#define CHECK(c) do { checks++; if (!(c)) { failures++; fprintf(stderr, "FAIL %s:%d: %s\n", __FILE__, __LINE__, #c); } } while (0)

static uint8_t sum_of(const uint8_t *p, unsigned n)
{
    uint8_t s = 0;
    while (n--) s = (uint8_t)(s + *p++);
    return s;
}

static void test_requests(void)
{
    uint8_t m[YSF_WX_REQ_MAX];

    CHECK(ysf_wx_req_dx(7, 0x2B, m) == 20);
    CHECK(m[0] == 7 && m[1] == 0x5D && m[2] == 0x71 && m[3] == 0x5F && m[4] == 0x2B);
    CHECK(m[15] == 0x03 && m[16] == sum_of(m, 16) && m[17] == 0 && m[19] == 0);
    CHECK(ysf_wx_req_connect(1, 0x20, "12345", m) == 20);
    CHECK(m[2] == 0x23 && !memcmp(m + 5, "12345", 5) && m[16] == sum_of(m, 16));
    CHECK(ysf_wx_req_disconnect(1, 0x20, m) == 20 && m[2] == 0x2A);
    CHECK(ysf_wx_req_all(1, 0x20, 21, m) == 20);
    CHECK(m[2] == 0x66 && !memcmp(m + 5, "01021", 5));
    CHECK(ysf_wx_req_all(1, 0x20, 0, m) == 20 && !memcmp(m + 5, "01001", 5));
    CHECK(ysf_wx_req_search(1, 0x20, 1, "AMERICA-LINK-AND-MORE", m) == 60);
    CHECK(!memcmp(m + 5, "11001AMERICA-LINK-AND", 21) && m[26] == 0x03 && m[27] == sum_of(m, 27));
    /* No request ends in a checksum of 0x03, whatever the sequence number */
    for (unsigned s = 0; s < 256; s++) {
        ysf_wx_req_dx((uint8_t)s, 0x20, m);
        CHECK(m[16] != 0x03 && m[16] == sum_of(m, 16));
    }
}

static void test_tx_frames(void)
{
    static const ysf_wx_station st = { { 'X', 'E', '1', 'A', 'R', 'S', ' ', ' ', ' ', ' ' }, 1, 42 };
    uint8_t m[YSF_WX_REQ_MAX], frame[YSF_FRAME_BYTES], dch[20], dch2[20];
    ysf_fich f;
    unsigned len, n;

    CHECK(ysf_wx_tx_frames(20) == 4 && ysf_wx_tx_frames(60) == 5 && ysf_wx_tx_frames(21) == 0 &&
          ysf_wx_tx_frames(100) == 0);
    len = ysf_wx_req_search(3, 0x20, 1, "ROOM", m);
    n = ysf_wx_tx_frames(len);
    for (unsigned i = 0; i < n; i++) {
        CHECK(ysf_wx_tx_frame(&st, m, len, i, frame));
        CHECK(ysf_frame_decode(frame, &f, dch, dch2, NULL));
        CHECK(f.dt == YSF_DT_DATA_FR && f.ft == 2 && f.sc == 42 && f.dev == 1 && f.bn == 0 && f.bt == 0);
        if (i == 0 || i == n - 1) {
            CHECK(f.fi == (i ? YSF_FI_TERMINATOR : YSF_FI_HEADER));
            CHECK(!memcmp(dch, "**********XE1ARS    ", 20));
        } else {
            CHECK(f.fi == YSF_FI_COMMUNICATION && f.fn == i - 1);
            if (f.fn == 1) CHECK(!memcmp(dch2, m, 20));
            if (f.fn == 2) CHECK(!memcmp(dch, m + 20, 20) && !memcmp(dch2, m + 40, 20));
        }
    }
    CHECK(!ysf_wx_tx_frame(&st, m, len, n, frame));
}

/* A node's message over Data FR units, as YSFGateway's createReply lays it:
 * feeds ysf_wx_rx directly (the frame coding is test_tx_frames' and the
 * oracle's business). skip: a (bn, fn) pair to lose, 0xFF = none. Returns
 * how many times a frame reported the message complete. */
static unsigned node_send(ysf_wx_rx *rx, const uint8_t *data, unsigned length, bool header, unsigned skip_bn,
                          unsigned skip_fn, bool terminator)
{
    static uint8_t buf[1400];
    uint8_t csd[20], unit[20];
    ysf_fich f;
    unsigned bt = 0, off = 0, fn = 0, bn = 0, done = 0;

    memset(buf, 0, sizeof buf);
    memcpy(buf, data, length);
    if (length > 260) {
        bt = 1 + (length - 260) / 259;
        length += bt;
    }
    length = length > 20 ? ((length - 20 + 39) / 40) * 40 + 20 : 20;
    memset(csd, ' ', 20);
    memset(&f, 0, sizeof f);
    f.dt = YSF_DT_DATA_FR;
    f.bt = (uint8_t)bt;
    if (header) {
        f.fi = YSF_FI_HEADER;
        done += ysf_wx_rx_frame(rx, &f, csd, csd);
    }
    f.fi = YSF_FI_COMMUNICATION;
    while (off < length) {
        const uint8_t *d1 = csd, *d2 = csd;
        unsigned rest = length - off;

        if (fn == 0) {
            f.ft = rest > 220 ? 7 : rest > 180 ? 6 : rest > 140 ? 5 : rest > 100 ? 4 : rest > 60 ? 3 : rest > 20 ? 2 : 1;
        } else if (fn == 1) {
            if (bn == 0) {
                d2 = buf + off;
                off += 20;
            } else {
                unit[0] = 0;
                memcpy(unit + 1, buf + off, 19);
                d2 = unit;
                off += 19;
            }
        } else {
            d1 = buf + off;
            d2 = buf + off + 20;
            off += 40;
        }
        f.fn = (uint8_t)fn;
        f.bn = (uint8_t)(bn & 3);     /* two bits on the air */
        if (!(bn == skip_bn && fn == skip_fn))
            done += ysf_wx_rx_frame(rx, &f, d1, d2);
        if (++fn >= 8) {
            fn = 0;
            bn++;
        }
    }
    if (terminator) {
        f.fi = YSF_FI_TERMINATOR;
        f.fn = (uint8_t)fn;
        f.bn = (uint8_t)(bn & 3);
        done += ysf_wx_rx_frame(rx, &f, csd, csd);
    }
    return done;
}

/* A list reply of n rooms out of total, YSFGateway's layout */
static unsigned make_list(uint8_t *d, unsigned n, unsigned total)
{
    unsigned off = 29;

    memset(d, 0, 1100);
    d[0] = 9;
    memcpy(d + 1, "\x5D\x46\x5F\x26" "21" "54321" "N0NODE-ND ", 21);
    sprintf((char *)d + 22, "%03u%03u", 20u, total);
    d[28] = 0x0D;
    for (unsigned j = 0; j < 20; j++, off += 50) {
        memset(d + off, ' ', 50);
        if (j < n) {
            char rec[26];

            sprintf(rec, "5%05u%-16.16s%03u", 20000 + j, j == 3 ? "SIXTEEN-CHARS-RM" : "ROOM", j * 11);
            memcpy(d + off, rec, 25);
        }
        d[off + 49] = 0x0D;
    }
    d[off] = 0x03;
    d[off + 1] = sum_of(d, off + 1);
    return off + 2;
}

static void test_rx(void)
{
    static ysf_wx_rx rx;
    static uint8_t d[1100];
    ysf_wx_reply rep;
    unsigned len;

    /* A link reply: one block */
    memset(d, 0, sizeof d);
    memset(d, ' ', 90);
    d[0] = 4;
    memcpy(d + 1, "\x5D\x41\x5F\x26", 4);
    memcpy(d + 5, "54321N0NODE-ND TestNode      13", 31);
    memcpy(d + 36, "20007AMERICA-LINK    017", 24);
    d[89] = 0x03;
    d[90] = sum_of(d, 90);
    ysf_wx_rx_reset(&rx);
    CHECK(node_send(&rx, d, 91, true, 0xFF, 0xFF, true) == 1);
    CHECK(ysf_wx_rx_reply(&rx, &rep));
    CHECK(rep.kind == YSF_WX_LINK && rep.checked && rep.state == YSF_WX_STATE_LINKED);
    CHECK(!strcmp(rep.node_id, "54321") && !strcmp(rep.node_call, "N0NODE-ND") && !strcmp(rep.node_name, "TestNode"));
    CHECK(!strcmp(rep.room.id, "20007") && !strcmp(rep.room.name, "AMERICA-LINK") && rep.room.members == 17);
    /* The same without its terminator, and without its header: still one message */
    CHECK(node_send(&rx, d, 91, true, 0xFF, 0xFF, false) == 1);
    CHECK(node_send(&rx, d, 91, false, 0xFF, 0xFF, true) == 1);
    CHECK(ysf_wx_rx_reply(&rx, &rep) && rep.checked);
    /* A corrupt byte: taken apart, but not checked */
    d[45] ^= 1;
    CHECK(node_send(&rx, d, 91, true, 0xFF, 0xFF, true) == 1);
    CHECK(ysf_wx_rx_reply(&rx, &rep) && !rep.checked);

    /* A full list: four blocks */
    len = make_list(d, 20, 137);
    CHECK(len == 1031);
    CHECK(node_send(&rx, d, len, true, 0xFF, 0xFF, true) == 1);
    CHECK(ysf_wx_rx_reply(&rx, &rep));
    CHECK(rep.kind == YSF_WX_LIST && rep.checked && rep.count == 20 && rep.total == 137);
    CHECK(!strcmp(rep.node_id, "54321") && !strcmp(rep.node_call, "N0NODE-ND"));
    for (unsigned j = 0; j < rep.count; j++) {
        char id[6];

        sprintf(id, "%05u", 20000 + j);
        CHECK(!strcmp(rep.rooms[j].id, id) && rep.rooms[j].members == j * 11);
        CHECK(!strcmp(rep.rooms[j].name, j == 3 ? "SIXTEEN-CHARS-RM" : "ROOM"));
    }
    /* Asking twice gives the same answer */
    CHECK(ysf_wx_rx_reply(&rx, &rep) && rep.count == 20 && !strcmp(rep.rooms[3].name, "SIXTEEN-CHARS-RM"));
    /* A short page: the padding is not rooms */
    len = make_list(d, 3, 3);
    CHECK(node_send(&rx, d, len, true, 0xFF, 0xFF, true) == 1);
    CHECK(ysf_wx_rx_reply(&rx, &rep) && rep.checked && rep.count == 3 && rep.total == 3);
    /* Every frame of a full list lost in turn: never a wrong room, never checked.
     * (YSFGateway numbers the trailing padding as block 4 of BT 3; the message
     * is complete at block 3, FN7, and the rest is ignored.) */
    len = make_list(d, 20, 137);
    for (unsigned bn = 0; bn < 4; bn++) {
        for (unsigned fn = 1; fn < 8; fn++) {
            bool ok;

            node_send(&rx, d, len, true, bn, fn, true);
            ok = ysf_wx_rx_reply(&rx, &rep);
            if (bn == 0 && fn <= 2) {
                CHECK(!ok);     /* the command and the page's head (bytes 0..28) are gone */
                continue;
            }
            /* A hole in a room's description alone (block 1, FN1) costs no room */
            CHECK(ok && rep.kind == YSF_WX_LIST && !rep.checked && rep.count <= 20);
            for (unsigned j = 0; j < rep.count; j++) {
                char id[6];

                sprintf(id, "%05u", 20000 + j);
                CHECK(!strcmp(rep.rooms[j].id, id) && rep.rooms[j].members == j * 11);
            }
        }
    }
    /* Voice and stray frames change nothing */
    {
        ysf_fich f;
        uint8_t z[20] = { 0 };

        memset(&f, 0, sizeof f);
        f.dt = YSF_DT_VD_MODE2;
        f.fi = YSF_FI_COMMUNICATION;
        CHECK(!ysf_wx_rx_frame(&rx, &f, z, z));
        ysf_wx_rx_reset(&rx);
        f.dt = YSF_DT_DATA_FR;
        f.fn = 4;       /* mid-message with nothing open */
        CHECK(!ysf_wx_rx_frame(&rx, &f, z, z));
        f.fi = YSF_FI_TERMINATOR;
        CHECK(!ysf_wx_rx_frame(&rx, &f, z, z));
        CHECK(!ysf_wx_rx_reply(&rx, &rep));
    }
}

int main(void)
{
    test_requests();
    test_tx_frames();
    test_rx();
    printf("test_ysf_wiresx: %u checks, %u failures (rx state %zu bytes)\n", checks, failures, sizeof(ysf_wx_rx));
    return failures ? 1 : 0;
}
