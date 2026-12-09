// SPDX-License-Identifier: MIT
// Copyright (c) 2026 Jeff Gustafson
// The APRS symbol list of the editor's symbol picker (codeplug/aprssymbols.js): every documented symbol once, each with
// an emoji or an icon of its own, its name in both languages, overlays read as the alternate table.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { APRS_GROUPS, APRS_SYMBOLS, findSymbol, isOverlay, symbolSvg } from "../static/js/codeplug/aprssymbols.js";

// aprs.org symbols/symbolsX.txt: codes with no symbol, and the TNC stream switches
const RESERVED = { "/": "\"123456789DJQz{}|~", "\\": "\"*1234567:=BFGJZ]bpq{}|~" };

test("every documented symbol once, and nothing reserved", () => {
	assert.equal(APRS_SYMBOLS.length, 146);
	for (const table of ["/", "\\"]) {
		const codes = APRS_SYMBOLS.filter((s) => s.table === table).map((s) => s.code);
		assert.equal(new Set(codes).size, codes.length, `${table}: a code twice`);
		for (let c = 0x21; c <= 0x7e; c++) {
			const ch = String.fromCharCode(c);
			assert.equal(codes.includes(ch), !RESERVED[table].includes(ch), `${table}${ch}`);
		}
	}
	assert.equal(new Set(APRS_SYMBOLS.map((s) => s.id)).size, APRS_SYMBOLS.length);
	for (const s of APRS_SYMBOLS) assert.ok(APRS_GROUPS.includes(s.group), `${s.id} group`);
});

test("each symbol has an emoji or an icon, never both", () => {
	let drawn = 0;
	for (const s of APRS_SYMBOLS) {
		const svg = symbolSvg(s);
		assert.ok(!!svg !== !!s.emoji, s.id);
		if (!svg) continue;
		drawn++;
		assert.match(svg, /^<svg xmlns="http:\/\/www\.w3\.org\/2000\/svg" viewBox="0 0 24 24"[^>]*>.*<\/svg>$/s, s.id);
		assert.doesNotMatch(svg, /<script|on\w+=|href|<image|<foreignObject/i, `${s.id}: only drawing elements`);
		for (const tag of ["text", "svg"]) {
			const open = (svg.match(new RegExp(`<${tag}[\\s>]`, "g")) ?? []).length;
			assert.equal(open, (svg.match(new RegExp(`</${tag}>`, "g")) ?? []).length, `${s.id}: <${tag}> closed`);
		}
	}
	assert.equal(drawn, 68);
	assert.equal(symbolSvg(null), null);
});

test("an overlay character reads as the alternate table", () => {
	assert.equal(findSymbol("/", ">").id, "p3e");
	assert.equal(findSymbol("\\", "#").id, "a23");
	assert.equal(findSymbol("S", "#").id, "a23", "digipeater with overlay S");
	assert.equal(findSymbol("7", "&").id, "a26");
	assert.ok(isOverlay("0") && isOverlay("Z") && !isOverlay("a") && !isOverlay("/") && !isOverlay("\\"));
	assert.equal(findSymbol("/", "z"), null, "reserved code");
	assert.equal(findSymbol("a", ">"), null, "a lower-case letter is no overlay");
});

test("every symbol and group is named in both languages", () => {
	for (const [lang, page] of [["es", "codeplug/index.html"], ["en", "en/codeplug/index.html"]]) {
		const html = readFileSync(new URL(`../${page}`, import.meta.url), "utf8");
		const labels = JSON.parse(html.match(/<script type="application\/json" id="i18n">(.*?)<\/script>/s)[1]);
		for (const s of APRS_SYMBOLS) assert.ok(labels[`editor.aprs.sym.${s.id}`], `${lang} ${s.id}`);
		for (const g of APRS_GROUPS) assert.ok(labels[`editor.aprs.group.${g}`], `${lang} ${g}`);
		for (const k of ["pick", "search", "other", "overlay", "table_code", "table_code.help", "none_found"])
			assert.ok(labels[`editor.aprs.${k}`], `${lang} ${k}`);
	}
});
