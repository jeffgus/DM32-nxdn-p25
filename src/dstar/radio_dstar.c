// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (c) 2026 lyra XE1POC
#include "config.h"
#if CONFIG_DSTAR
#include <string.h>
#include "board.h"
#include "codeplug/codeplug.h"
#include "radio/radio.h"
#include "radio/mic_gain_pcm.h"
#include "dsp/fxp.h"
#include "radio/digital_rx_trim.h"
#include "radio/beep.h"
#include "radio_dstar.h"
#include "dstar_codeplug.h"
#include "ambe_wire.h"
#include "dv_engine.h"
#include "dv_slow.h"
#if CONFIG_DSTAR_GPS
#include "aprs/aprs.h"		// APRS_TOCALL: the destination of our position reports, APRS's own
#include "dv_dprs.h"
#endif

#define QUEUE 16u // retain mic frames during simplex acquisition and the protected header
#define SIMPLEX_ACQUIRE_MS 120u
#define PCM_PERIOD_US (AUDIO_BLOCK_MS * 1000u)
#define MAX_CODEC_DEBT_US (2u * PCM_PERIOD_US)
#define STACK_BYTES 8192u
#define LOAD(field) __atomic_load_n(&(field), __ATOMIC_ACQUIRE)
#define STORE(field, value) __atomic_store_n(&(field), (value), __ATOMIC_RELEASE)
// Our position is sent again this many blocks after it began: about 5 s (ten blocks in a superframe of 420 ms)
#define POSITION_REPEAT_BLOCKS 119u

// The modem task receives and transmits air frames. The audio task decodes
// and encodes PCM. Each queue has one producer and one consumer.
typedef struct {
	uint8_t payload[QUEUE][DSTAR_VOICE_BYTES];
	uint8_t generation[QUEUE];
	uint8_t head, tail;
} voice_queue_t;

typedef struct {
	dstar_engine_t engine;
	dstar_ambe_t codec;
	voice_queue_t rx, tx;
	uint32_t codec_debt_us;
	uint8_t call, ended, tx_gen, codec_gen;
	uint8_t lead;
	bool speaker, tx_slow, keyed;
	bool streaming, sending, rx_recovering;
	uint8_t source[8];
	dstar_header_t header;
	dstar_slow_t slow;	// modem task: the message of the call being received
	uint8_t text[DSTAR_TEXT_CHARS];	// the last whole message, and a count that moves with each
	uint8_t text_serial, text_call;
#if CONFIG_DSTAR_GPS
	// Where the caller is, from its slow data (dv_dprs.h). Modem task: the line in hand, and what the call has said
	// so far; pos_seq is odd while that is written. Radio task: its copy (radio_dstar_heard)
	dstar_dprs_t dprs;
	int32_t pos_lat, pos_lon, heard_lat, heard_lon;
	int32_t pos_alt, heard_alt;		// meters, INT32_MIN: not said
	uint16_t pos_speed, pos_course, heard_speed, heard_course;	// km/h and degrees, 0xFFFF: not said
	uint8_t pos_seq;
	bool pos_ok, heard_ok;
	// Ours, for the transmission: the line (gps_len 0: none), the block of the repeat cycle that is next, and the
	// bytes the block being sent carries
	char gps_line[DSTAR_DPRS_LINE];
	uint8_t gps_len, gps_block, gps_at, gps_n;
#endif
} dstar_radio_t;

// A command to the gateway (radio.h radio_req_dstar_cmd): while on, a transmission's destination is cmd_ur in place
// of the channel's, and its voice is silence. Set and cleared by the radio task around a transmission it keys itself
static uint8_t cmd_ur[8];
static bool cmd_on;

void radio_dstar_cmd(const char *ur)
{
	if (ur != NULL)
		memcpy(cmd_ur, ur, sizeof(cmd_ur));
	STORE(cmd_on, ur != NULL);
}

#if CONFIG_DSTAR_GPS
// Our position for the next transmission (radio_dstar_tx_position), from the radio task before it keys
static struct {
	bool have;
	uint16_t speed_kmh, course;
	int32_t lat, lon, alt_m;
} own_pos;
#endif

