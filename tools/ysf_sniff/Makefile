# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (c) 2026 Jeff Gustafson
# ysf_sniff: a YSF (System Fusion) capture analyzer for the host. The front end is p25_sniff's (../p25_sniff/dsp.c);
# the YSF frame codec, receive layer, voice FEC and position message are the firmware's own sources, compiled from
# the firmware tree by path: nothing of them is copied here.
#   make          the tool
#   make check    the self-test: made-up recordings through the tool, the dump compared with what was put in
FW      ?= ../../build/current
DSP     := ../p25_sniff
CC      ?= cc
CFLAGS  ?= -O2 -g
WARN    := -std=gnu99 -Wall -Wextra
FWFLAGS := -I$(FW)/core -I$(FW)/hal -I$(FW)/drivers -I$(DSP) -DCONFIG_YSF=1

FW_YSF  := $(FW)/core/ysf/ysf_frame.c $(FW)/core/ysf/ysf_rx.c $(FW)/core/ysf/ysf_voice.c $(FW)/core/ysf/ysf_gps.c \
           $(FW)/core/dmr/ambe/ambeFec.c $(FW)/core/fec/imbe88.c $(FW)/core/fec/golay.c $(FW)/core/fec/hamming.c
FW_HDRS := $(wildcard $(FW)/core/ysf/*.h) $(wildcard $(FW)/core/air/*.h)

all: ysf_sniff gen_test

ysf_sniff: ysf_sniff.c $(DSP)/dsp.c $(DSP)/dsp.h $(FW_YSF) $(FW_HDRS)
	$(CC) $(WARN) $(CFLAGS) $(FWFLAGS) -o $@ ysf_sniff.c $(DSP)/dsp.c $(FW_YSF) -lm

# The generator also takes the firmware's transmit sequence builder
gen_test: gen_test.c $(FW_YSF) $(FW)/core/ysf/ysf_tx.c $(FW_HDRS)
	$(CC) $(WARN) $(CFLAGS) $(FWFLAGS) -o $@ gen_test.c $(FW_YSF) $(FW)/core/ysf/ysf_tx.c -lm

check: ysf_sniff gen_test check.sh
	sh ./check.sh

clean:
	rm -rf ysf_sniff gen_test out

.PHONY: all check clean
