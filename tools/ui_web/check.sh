#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (c) 2026 Jeff Gustafson
# The WebAssembly simulator against the native one (uiSimAll): the same scripts must give the same picture, pixel
# for pixel. Needs node and python3 with Pillow.
set -eu
cd "$(dirname "$0")"
FW=${FW:-../../build/current}
SIM=$FW/tests/host/uiSimAll
GEOM=240x320i10x5
make -s -C "$FW/tests/host" uiSimAll
./build.sh >/dev/null
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
fails=0
while IFS= read -r script; do
	node check.mjs out/ui_sim.wasm "$GEOM" "$script" "$tmp/w.rgb" >/dev/null
	"$SIM" --geom "$GEOM" --scale 1 --script "$script" --out "$tmp/n.png" >/dev/null
	if python3 -c "
import sys
from PIL import Image
sys.exit(0 if Image.open(sys.argv[1]).convert('RGB').tobytes() == open(sys.argv[2], 'rb').read() else 1)
" "$tmp/n.png" "$tmp/w.rgb"; then
		echo "ok    same picture: '$script'"
	else
		echo "FAIL  different picture: '$script'"
		fails=$((fails + 1))
	fi
done <<'SCRIPTS'

ok
ok 5 ok down down down
allmodes netdefs net:bm linkkey 3 1
allmodes dlmode:dstar net:ds linkkey
allmodes dlmode:ysf wxnode:on linkkey wait:3000
allmodes dlmode:m17 quick down ok
allmodes netdefs dlmode:p25 net:air linkkey
SCRIPTS
[ "$fails" -eq 0 ] && echo "ui_web: the page's simulator draws what the native simulator draws"
exit "$fails"
