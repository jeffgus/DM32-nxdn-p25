#!/usr/bin/env python3
"""Install the compact DM-32UV portrait UI on the prepared RadioFoundry tree.

All anchors must be unique; a changed upstream layout fails closed during the build.
The original compact-display, dual-watch, Large Text and non-voice paths remain available.
"""
from pathlib import Path
import sys


def replace(source, before, after):
    if source.count(before) != 1:
        raise RuntimeError(f"Portrait UI anchor is missing or ambiguous: {before[:100]!r}")
    return source.replace(before, after, 1)


def insert_before(source, anchor, new):
    return replace(source, anchor, new + anchor)


def apply(tree):
    path = tree / "core/ui/ui_screens.c"
    s = path.read_text()
    s = insert_before(s, '#include "ui_svc.h"', '#include "ui_nav.h"\n')
    s = insert_before(s, 'static void draw_last_heard(const radio_view_t *v, const ui_state_t *s, int y)', r'''// Use the existing DMR recent list, without enlarging any radio view or duplicating its history.
static int draw_dmr_recent(const radio_view_t *v, const ui_state_t *s, int y)
{
	const font_t *f = ui_layout.small;
	int w = gfx_width();
	if (w < 200 || gfx_height() < 300)
		return y;
	char who[32], right[32], fit[40];
	sbuf_t b;
	for (uint8_t i = 0; i < ui_recent_count() && y + f->h <= ui_layout.hint_y; i++) {
		const ui_recent_t *r = ui_recent_get(i);
		if (!r || (!r->out && v->state == RS_RX && r->src == v->dmr.call.src && r->dst == v->dmr.call.dst))
			continue;
		sb_init(&b, who, sizeof who);
		if (r->out)
			sb_str(&b, GLYPH_ARROW);
		if (r->name[0])
			sb_str(&b, r->name);
		else
			sb_u32(&b, r->out ? r->dst : r->src, 1);
		sb_init(&b, right, sizeof right);
		sb_str(&b, r->group ? "TG " : "PC ");
		sb_u32(&b, r->dst, 1);
		sb_chr(&b, ' ');
		sb_age(&b, s->now_ms - r->ms);
		gfx_text_fit(f, right, w - 7 * f->w, fit, sizeof fit);
		int rw = gfx_text_width(f, fit);
		gfx_text(f, w - rw, y, fit, ui_col.dim);
		gfx_text_fit(f, who, w - rw - f->w, fit, sizeof fit);
		gfx_text(f, 0, y, fit, ui_col.fg);
		y += f->h + 2;
	}
	return y;
}

''')
    anchor = 'static void draw_last_heard(const radio_view_t *v, const ui_state_t *s, int y)\n{'
    s = replace(s, anchor, anchor + '\n\tif (draw_dmr_recent(v, s, y) != y)\n\t\treturn;')
    anchor = '\t\tdraw_meter(0, y + L->small->h / 4, w - tw - L->small->w, L->small->h / 2, dbm);\n\t}'
    s = replace(s, anchor, anchor[:-3] + '\n' + '''
		y += L->small->h + 2;
	}
	if (w >= 200 && gfx_height() >= 300 && y + 2 + L->small->h <= L->hint_y) {
		gfx_hline(0, y, w, ui_col.line);
		draw_dmr_recent(v, s, y + 2);
	}''')
    s = insert_before(s, 'static void draw_tx(const radio_view_t *v, const ui_state_t *s)', r'''#if CONFIG_DMR || CONFIG_YSF
static bool portrait_calls(void)
{
	return gfx_width() >= 200 && gfx_height() >= 300;
}

static int digital_freq(const radio_view_t *v, int y, bool tx)
{
	char buf[32];
	sbuf_t b;
	sb_init(&b, buf, sizeof buf);
	sb_freq(&b, tx ? v->ch.tx_hz : v->ch.rx_hz);
	sb_str(&b, " MHz");
	const font_t *f = gfx_text_width(ui_layout.large, buf) <= gfx_width() ? ui_layout.large : ui_layout.medium;
	return call_line(f, y, buf, tx ? ui_col.tx : ui_col.fg) + 3;
}

static int digital_timer(const radio_view_t *v, int y)
{
	char buf[32];
	sbuf_t b;
	sb_init(&b, buf, sizeof buf);
	uint32_t elapsed = v->tx_elapsed_ms / 1000u;
	if (v->tot_s) {
		sb_str(&b, "TOT ");
		sb_u32(&b, elapsed < v->tot_s ? v->tot_s - elapsed : 0, 1);
		sb_str(&b, "s");
	} else
		sb_mmss(&b, elapsed);
	return call_line(ui_layout.large, y, buf, ui_col.tx) + 3;
}
#endif

#if CONFIG_YSF
// Only three compact recent records, tracked on the UI task even while a menu is open.
#define YSF_RECENT_N 3
static ui_ysf_recent_t ysf_recent[YSF_RECENT_N];
static uint8_t ysf_recent_n;

uint8_t ui_ysf_recent_count(void) { return ysf_recent_n; }
const ui_ysf_recent_t *ui_ysf_recent_get(uint8_t i)
{
	return i < ysf_recent_n ? &ysf_recent[i] : NULL;
}

void ui_ysf_recent_update(const radio_view_t *v, uint32_t now)
{
	if (v->ch.mode != RADIO_MODE_YSF || v->state != RS_RX ||
	    !(v->ysf.flags & RADIO_YSF_RX) || !v->ysf.src[0])
		return;
	uint8_t i = 0;
	while (i < ysf_recent_n && (strcmp(ysf_recent[i].call, v->ysf.src) || ysf_recent[i].dg != v->ysf.dgid))
		i++;
	if (i == ysf_recent_n && ysf_recent_n < YSF_RECENT_N)
		ysf_recent_n++;
	if (i >= YSF_RECENT_N)
		i = YSF_RECENT_N - 1;
	memmove(&ysf_recent[1], &ysf_recent[0], i * sizeof ysf_recent[0]);
	ui_ysf_recent_t *r = &ysf_recent[0];
	memcpy(r->call, v->ysf.src, sizeof r->call);
	r->call[sizeof r->call - 1] = '\0';
	r->dg = v->ysf.dgid;
	r->ms = now;
}

static void draw_ysf_recent(const ui_state_t *s, int y)
{
	const font_t *f = ui_layout.small;
	int w = gfx_width();
	char right[32], fit[32];
	sbuf_t b;
	for (uint8_t i = 0; i < ysf_recent_n && y + f->h <= ui_layout.hint_y; i++) {
		const ui_ysf_recent_t *r = &ysf_recent[i];
		sb_init(&b, right, sizeof right);
		sb_str(&b, "DG ");
		sb_u32(&b, r->dg, 2);
		sb_chr(&b, ' ');
		sb_age(&b, s->now_ms - r->ms);
		gfx_text_fit(f, right, w - 8 * f->w, fit, sizeof fit);
		int rw = gfx_text_width(f, fit);
		gfx_text(f, w - rw, y, fit, ui_col.dim);
		gfx_text_fit(f, r->call, w - rw - f->w, fit, sizeof fit);
		gfx_text(f, 0, y, fit, ui_col.fg);
		y += f->h + 2;
	}
}

static void draw_ysf_portrait(const radio_view_t *v, const ui_state_t *s)
{
	const ui_layout_t *L = &ui_layout;
	int w = gfx_width();
	bool tx = v->state == RS_TX, rx = v->state == RS_RX && (v->ysf.flags & RADIO_YSF_RX);
	char buf[48];
	sbuf_t b;
	gfx_clear(ui_col.bg);
	int y = ui_draw_top(v, s, v->vfo ? "VFO" : NULL, v->vfo ? NULL : v->zone_name) + 2;
	if (!v->vfo)
		y = call_line(L->medium, y, v->ch.name, ui_col.fg);
	y = digital_freq(v, y, tx);
	sb_init(&b, buf, sizeof buf);
	sb_str(&b, rx ? (v->ysf.src[0] ? v->ysf.src : "Receiving") : v->ysf.talk);
	sb_str(&b, " DG-ID ");
	sb_u32(&b, rx ? v->ysf.dgid : v->ysf.tx_dgid, 2);
	y = call_line(L->medium, y, buf, rx ? ui_col.rx : ui_col.fg);
	sb_init(&b, buf, sizeof buf);
	uint8_t dt = rx ? v->ysf.dt : v->ysf.tx_dt;
	sb_str(&b, dt == YSF_DT_VD_MODE1 ? "V/D-1" : dt == YSF_DT_VD_MODE2 ? "DN" :
		dt == YSF_DT_DATA_FR ? "Data" : "VW");
	sb_chr(&b, ' ');
	sb_str(&b, ui_power_name(v->power, v->ch.tx_hz));
	sb_str(&b, (v->ysf.flags & RADIO_YSF_NARROW) ? " 6.25k" : " 12.5k");
	y = call_line(L->small, y, buf, ui_col.dim) + 2;
	if (rx && y + L->small->h <= L->hint_y) {
		sb_init(&b, buf, sizeof buf);
		sb_i32(&b, v->rssi_dbm);
		sb_str(&b, " dBm");
		int tw = gfx_text_width(L->small, buf);
		gfx_text(L->small, w - tw, y, buf, ui_col.fg);
		draw_meter(0, y + L->small->h / 4, w - tw - L->small->w, L->small->h / 2, v->rssi_dbm);
		y += L->small->h + 2;
		if (v->ysf.dest[0]) {
			sb_init(&b, buf, sizeof buf);
			sb_str(&b, "To ");
			sb_str(&b, v->ysf.dest);
			y = call_line(L->small, y, buf, ui_col.dim);
		}
	} else if (tx)
		y = digital_timer(v, y);
	if (y + 2 + L->small->h <= L->hint_y) {
		gfx_hline(0, y, w, ui_col.line);
		draw_ysf_recent(s, y + 2);
	}
	ui_draw_banner(s);
	ui_draw_bottom(s, tx ? TR(CALL_HINT_RELEASE_PTT, "Release PTT to stop") : home_hint(v, s));
}
#endif

#if CONFIG_DMR
static bool draw_dmr_portrait_tx(const radio_view_t *v, const ui_state_t *s)
{
	const radio_dmr_view_t *d = &v->dmr;
	if (!portrait_calls() || v->ch.mode != RADIO_MODE_DMR || d->state != RDMR_TX)
		return false;
	const ui_layout_t *L = &ui_layout;
	char buf[64];
	sbuf_t b;
	gfx_clear(ui_col.bg);
	int y = ui_draw_top(v, s, v->vfo ? "VFO" : NULL, v->vfo ? NULL : v->zone_name) + 2;
	if (!v->vfo)
		y = call_line(L->medium, y, v->ch.name, ui_col.fg);
	y = digital_freq(v, y, true);
	sb_init(&b, buf, sizeof buf);
	sb_target_alts(&b, d->target_id, d->target_private, d->target_name, "");
	y = call_line(L->medium, y, buf, ui_col.fg);
	sb_init(&b, buf, sizeof buf);
	sb_str(&b, "TS");
	sb_u32(&b, d->ts, 1);
	sb_str(&b, " CC");
	sb_u32(&b, d->cc, 1);
	sb_chr(&b, ' ');
	sb_str(&b, ui_power_name(v->power, v->ch.tx_hz));
	if (d->rmo)
		sb_str(&b, " RPT");
	if (d->privacy)
		sb_str(&b, " ENC");
	y = call_line_marked(L->small, y, buf, ui_col.dim, ui_voice_lock_for_tx(v));
	y = digital_timer(v, y);
	if (y + 2 + L->small->h <= L->hint_y) {
		gfx_hline(0, y, gfx_width(), ui_col.line);
		draw_dmr_recent(v, s, y + 2);
	}
	ui_draw_banner(s);
	ui_draw_bottom(s, TR(CALL_HINT_RELEASE_PTT, "Release PTT to stop"));
	return true;
}
#endif

''')
    a = 'static void draw_tx(const radio_view_t *v, const ui_state_t *s)\n{'
    s = replace(s, a, a + '\n#if CONFIG_DMR\n\tif (draw_dmr_portrait_tx(v, s))\n\t\treturn;\n#endif')
    a = '\tif (v->state == RS_TX && !v->tx_auto && !v->aprs_tx && !sending_data(v) && !v->hotspot) {'
    s = insert_before(s, a, '''#if CONFIG_YSF
	if (portrait_calls() && v->ch.mode == RADIO_MODE_YSF && !v->hotspot && !v->tx_auto && !v->aprs_tx &&
	    !s->entry && !s->large_text && v->state != RS_TX_DENIED) {
		draw_ysf_portrait(v, s);
		return;
	}
#endif
''')
    path.write_text(s)

    path = tree / "core/ui/ui_screens.h"
    s = path.read_text()
    a = 'void ui_draw_home(const radio_view_t *v, const ui_state_t *s);'
    s = replace(s, a, a + '''
#if CONFIG_YSF
typedef struct {
	uint32_t ms;
	char call[YSF_CALLSIGN_LEN + 1];
	uint8_t dg;
} ui_ysf_recent_t;
void ui_ysf_recent_update(const radio_view_t *v, uint32_t now);
uint8_t ui_ysf_recent_count(void);
const ui_ysf_recent_t *ui_ysf_recent_get(uint8_t i);
#endif''')
    path.write_text(s)

    path = tree / "core/ui/ui_app.c"
    s = path.read_text()
    a = '#if CONFIG_DMR\n\trecent_update(v);'
    s = insert_before(s, a, '#if CONFIG_YSF\n\tui_ysf_recent_update(v, now);\n#endif\n')
    path.write_text(s)

    path = tree / "core/ui/ui_menus.c"
    s = path.read_text()
    a = 'static uint16_t recent_count(void) { return ui_recent_count(); }'
    s = replace(s, a, '''static uint16_t recent_count(void)
{
#if CONFIG_YSF
	if (ui_view()->ch.mode == RADIO_MODE_YSF)
		return ui_ysf_recent_count();
#endif
	return ui_recent_count();
}''')
    a = 'static bool recent_target(uint16_t i, ui_target_t *t)\n{'
    s = replace(s, a, a + '\n#if CONFIG_YSF\n\tif (ui_view()->ch.mode == RADIO_MODE_YSF)\n\t\treturn false;\n#endif')
    a = 'static void recent_item(uint16_t i, ui_item_t *it)\n{'
    s = replace(s, a, a + '''
#if CONFIG_YSF
	if (ui_view()->ch.mode == RADIO_MODE_YSF) {
		const ui_ysf_recent_t *yr = ui_ysf_recent_get((uint8_t)i);
		if (!yr)
			return;
		str_copy(it->label, sizeof it->label, yr->call);
		sbuf_t b;
		sb_init(&b, it->value, sizeof it->value);
		sb_str(&b, "DG ");
		sb_u32(&b, yr->dg, 2);
		sb_chr(&b, ' ');
		sb_age(&b, ui_st.now_ms - yr->ms);
		return;
	}
#endif''')
    a = 'static void recent_context(uint16_t i)\n{'
    s = replace(s, a, a + '\n#if CONFIG_YSF\n\tif (ui_view()->ch.mode == RADIO_MODE_YSF)\n\t\treturn;\n#endif')
    a = 'static const ui_scr_def_t recent_screen = {'
    s = insert_before(s, a, '''static const char *recent_hint(void)
{
#if CONFIG_YSF
	if (ui_view()->ch.mode == RADIO_MODE_YSF)
		return TR(HINT_BACK, "Back");
#endif
	return TR(RECENT_HINT, "PTT talk  # more  Back");
}

''')
    a = '.name = "recent", .flags = SF_LIST | SF_FIELD, .prefix = TRN(TITLE_RECENT, "Recent"),'
    s = replace(s, a, a.replace('SF_LIST | SF_FIELD', 'SF_LIST | SF_FIELD | SF_HINT_FN'))
    s = replace(s, '.hint = TRN(RECENT_HINT, "PTT talk  # more  Back"),', '.hint_fn = recent_hint,')
    path.write_text(s)

    path = tree / "tests/host/uiSim.c"
    s = path.read_text()
    a = '\t{ "rx_db48", "rx:9995599,91,g" },'
    s = replace(s, a, a + '''
#if CONFIG_YSF
	{ "ysf_portrait_idle", "dlmode:ysf" },
	{ "ysf_portrait_rx", "dlmode:ysf ysfrx:EA5XYZ" },
	{ "ysf_portrait_tx", "dlmode:ysf pttdown" },
#endif''')
    path.write_text(s)
    path = tree / "tests/host/uiFlowTest.c"
    s = path.read_text()
    # Recent retains the caller after RX; compact screens are still allowed to hide the list.
    s = replace(s, 'screen=home hides=K1ABC', 'screen=home')
    path.write_text(s)


if __name__ == "__main__":
    apply(Path(sys.argv[1]))