static const hal_audio_t *audio;
static dstar_radio_t *radio;
#ifdef HAL_VOCODER_WINDOW
static void *stack_top;
#else
static dstar_radio_t own;
#endif

static bool put(voice_queue_t *q, uint8_t gen, const uint8_t *frame)
{
	uint8_t h = LOAD(q->head);
	if ((uint8_t)(h - LOAD(q->tail)) >= QUEUE)
		return false;
	unsigned i = h % QUEUE;
	q->generation[i] = gen;
	memcpy(q->payload[i], frame, DSTAR_VOICE_BYTES);
	STORE(q->head, (uint8_t)(h + 1u));
	return true;
}

static bool get(voice_queue_t *q, uint8_t gen, uint8_t *frame)
{
	uint8_t t = LOAD(q->tail), h = LOAD(q->head);
	while (t != h) {
		unsigned i = t++ % QUEUE;
		if (q->generation[i] == gen) {
			memcpy(frame, q->payload[i], DSTAR_VOICE_BYTES);
			STORE(q->tail, t);
			return true;
		}
	}
	STORE(q->tail, t);
	return false;
}

#if CONFIG_DSTAR_GPS
// Modem task: where the call being received is and how it moves, or (p NULL) that it has not said. A D-PRS line
// says all it knows at once. NMEA sentences each say a part (RMC the speed and course, GGA the altitude): what one
// leaves out stays as the call's last sentence had it
static void position(dstar_radio_t *r, const dstar_dprs_pos_t *p)
{
	uint8_t seq = LOAD(r->pos_seq);
	bool part = p != NULL && p->call[0] == '\0' && LOAD(r->pos_ok);

	STORE(r->pos_seq, (uint8_t)(seq + 1u));
	STORE(r->pos_ok, p != NULL);
	STORE(r->pos_lat, p ? p->lat : 0);
	STORE(r->pos_lon, p ? p->lon : 0);
	if (!part || p->speed_kmh != DSTAR_DPRS_NONE) {
		STORE(r->pos_speed, p ? p->speed_kmh : DSTAR_DPRS_NONE);
		STORE(r->pos_course, p ? p->course : DSTAR_DPRS_NONE);
	}
	if (!part || p->alt_m != DSTAR_DPRS_NO_ALT)
		STORE(r->pos_alt, p ? p->alt_m : DSTAR_DPRS_NO_ALT);
	STORE(r->pos_seq, (uint8_t)(seq + 2u));
}

bool radio_dstar_heard(int32_t *lat, int32_t *lon, uint16_t *speed_kmh, uint16_t *course, int32_t *alt_m)
{
	dstar_radio_t *r = radio;

	*speed_kmh = *course = DSTAR_DPRS_NONE;
	*alt_m = DSTAR_DPRS_NO_ALT;
	if (!r)
		return false;
	uint8_t seq = LOAD(r->pos_seq);
	if (!(seq & 1u)) {
		bool ok = LOAD(r->pos_ok);
		int32_t la = LOAD(r->pos_lat), lo = LOAD(r->pos_lon), al = LOAD(r->pos_alt);
		uint16_t sp = LOAD(r->pos_speed), co = LOAD(r->pos_course);

		if (LOAD(r->pos_seq) == seq) {	// (else it was being written: the next poll has it)
			r->heard_ok = ok;
			r->heard_lat = la;
			r->heard_lon = lo;
			r->heard_alt = al;
			r->heard_speed = sp;
			r->heard_course = co;
		}
	}
	if (r->heard_ok) {
		*lat = r->heard_lat;
		*lon = r->heard_lon;
		*speed_kmh = r->heard_speed;
		*course = r->heard_course;
		*alt_m = r->heard_alt;
	}
	return r->heard_ok;
}

void radio_dstar_tx_position(bool have, int32_t lat, int32_t lon, uint16_t speed_kmh, uint16_t course, int32_t alt_m)
{
	own_pos.have = have;
	own_pos.lat = lat;
	own_pos.lon = lon;
	own_pos.speed_kmh = speed_kmh;
	own_pos.course = course;
	own_pos.alt_m = alt_m;
}

