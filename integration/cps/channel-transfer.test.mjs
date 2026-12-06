// SPDX-License-Identifier: MIT
import assert from "node:assert/strict";
import { test } from "node:test";
import { readFile } from "node:fs/promises";
import { newSystem, setKind } from "../static/js/codeplug/channelmodes.js";
import { empty, decode, encode, newChannel } from "../static/js/codeplug/model.js";
import { CodeplugImage } from "../static/js/codeplug/image.js";
import { FakeCpsRadio } from "../static/js/codeplug/fakecps.js";
import { CpsSerial } from "../static/js/codeplug/transport.js";
import { makeBundle } from "../static/js/flasher/backup.js";
import { zip } from "../static/js/flasher/zip.js";
import { openFile, settingsForWrite } from "../static/js/editor/files.js";
import { holdChannels, planChannelPaste } from "../static/js/editor/channelclipboard.js";

function fixture() {
	const model = empty();
	const system = newSystem(model, 3, "County");
	model.systems.push(system);
	system.fields.ccNac = 0x234;
	system.entries.push({ cls: 0, group: 0, control: true, rxHz: 438000000, txHz: 0, iden: 0, chanNo: 0 });
	for (const [number, kind] of [[15, 2], [48, 3]]) {
		const ch = newChannel({ number, name: kind === 3 ? "County CC" : "P25 Simplex", rxHz: 438000000 });
		model.channels.push(ch);
		setKind(model, ch, kind);
		if (kind === 2) ch.params.rxNac = 0x293;
	}
	return encode(model);
}

test("DM36 P25 channels survive a full backup, a zipped BIN and a programming cable round trip", async (t) => {
	const img = fixture();
	const dump = new Uint8Array(0x1000000).fill(255);
	dump.set(img.bytes, 0x700000);
	const meta = { radio: { board: "dm36", name: "Baofeng DM-36" }, firmware_now: { kind: "rfoundry" } };
	const backup = await makeBundle(meta, [{ file: "data-memory.bin", what: "c7000-data", addr: 0, data: dump, complete: true }]);
	const files = [await openFile("backup.zip", backup), await openFile("codeplug.zip", await zip([{ name: "DM36.bin", data: img.bytes }])), await openFile("codeplug.bin", img.bytes)];
	const fake = new FakeCpsRadio({ board: "Baofeng DM-36", base: 0x700000, end: 0xE00000, cable: true, image: CodeplugImage.blank().bytes });
	const tr = new CpsSerial(fake.stream(), { cable: true });
	t.after(() => tr.close());
	const catalog = JSON.parse(await readFile(new URL("../data/radios.json", import.meta.url)));
	const identified = await tr.identify(catalog.radios);
	assert.equal(identified.radio.id, "dm36");
	assert.equal(identified.radio.codeplug.end, 0xE00000);
	for (const f of files) {
		assert.equal(f.kind, "image");
		const model = decode(f.image);
		const have = await tr.read({ iddb: false }), want = encode(model);
		assert.equal(settingsForWrite(want.bytes, have.bytes, model, { fromRadio: false }), null);
		const result = await tr.write(want, have);
		await tr.verify(want, result.plan);
		const stored = decode(await tr.read({ iddb: false }));
		assert.deepEqual(stored.channels.map(ch => [ch.number, ch.kind]), [[15, 2], [48, 3]]);
		assert.equal(stored.channels[0].params.rxNac, 0x293);
		assert.equal(stored.channels[1].system, stored.systems[0]);
		assert.equal(stored.systems[0].entries[0].rxHz, 438000000);
		assert.equal(stored.systems[0].fields.ccNac, 0x234);
	}
});

test("insertion next to sparse and final slots preserves records and links", () => {
	for (const after of [false, true]) {
		const model = empty();
		model.channels = [4, 301, 1024].map(number => newChannel({ number, name: String(number) }));
		const last = model.channels.at(-1);
		model.zones.push({ name: "Local", channels: [last] });
		const clip = holdChannels([newChannel({ name: "New" })], false);
		const inserted = planChannelPaste(model, clip, last, after)();
		assert.deepEqual(model.channels.map(x => x.number), [4, 301, 1023, 1024]);
		assert.equal(model.channels[after ? 3 : 2], inserted);
		assert.equal(model.zones[0].channels[0], last);
		assert.deepEqual(decode(encode(model)).zones[0].channels.map(x => x.name), ["1024"]);
	}
});
