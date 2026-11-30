#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (c) 2026 Jeff Gustafson
# The self-test of p25_sniff: gen_test writes made-up recordings and the lines their dump must contain
# (out/expect.txt); the tool runs on each recording and every line is looked for in what it prints.
#
# This proves the tool against the firmware's own understanding of P25 (the same code builds the units and reads
# them), and its demodulator against a modeled signal. It does not prove either against a real radio.
set -u
cd "$(dirname "$0")" || exit 1
mkdir -p out
./gen_test out || { echo "FAIL: gen_test"; exit 1; }

fails=0
# name, the tool's arguments, the recording (- for standard input)
run() {
	name=$1; shift
	if [ "$1" = stdin ]; then
		shift
		file=$1; shift
		./p25_sniff "$@" - < "out/$file" > "out/$name.txt" 2> "out/$name.err"
	else
		file=$1; shift
		./p25_sniff "$@" "out/$file" > "out/$name.txt" 2> "out/$name.err"
	fi
	status=$?
	missing=0
	total=0
	while IFS= read -r line; do
		total=$((total + 1))
		if ! grep -qF -- "$line" "out/$name.txt"; then
			missing=$((missing + 1))
			echo "  $name: not in the dump: $line"
		fi
	done < out/expect.txt
	if [ "$status" -ne 0 ] || [ "$missing" -ne 0 ]; then
		echo "FAIL  $name ($missing of $total expected lines missing, exit status $status)"
		fails=$((fails + 1))
	else
		echo "ok    $name ($total expected lines found)"
	fi
}

run iq240         iq240.u8      --iq-u8 --rate 240000
run iq240_inv     iq240_inv.u8  --iq-u8 --rate 240000
run iq1200        iq1200.u8     --iq-u8 --rate 1200000
run fm48          fm48.s16      --fm-s16 --rate 48000
run fm48_inv      fm48_inv.s16  --fm-s16 --rate 48000
run iq240_stdin   stdin iq240.u8 --iq-u8 --rate 240000 --raw --nac 4A7

# The polarity as reported
for name in iq240_inv fm48_inv; do
	if grep -q "inverted in 27 of 27 units" "out/$name.txt"; then
		echo "ok    $name reported as inverted"
	else
		echo "FAIL  $name not reported as inverted in all 27 units"
		fails=$((fails + 1))
	fi
done

# A NAC filter for another system shows nothing
./p25_sniff --iq-u8 --rate 240000 --nac 293 out/iq240.u8 > out/other_nac.txt 2>&1
if grep -q "units: HDU 0, LDU1 0, LDU2 0, TDU 0, TDULC 0, PDU 0, TSDU 0, unknown 0" out/other_nac.txt &&
   grep -q "units of another NAC, not shown: 27" out/other_nac.txt; then
	echo "ok    --nac 293 shows none of the 27 units"
else
	echo "FAIL  --nac 293"
	fails=$((fails + 1))
fi

# The summary: each distinct value once, with its count
./p25_sniff --iq-u8 --rate 240000 --summary out/iq240.u8 > out/summary.txt 2>&1
ok=1
grep -q "00 00 00 00 12 34 74 CB B1  x1 .*group call" out/summary.txt || ok=0
grep -q "06 90 01 38 E3 8E CA AA AB  x1 .*position of the sender (39.999998, -74.999993)" out/summary.txt || ok=0
grep -q "21 90 DE AD BE EF 01 02 03  x1 .*MANUFACTURER-SPECIFIC" out/summary.txt || ok=0
grep -q "0F 00 00 00 00 00 74 CB B1  x1 .*LCO NOT KNOWN" out/summary.txt || ok=0
grep -q "A5 3C  x1 " out/summary.txt || ok=0
grep -q "00 00  x4 " out/summary.txt || ok=0
grep -q "15 2A 00  x1 " out/summary.txt || ok=0
# The second call: its low speed data, and the name read from them, once
grep -q "00 00 00 00 12 34 74 CB B2  x7 .*group call" out/summary.txt || ok=0
grep -q "02 08  x3 " out/summary.txt || ok=0
grep -q '4E 30 43 41 4C 4C 20 20 3C D7  x1 .*"N0CALL"' out/summary.txt || ok=0
if [ "$ok" -eq 1 ]; then
	echo "ok    --summary lists the link control words, the low speed data, the name in them and the packet's SAP"
else
	echo "FAIL  --summary"
	fails=$((fails + 1))
fi

if [ "$fails" -ne 0 ]; then
	echo "p25_sniff self-test: $fails FAILED"
	exit 1
fi
echo "p25_sniff self-test: all passed (against the firmware's own P25 code and a modeled signal, not a real radio)"