// Modem task: the slow data of the frame about to go out. Our line goes out five bytes a block from the first block
// of the transmission and again every POSITION_REPEAT_BLOCKS; the blocks between carry filler
static bool tx_data(uint8_t slow[DSTAR_SLOW_DATA_BYTES], uint8_t sequence, void *ctx)
{
	dstar_radio_t *r = ctx;

	if (sequence & 1u) {	// a block's first frame: what the block carries
		unsigned at = r->gps_block * 5u;

		r->gps_n = at >= r->gps_len ? 0 : r->gps_len - at < 5u ? (uint8_t)(r->gps_len - at) : 5u;
		r->gps_at = (uint8_t)(r->gps_n != 0 ? at : 0);
		if (++r->gps_block >= POSITION_REPEAT_BLOCKS)
			r->gps_block = 0;
	}
	if (r->gps_n == 0)
		return false;
	dstar_slow_data_frame((const uint8_t *)r->gps_line + r->gps_at, r->gps_n, sequence, slow);
	return true;
}
#endif

static void start(const dstar_header_t *header, void *ctx)
{
	dstar_radio_t *r = ctx;
	for (unsigned i = 0; i < 8; i++) {
		uint8_t ch = header ? header->my[i] : ' ';
		STORE(r->source[i], ch >= ' ' && ch <= '~' ? ch : ' ');
	}
	dstar_slow_reset(&r->slow);
#if CONFIG_DSTAR_GPS
	dstar_dprs_reset(&r->dprs);
	position(r, NULL);	// a call says where it is itself, or nothing is known
#endif
	STORE(r->call, (uint8_t)(LOAD(r->call) + 1u));
}

static void slow(const uint8_t data[DSTAR_SLOW_DATA_BYTES], uint8_t index, void *ctx)
{
	dstar_radio_t *r = ctx;
	char text[DSTAR_TEXT_CHARS + 1];
	bool whole = dstar_slow_frame(&r->slow, data, index, text);
#if CONFIG_DSTAR_GPS
	// Simple data: the lines a position comes in. A D-PRS line names its station, and a gateway can send other
	// stations' lines: only the caller's own counts
	uint8_t bytes[5];
	unsigned n = dstar_slow_data(&r->slow, bytes);
	for (unsigned i = 0; i < n; i++) {
		dstar_dprs_pos_t pos;

		if (dstar_dprs_byte(&r->dprs, bytes[i], &pos) &&
		    (pos.call[0] == '\0' || dstar_dprs_from(pos.call, r->source)))
			position(r, &pos);
	}
#endif
	if (!whole)
		return;
	// A call repeats its message in every superframe: it counts once
	uint8_t call = LOAD(r->call);
	if (r->text_call == call && LOAD(r->text_serial) != 0 && memcmp(r->text, text, DSTAR_TEXT_CHARS) == 0)
		return;
	r->text_call = call;
	for (unsigned i = 0; i < DSTAR_TEXT_CHARS; i++)
		STORE(r->text[i], (uint8_t)text[i]);
	uint8_t next = (uint8_t)(LOAD(r->text_serial) + 1u);
	STORE(r->text_serial, next != 0 ? next : 1u);	// (0 is "none yet")
}

uint8_t radio_dstar_text(char out[DSTAR_TEXT_CHARS + 1])
{
	dstar_radio_t *r = radio;
	uint8_t serial = r ? LOAD(r->text_serial) : 0;
	memset(out, 0, DSTAR_TEXT_CHARS + 1);
	if (serial != 0) {
		for (unsigned i = 0; i < DSTAR_TEXT_CHARS; i++)
			out[i] = (char)LOAD(r->text[i]);
		for (unsigned i = DSTAR_TEXT_CHARS; i != 0 && out[i - 1] == ' '; i--)
			out[i - 1] = '\0';
	}
	return serial;
}

static void voice(const uint8_t frame[DSTAR_VOICE_BYTES], void *ctx)
{
	dstar_radio_t *r = ctx;
	put(&r->rx, LOAD(r->call), frame);
}

