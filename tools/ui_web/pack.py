#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (c) 2026 Jeff Gustafson
"""Put the WebAssembly module into the page as base64, so the page is one file: pack.py PAGE MODULE OUT"""
import base64
import sys

page, module, out = sys.argv[1:4]
with open(page, encoding="utf-8") as f:
    html = f.read()
if html.count('"WASM_BASE64"') != 1:
    sys.exit("the page has no single WASM_BASE64 place")
with open(module, "rb") as f:
    html = html.replace('"WASM_BASE64"', '"' + base64.b64encode(f.read()).decode() + '"')
with open(out, "w", encoding="utf-8") as f:
    f.write(html)
