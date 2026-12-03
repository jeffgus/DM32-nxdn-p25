// SPDX-License-Identifier: MIT
import { test } from "node:test";
import assert from "node:assert/strict";
import { empty, decode, encode, newContact, newChannel } from "../static/js/codeplug/model.js";
import { settingsForWrite } from "../static/js/editor/files.js";
import { KV_ADDR } from "../static/js/codeplug/kv.js";
import { importTable } from "../static/js/codeplug/csv.js";
import { m17Kind } from "../static/js/codeplug/mode_m17.js";

function imageWithList(n, withKey = false) {
	const m = empty();
	for (let i = 1; i <= 64; i++) m.contacts.push(newContact({ id: i, name: "TG" + i, type: "group" }));
	const list = { number: 1, name: "County", contacts: m.contacts.slice(0, n) };
	m.rxLists.push(list);
	m.channels.push(newChannel({ name: "County", mode: "dmr", rxList: list, contact: m.contacts[1] }));
	if (withKey) m.keyring = [{ alg: 0x24, id: 8, key: "AC".repeat(16), flags: 0 }];
	return encode(m);
}

test("restoring a reopened file replaces exactly its P25 overflow, preserving the radio key", () => {
	for (const [source, target] of [[64, 32], [32, 64], [33, 64]]) {
		const m = decode(imageWithList(source));
		const radio = imageWithList(target, true);
		const file = encode(m);
		assert.equal(settingsForWrite(file.bytes, radio.bytes, m, { fromRadio: false, stockAes: false }), null);
		const saved = decode(file);
		assert.equal(saved.channels[0].rxList, saved.rxLists[0]);
		assert.equal(saved.channels[0].contact.id, 2);
		assert.deepEqual(saved.rxLists[0].contacts.map(c => c.id), Array.from({ length: source }, (_, i) => i + 1));
		assert.deepEqual(saved.keyring, decode(radio).keyring);
	}
});

test("same-radio concurrent list changes survive an unrelated edit; unknown target formats reject overflow", () => {
	const m = decode(imageWithList(32));
	const radio = imageWithList(64, true);
	m.channels[0].name = "Rename";
	const file = encode(m);
	settingsForWrite(file.bytes, radio.bytes, m, { fromRadio: true, stockAes: false });
	assert.equal(decode(file).rxLists[0].contacts.length, 64);
	assert.deepEqual(decode(file).keyring, decode(radio).keyring);
	const foreign = decode(imageWithList(64));
	radio.bytes[KV_ADDR + 4] = 2;
	assert.throws(() => settingsForWrite(encode(foreign).bytes, radio.bytes, foreign, { fromRadio: false, stockAes: false }), RangeError);
});

test("M17 service destinations survive CSV import and codeplug writes", () => {
	const csv = (dest) => "Name,Mode,RX Frequency,TX Frequency,M17 Destination\nEcho,M17,433.475,433.475," + dest + "\n";
	const model = empty();
	assert.deepEqual(importTable(model, csv("#parrot"), "channels").problems, []);
	assert.equal(decode(encode(model)).channels[0].params.dest, "#PARROT");
	for (const invalid of ["AB#CD", "##A", "#123456789"]) {
		assert.ok(importTable(empty(), csv(invalid), "channels").problems.length, invalid);
	}
	const warnings = [];
	const report = { warn: (field) => warnings.push(field) };
	m17Kind.validate({}, { can: 0, dest: "#PARROT" }, report);
	m17Kind.validate({}, { can: 0, dest: "A#B" }, report);
	m17Kind.settings.validate({ src: "#PARROT" }, report);
	assert.deepEqual(warnings, ["dest", "src"]);
});