static void end(void *ctx)
{
	dstar_radio_t *r = ctx;
	STORE(r->ended, LOAD(r->call));
}

static bool tx_voice(uint8_t frame[DSTAR_VOICE_BYTES], void *ctx)
{
	dstar_radio_t *r = ctx;
	bool got = get(&r->tx, LOAD(r->tx_gen), frame);
	if (got && LOAD(cmd_on))
		memcpy(frame, dstar_silence, DSTAR_VOICE_BYTES);	// a command carries no voice
	return got;
}

static void speaker(dstar_radio_t *r, bool on)
{
	if (LOAD(r->speaker) == on)
		return;
	if (audio->speaker_pcm)
		audio->speaker_pcm(on);
	STORE(r->speaker, on);
}

typedef struct {
	const int16_t *mic;
	int16_t *spk;
	dstar_radio_t *radio;
} audio_block_t;

static void encode_mic(dstar_ambe_t *codec, const int16_t *mic, int16_t *spk, uint8_t *raw)
{
	uint16_t requested = mic_gain_step_q8(radio_dstar_mic_gain());
	uint16_t gain = mic_gain_limit_q8(mic, AUDIO_BLOCK_SAMPLES, requested);
	if (gain == 256u) {
		dstar_ambe_encode(codec, mic, raw);
		return;
	}
	// The speaker is silent on TX. Borrow its block; the frame gain cannot clip PCM.
	for (unsigned i = 0; i < AUDIO_BLOCK_SAMPLES; i++)
		spk[i] = fxp_sat16(((int32_t)mic[i] * gain) / 256);
	dstar_ambe_encode(codec, spk, raw);
	memset(spk, 0, AUDIO_BLOCK_SAMPLES * sizeof(*spk));
}

static void codec_block(void *arg)
{
	audio_block_t *b = arg;
	dstar_radio_t *r = b->radio;
	bool sending = LOAD(r->keyed);
	uint8_t gen = sending ? LOAD(r->tx_gen) : LOAD(r->call);
	if (r->sending != sending || r->codec_gen != gen) {
		r->sending = sending;
		r->codec_gen = gen;
		r->codec_debt_us = 0;
		r->rx_recovering = false;
		dstar_ambe_reset(&r->codec);
		r->lead = (audio->speaker_lead_ms + AUDIO_BLOCK_MS - 1u) / AUDIO_BLOCK_MS;
	}
	uint8_t raw[DSTAR_AMBE_BITS], frame[DSTAR_VOICE_BYTES];
	if (sending && LOAD(r->tx_slow))
		return;
	if (!sending && r->rx_recovering && r->codec_debt_us) {
		// Drop expired RX blocks while catching up, then retry during this call.
		get(&r->rx, gen, frame);
		r->codec_debt_us = r->codec_debt_us > PCM_PERIOD_US ? r->codec_debt_us - PCM_PERIOD_US : 0;
		return;
	}
	uint32_t now = board.air->now_us();
	if (sending) {
		if (!b->mic)
			return;
		encode_mic(&r->codec, b->mic, b->spk, raw);
		dstar_ambe_wire_encode(raw, frame);
		put(&r->tx, gen, frame);
	} else {
		if (LOAD(r->rx.head) == LOAD(r->rx.tail) && LOAD(r->ended) == gen)
			return;
		if (!r->rx_recovering)
			speaker(r, true);
		if (r->lead != 0) {
			r->lead--;
			return;
		}
		bool received = get(&r->rx, gen, frame);
		if (received || LOAD(r->ended) != gen)
			dstar_ambe_decode(&r->codec, received && dstar_ambe_wire_decode(frame, raw) ? raw : NULL, b->spk);
	}
	// An interrupt or a costly frame can run late once. Cut only when the codec falls
	// two blocks behind the 20 ms stream, counting time it recovers on faster blocks.
	uint32_t elapsed = board.air->now_us() - now;
	if (elapsed <= PCM_PERIOD_US) {
		uint32_t spare = PCM_PERIOD_US - elapsed;
		r->codec_debt_us = spare < r->codec_debt_us ? r->codec_debt_us - spare : 0;
		if (r->rx_recovering) {
			r->rx_recovering = false;
			speaker(r, true);
		}
	} else if (elapsed - PCM_PERIOD_US < MAX_CODEC_DEBT_US - r->codec_debt_us) {
		r->codec_debt_us += elapsed - PCM_PERIOD_US;
	} else {
		if (sending) {
			STORE(r->tx_slow, true);
		} else {
			r->codec_debt_us = MAX_CODEC_DEBT_US;
			r->rx_recovering = true;
			speaker(r, false);
		}
	}
}

