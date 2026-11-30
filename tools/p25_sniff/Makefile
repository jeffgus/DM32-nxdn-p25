# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (c) 2026 Jeff Gustafson
# p25_sniff: a P25 Phase 1 capture analyzer for the host (docs/p25-capture.md). The P25 units, their fields and
# their FEC are the firmware's own sources, compiled from the firmware tree by path: nothing of it is copied here.
#   make          the tool
#   make check    the self-test: made-up recordings through the tool, the dump compared with what was put in
FW      ?= ../../build/current
CC      ?= cc
CFLAGS  ?= -O2 -g
WARN    := -std=gnu99 -Wall -Wextra
FWFLAGS := -I$(FW)/core -I$(FW)/hal -I$(FW)/drivers -DCONFIG_P25=1 -DCONFIG_P25_TRUNK=1 -DCONFIG_AIR_AES=0

FW_FEC  := $(wildcard $(FW)/core/fec/*.c)
FW_P25  := $(FW)/core/p25/p25_unit.c $(FW)/core/p25/p25_tsbk.c $(FW)/core/p25/p25_lsd.c
FW_HDRS := $(wildcard $(FW)/core/p25/*.h) $(wildcard $(FW)/core/fec/*.h) $(wildcard $(FW)/core/air/*.h)

all: p25_sniff

p25_sniff: p25_sniff.c dsp.c dsp.h $(FW_P25) $(FW_FEC) $(FW_HDRS)
	$(CC) $(WARN) $(CFLAGS) $(FWFLAGS) -o $@ p25_sniff.c dsp.c $(FW_P25) $(FW_FEC) -lm

# The generator also takes the firmware's transmit side for the voice call (p25_call.c, which pulls in p25_rx.c)
FW_TX   := $(FW)/core/p25/p25_call.c $(FW)/core/p25/p25_rx.c
gen_test: gen_test.c $(FW_P25) $(FW_TX) $(FW_FEC) $(FW_HDRS)
	$(CC) $(WARN) $(CFLAGS) $(FWFLAGS) -o $@ gen_test.c $(FW_P25) $(FW_TX) $(FW_FEC) -lm

check: p25_sniff gen_test check.sh
	sh ./check.sh

clean:
	rm -rf p25_sniff gen_test out

.PHONY: all check clean
