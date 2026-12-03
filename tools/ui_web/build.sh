#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (c) 2026 Jeff Gustafson
# The firmware's UI simulator as a web page: out/ui_sim.wasm, and out/index.html with the module inside it (one file
# that opens anywhere). Needs clang with the wasm32 target, lld, and wasi-libc (Fedora: wasi-libc-devel and
# wasi-libc-static; Ubuntu: wasi-libc), and the firmware tree in build/current with its host tests' generated files
# (make -C build/current/tests/host uiSimAll).
set -eu
cd "$(dirname "$0")"
FW=${FW:-../../build/current}
T=$FW/tests/host
# Fedora keeps wasi-libc in a sysroot of its own, Debian and Ubuntu (package wasi-libc) under /usr
if [ -n "${SYSROOT:-}" ] || [ -d /usr/wasm32-wasi ]; then
	SYSROOT=${SYSROOT:-/usr/wasm32-wasi}
	LIB=$SYSROOT/lib/wasm32-wasi
	SYSFLAG="--sysroot=$SYSROOT"
else
	LIB=/usr/lib/wasm32-wasi
	SYSFLAG="-isystem /usr/include/wasm32-wasi"
fi
# The simulator's own source list and switches, from its makefile: uiSimAll without its main and its PNG writer
LINE=$(make -s -C "$T" -n -W uiSim.c uiSimAll | grep -- '-o uiSimAll')
SRCS=$(printf '%s\n' "$LINE" | tr ' ' '\n' | grep -E '\.c$' | grep -v -E '^uiSim\.c$|ui_png\.c$' | sed "s|^|$T/|")
DEFS=$(printf '%s\n' "$LINE" | grep -o -E "'-D[^']*'|-D[^ ]+" | tr '\n' ' ')
mkdir -p out
eval clang --target=wasm32-wasi -Wno-deprecated $SYSFLAG -O2 -std=gnu99 -Wall -Wextra \
	-Wno-unused-parameter -I"$(pwd)/include" -I"$FW/core" -I"$FW/hal" -I"$T" -I"$T/out/gen" $DEFS \
	-nostartfiles -nodefaultlibs -Wl,--no-entry -Wl,--strip-all -o out/ui_sim.wasm \
	web_main.c rt.c $SRCS "$LIB/crt1-reactor.o" -L"$LIB" -lc -lm
[ -f index.html ] && python3 pack.py index.html out/ui_sim.wasm out/index.html
ls -l out/