static void pcm(const int16_t *mic, int16_t *spk, void *ctx)
{
	dstar_radio_t *r = ctx;
	memset(spk, 0, AUDIO_BLOCK_SAMPLES * sizeof(*spk));
	audio_block_t b = { mic, spk, r };
#ifdef HAL_VOCODER_WINDOW
	board.vocoder->call_on_stack(codec_block, &b, stack_top);
#else
	codec_block(&b);
#endif
	digital_rx_trim_apply(spk);
#if CONFIG_BEEP
	beep_mix(spk);
#endif
}

static void pause(dstar_radio_t *r)
{
	if (r->streaming) {
		audio->stop();
		r->streaming = false;
	}
	speaker(r, false);
}

static bool callsign(uint8_t dst[8], const char *name)
{
	bool letter = false, digit = false;
	unsigned i = 0;
	memset(dst, ' ', 8);
	while (i < 8 && name[i] && name[i] != ' ') {
		unsigned ch = (unsigned char)name[i];
		if (ch >= 'a' && ch <= 'z')
			ch -= 'a' - 'A';
		if (ch >= 'A' && ch <= 'Z')
			letter = true;
		else if (ch >= '0' && ch <= '9')
			digit = true;
		else
			return false;
		dst[i++] = ch;
	}
	return letter && digit && (name[i] == '\0' || name[i] == ' ');
}

void radio_dstar_init(const hal_audio_t *a)
{
	audio = a;
}

bool radio_dstar_fits(void)
{
	return board.air && audio && board.air->now_us &&
		(air_session_fit(board.air, &dstar_air_mode) & AIR_FIT_RX) != 0;
}

bool radio_dstar_running(void)
{
	return radio != NULL;
}

bool radio_dstar_streaming(void)
{
	return radio && radio->streaming;
}

void radio_dstar_begin(void)
{
	static const dstar_engine_hooks_t hooks = { .rx = { start, voice, end, slow }, .tx_voice = tx_voice,
#if CONFIG_DSTAR_GPS
						    .tx_slow = tx_data,
#endif
	};
	radio_dstar_end();
	if (!radio_dstar_fits())
		return;
#ifdef HAL_VOCODER_WINDOW
	if (!board.vocoder || !board.vocoder->lend_window || !board.vocoder->reclaim_window ||
	    !board.vocoder->call_on_stack)
		return;
	size_t size = 0;
	void *mem = board.vocoder->lend_window(&size);
	if (!mem || ((uintptr_t)mem & 7u) || size < sizeof(*radio) + STACK_BYTES) {
		board.vocoder->reclaim_window();
		return;
	}
	radio = mem;
	stack_top = (void *)(((uintptr_t)mem + size) & ~(uintptr_t)7u);
#else
	radio = &own;
#endif
	memset(radio, 0, sizeof(*radio));
	if (!dstar_engine_open(&radio->engine, board.air, &hooks, radio))
		radio_dstar_end();
}

void radio_dstar_end(void)
{
	if (!radio)
		return;
	dstar_engine_close(&radio->engine);
	pause(radio);
	radio = NULL;
#ifdef HAL_VOCODER_WINDOW
	board.vocoder->reclaim_window();
#endif
}

bool radio_dstar_set_tx_route(const channel_t *channel, uint16_t number)
{
	return radio && dstar_channel_route(number, channel, &radio->header);
}

