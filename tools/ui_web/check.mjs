// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (c) 2026 Jeff Gustafson
// Runs the WebAssembly simulator under Node as the page does and writes the screen as raw RGB, for check.sh to
// compare with the native simulator's picture: node check.mjs MODULE GEOM "SCRIPT" OUT.rgb
import fs from "node:fs";
const [file, geom, script, out] = process.argv.slice(2);
let mem;
const wasi = {
	environ_get: () => 0,
	environ_sizes_get: (n, size) => { const v = new DataView(mem.buffer); v.setUint32(n, 0, true); v.setUint32(size, 0, true); return 0; },
	clock_time_get: (id, prec, at) => { new DataView(mem.buffer).setBigUint64(at, 0n, true); return 0; },
	fd_close: () => 0,
	fd_prestat_get: () => 8,	// EBADF: no directories
	fd_prestat_dir_name: () => 8,
	fd_seek: () => 70,
	fd_write: (fd, iov, n, done) => {
		const v = new DataView(mem.buffer);
		let total = 0;
		for (let i = 0; i < n; i++)
			total += v.getUint32(iov + 8 * i + 4, true);
		v.setUint32(done, total, true);
		return 0;
	},
	proc_exit: (code) => { throw new Error("exit " + code); },
	random_get: (at, n) => { new Uint8Array(mem.buffer, at, n).fill(0); return 0; },
};
const { instance } = await WebAssembly.instantiate(fs.readFileSync(file), { wasi_snapshot_preview1: wasi });
const x = instance.exports;
mem = x.memory;
x._initialize();
const put = (s) => {
	const b = new TextEncoder().encode(s);
	if (b.length >= x.web_script_size())
		throw new Error("script too long");
	const at = x.web_script();
	new Uint8Array(mem.buffer, at, b.length + 1).set([...b, 0]);
};
const text = (at) => { const u = new Uint8Array(mem.buffer, at, 256); return new TextDecoder().decode(u.subarray(0, u.indexOf(0))); };
put(geom);
if (!x.web_reset())
	throw new Error("no geometry " + geom);
put(script);
if (!x.web_run()) {
	console.log("FAIL " + text(x.web_err()));
	process.exit(1);
}
x.web_draw();
const w = x.web_width(), h = x.web_height();
const px = new Uint8Array(mem.buffer, x.web_pixels(), w * h * 4);
const rgb = Buffer.alloc(w * h * 3);
for (let i = 0; i < w * h; i++)
	rgb.set(px.subarray(i * 4, i * 4 + 3), i * 3);
fs.writeFileSync(out, rgb);
console.log(`${w}x${h} at ${x.web_now()} ms`);
