#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Build the DM-32UV image from build/current (made by tools/build_current.py) with one switch changed at a time and
# record flash and RAM use: logs/ram-matrix/results.txt, one line per build
#     name|make's exit code|flash bytes|RAM bytes|region overflow|first make error|switches
# Each build has its own directory under build/current/build and removes it when done. See docs/ram-report.md.
R=$(cd "$(dirname "$0")/.." && pwd); T=$R/build/current; OUT=$R/logs/ram-matrix; mkdir -p "$OUT"
JOBS=${JOBS:-6}; PAR=${PAR:-3}
# The switches tools/build_current.py passes for its default image
BASE="CONFIG_M17=y CONFIG_MDC1200=y CONFIG_DSTAR=y CONFIG_NET_HTTP=n CONFIG_SFR=n"
one() {
	name=$1; shift
	make -C "$T" -j"$JOBS" BOARD=dm32 CROSS="$R/toolchain/bin/csky-elf-" BUILD=build/t-$name GITVERSION=00000000 GITDIRTY= \
		RFOUNDRY_GIT_TIME=1795417738 RFOUNDRY_PRESET=custom "$@" all > "$OUT/$name.log" 2>&1
	rc=$?
	fl=$(grep -A3 "Memory region" "$OUT/$name.log" | awk '/FLASH:/{print $2}')
	ram=$(grep -A3 "Memory region" "$OUT/$name.log" | awk '/ RAM:/{print $2}')
	ov=$(grep -o "region .[A-Z_]*' overflowed by [0-9]* bytes" "$OUT/$name.log" | sort -u | tr '\n' ';')
	err=$(grep -m1 -o "\*\*\* .*" "$OUT/$name.log" | cut -c1-90)
	echo "$name|$rc|$fl|$ram|$ov|$err|$*" >> "$OUT/results.txt"
	rm -rf "$T/build/t-$name"
}
run() { while [ "$(jobs -r | wc -l)" -ge "$PAR" ]; do sleep 2; done; one "$@" & }
: > "$OUT/results.txt"
run full $BASE
# One switch off
run no-wiresx $BASE CONFIG_YSF_WIRESX=n
run no-m17 $BASE CONFIG_M17=n
run no-dstar $BASE CONFIG_DSTAR=n
run no-mdc $BASE CONFIG_MDC1200=n
run no-aprs $BASE CONFIG_APRS=n CONFIG_MDC1200=n
run no-nxdn $BASE CONFIG_NXDN=n
run no-ysf $BASE CONFIG_YSF=n
run no-p25 CONFIG_M17=y CONFIG_MDC1200=y CONFIG_DSTAR=n CONFIG_NET_HTTP=n CONFIG_SFR=n CONFIG_P25=n
run no-rssi $BASE CONFIG_RSSI_GRAPH=n
run no-t3 $BASE CONFIG_DMR_TRUNK=n
run no-tcp $BASE CONFIG_NET_TCP=n
run no-hotspot $BASE CONFIG_HOTSPOT=n
run no-replay $BASE CONFIG_DMR_REPLAY=n
run no-p25trunk $BASE CONFIG_P25_TRUNK=n
# The two the default image leaves off, turned on
C="CONFIG_M17=y CONFIG_MDC1200=y CONFIG_DSTAR=y"
run plus-http $C CONFIG_NET_HTTP=y CONFIG_SFR=n
run plus-sfr $C CONFIG_NET_HTTP=n CONFIG_SFR=y
run plus-http-sfr $C CONFIG_NET_HTTP=y CONFIG_SFR=y
run no-m17-plus-http CONFIG_M17=n CONFIG_MDC1200=y CONFIG_DSTAR=y CONFIG_NET_HTTP=y CONFIG_SFR=n
run no-m17-plus-sfr CONFIG_M17=n CONFIG_MDC1200=y CONFIG_DSTAR=y CONFIG_NET_HTTP=n CONFIG_SFR=y
run no-m17-plus-http-sfr CONFIG_M17=n CONFIG_MDC1200=y CONFIG_DSTAR=y CONFIG_NET_HTTP=y CONFIG_SFR=y
run no-dstar-plus-http-sfr CONFIG_M17=y CONFIG_MDC1200=y CONFIG_DSTAR=n CONFIG_NET_HTTP=y CONFIG_SFR=y
run no-m17-no-dstar-plus-http-sfr CONFIG_M17=n CONFIG_MDC1200=y CONFIG_DSTAR=n CONFIG_NET_HTTP=y CONFIG_SFR=y
run no-wiresx-plus-http $C CONFIG_YSF_WIRESX=n CONFIG_NET_HTTP=y CONFIG_SFR=n
# The fork's smaller presets
run v-multimode VARIANT=multimode CONFIG_M17=n CONFIG_MDC1200=y CONFIG_DSTAR=n
run v-dmr-fm VARIANT=dmr-fm CONFIG_M17=n CONFIG_MDC1200=y CONFIG_DSTAR=n
wait
sort "$OUT/results.txt"