bool radio_dstar_poll(radio_dstar_view_t *view)
{
	radio_dstar_view_t v = {0};
	dstar_radio_t *r = radio;
	if (r && air_session_tx_state(&r->engine.session) == AIR_TX_IDLE) {
		v.rx = LOAD(r->call) != LOAD(r->ended);
		bool queued = LOAD(r->rx.head) != LOAD(r->rx.tail);
		if (!r->streaming && (v.rx || queued))
			r->streaming = audio->start(pcm, r);
		if (r->streaming && !v.rx && !queued && (!audio->spk_pending || !audio->spk_pending()))
			pause(r);
		v.played = LOAD(r->speaker);
		for (unsigned i = 0; i < 8; i++)
			v.source[i] = LOAD(r->source[i]);
		for (unsigned i = 8; i != 0 && v.source[i - 1] == ' '; i--)
			v.source[i - 1] = '\0';
	}
	if (r && LOAD(r->keyed)) {
		const uint8_t *ur = r->header.ur;
		unsigned first = 0, end = sizeof r->header.ur;
		while (first < end && ur[first] == ' ')
			first++;
		while (end > first && ur[end - 1] == ' ')
			end--;
		memcpy(v.destination, ur + first, end - first);
	}
	bool changed = memcmp(view, &v, sizeof(v)) != 0;
	*view = v;
	return changed;
}

static bool no_tx(void)
{
	return radio && !(radio->engine.session.fit & AIR_FIT_TX);
}

static uint8_t tx_fault(void)
{
	if (radio && LOAD(radio->tx_slow))
		return TXDENY_CPU;
	return TXDENY_NONE;
}

static bool tx_prepare(void)
{
	dstar_radio_t *r = radio;
	char name[CODEPLUG_NAME_LEN + 1];
	if (!r)
		return false;
	codeplug_radio_name(name);
	if (!callsign(r->header.my, name))
		return false;
	pause(r);
	STORE(r->rx.tail, LOAD(r->rx.head));
	STORE(r->tx_gen, (uint8_t)(LOAD(r->tx_gen) + 1u));
	if (!(r->header.flags[0] & DSTAR_FLAG_REPEATER))
		air_session_tx_preamble(&r->engine.session, DSTAR_IDLE_DIBITS, SIMPLEX_ACQUIRE_MS);
	dstar_header_t header = r->header;
	if (LOAD(cmd_on))
		memcpy(header.ur, cmd_ur, sizeof(header.ur));
#if CONFIG_DSTAR_GPS
	// Our position goes with our voice, not with a command to the gateway
	r->gps_block = r->gps_n = 0;
	r->gps_len = own_pos.have && !LOAD(cmd_on) ? (uint8_t)dstar_dprs_encode(r->gps_line, header.my, APRS_TOCALL,
		own_pos.lat, own_pos.lon, own_pos.speed_kmh, own_pos.course, own_pos.alt_m) : 0;
#endif
	return dstar_engine_prime(&r->engine, &header);
}

static bool tx_go(void)
{
	dstar_radio_t *r = radio;
	if (!r || !air_session_tx_go(&r->engine.session))
		return false;
	STORE(r->keyed, true);
	r->streaming = audio->start(pcm, r);
	if (!r->streaming) {
		STORE(r->keyed, false);
		air_session_tx_abort(&r->engine.session);
	}
	return r->streaming;
}

static void tx_stop(void)
{
	if (!radio)
		return;
	pause(radio);
	dstar_engine_stop(&radio->engine);
}

static void tx_abort(void)
{
	if (radio) {
		pause(radio);
		air_session_tx_abort(&radio->engine.session);
	}
}

static uint8_t tx_state(void)
{
	return radio ? (uint8_t)air_session_tx_state(&radio->engine.session) : AIR_TX_IDLE;
}

static void tx_clear(void)
{
	if (!radio)
		return;
	pause(radio);
	STORE(radio->keyed, false);
	STORE(radio->tx_slow, false);
	air_session_tx_clear(&radio->engine.session);
}

const radio_air_ops_t radio_dstar_air = {
	.running = radio_dstar_running, .no_tx = no_tx, .tx_prepare = tx_prepare,
	.tx_go = tx_go, .tx_stop = tx_stop, .tx_abort = tx_abort,
	.tx_state = tx_state, .tx_clear = tx_clear, .tx_fault = tx_fault,
};
#endif
