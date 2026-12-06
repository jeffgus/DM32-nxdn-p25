#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (c) 2026 Jeff Gustafson
# The self-test of ysf_sniff: gen_test writes made-up recordings (every frame built by the firmware's own YSF
# transmit code, Q-prefix call signs only), the lines their dump must contain (out/expect.txt) and the nominal outer
# deviation of each transmission (out/dev.txt). The tool runs on each recording; every expected line is looked for,
# and the measured deviation must be within 2% of what was put in, the clipped recording included.
#
# This proves the tool against the firmware's own understanding of YSF (the same code builds the frames and reads
# them), and its demodulator against a modeled signal. It does not prove either against a real radio.
set -u
cd "$(dirname "$0")" || exit 1
mkdir -p out
./gen_test out || { echo "FAIL: gen_test"; exit 1; }

fails=0
# name, the recording, the tool's arguments
run() {
	name=$1; file=$2; shift 2
	./ysf_sniff "$@" "out/$file" > "out/$name.txt" 2> "out/$name.err"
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

# The deviation, two ways: the mean per level at the symbol centres (the C4FM recordings, whose pulse is a raised
# cosine after the integrate filter) and the shape-free one from the fitted pulse (every recording)
devcheck() {
	name=$1; key=$2; field=$3
	if grep "$key" "out/$name.txt" | awk -v f="$field" '{ print $f + 0 }' | paste - out/dev.txt |
		awk '{ n++; if ($1 < 0.98 * $2 || $1 > 1.02 * $2) bad++ } END { exit !(n == 4 && !bad) }'; then
		echo "ok    $name: $key within 2% in all 4 transmissions"
	else
		echo "FAIL  $name: $key"
		grep "$key" "out/$name.txt"
		fails=$((fails + 1))
	fi
}

run iq240      iq240.u8      --iq-u8 --rate 240000
run iq240_100k iq240_100k.u8 --iq-u8 --rate 240000 --offset 100000
run iq240_clip iq240_clip.u8 --iq-u8 --rate 240000 --offset 100000
run iq240_rrc  iq240_rrc.u8  --iq-u8 --rate 240000 --offset 100000
run fm48       fm48.s16      --fm-s16 --rate 48000

for name in iq240 iq240_100k iq240_clip; do
	devcheck "$name" "deviation_hz:" 3
done
for name in iq240 iq240_100k iq240_clip iq240_rrc; do
	devcheck "$name" "deviation_fit_hz:" 11
done

if grep -q "% of values at full scale" out/iq240_clip.txt &&
   ! grep -q " 0.000% of values at full scale" out/iq240_clip.txt; then
	echo "ok    iq240_clip is clipped ($(grep -o '[0-9.]*% of values at full scale' out/iq240_clip.txt))"
else
	echo "FAIL  iq240_clip is not clipped: the case proves nothing"
	fails=$((fails + 1))
fi

# The summaries of one recording compared with themselves: no differences; and two transmissions that differ
if python3 ./ysf_diff.py out/iq240.txt:1 out/iq240_100k.txt:1 > out/diff_same.txt &&
   grep -q "^no differences in the fields" out/diff_same.txt &&
   python3 ./ysf_diff.py out/iq240.txt:1 out/iq240.txt:2 > out/diff_other.txt &&
   grep -q "data_type" out/diff_other.txt && grep -q "src" out/diff_other.txt && grep -q "dev" out/diff_other.txt; then
	echo "ok    ysf_diff.py: the same transmission twice shows no field differences, two others do"
else
	echo "FAIL  ysf_diff.py"
	fails=$((fails + 1))
fi

if [ "$fails" -ne 0 ]; then
	echo "ysf_sniff self-test: $fails FAILED"
	exit 1
fi
echo "ysf_sniff self-test: all passed (against the firmware's own YSF code and a modeled signal, not a real radio)"
