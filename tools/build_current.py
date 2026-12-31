#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (c) 2026 lyra XE1POC
"""Build the DM-32UV firmware: RadioFoundry at a pinned public commit plus the patches in integration/current (the DM32
fork: mode row with AM, extended RX, digital monitor on P25/NXDN, AES-256 for P25/NXDN). Never opens a radio and never
fetches the AMBE codec.

    python3 tools/build_current.py [--tree build/current] [--cross PREFIX] [--jobs N]
                                   [--lang zh fr] [--default-lang zh]

The image is TREE/build/dm32/rfoundry_dm32.bin; package it with TREE/tools/release.py.
"""
import argparse
import os
import shutil
from pathlib import Path
import subprocess
import tempfile
import shlex

ROOT = Path(__file__).resolve().parents[1]
PIN = 'e89121e97a314f0ddd0475f848713ba10710d7db'
UPSTREAM = 'https://github.com/RadioFoundry/RadioFoundry.git'
PATCH_DIR = ROOT / 'integration/current'
VARIANT_DIR = ROOT / 'integration/variants'
RELEASE_VARIANTS = ('full', 'multimode', 'dmr-fm')
SIGNAL_MODULES = {'monitor-scan': 'MONITOR_SCAN', 'cw': 'CW'}
OPTIONAL_MODULES = {
	'aprs': 'APRS', 'dstar': 'DSTAR', 'm17': 'M17', 'mdc1200': 'MDC1200',
	'nxdn': 'NXDN', 'p25': 'P25', 'rssi-graph': 'RSSI_GRAPH', 'ysf': 'YSF',
	**SIGNAL_MODULES, 'satellite': 'SATELLITE_TLE',
}
EXPERIMENTAL_MODULES = {'monitor-scan': 'MONITOR_SCAN', 'cw': 'CW', 'satellite': 'SATELLITE_TLE'}
# UI catalogs that have a CONFIG_LANG_<CODE> switch. English is always built in and needs no switch.
LANGUAGES = {'es': 'ES', 'it': 'IT', 'fr': 'FR', 'zh': 'ZH'}
LANGUAGE_CODES = ('en', *LANGUAGES)


def language_codes(value):
	"""One --lang word: a code or several codes separated by commas or spaces."""
	codes = [code for code in value.replace(',', ' ').split() if code]
	if not codes:
		raise argparse.ArgumentTypeError('expected a language code: ' + ', '.join(LANGUAGE_CODES))
	unknown = [code for code in codes if code not in LANGUAGE_CODES]
	if unknown:
		raise argparse.ArgumentTypeError('unknown language %s: choose from %s'
		                                 % (', '.join(unknown), ', '.join(LANGUAGE_CODES)))
	return codes


PATCHES = (
	'base.patch', 'channel-aes-ysf.patch', 'vfo-rx-bands.patch', 'ysf-tx-pcm.patch',
	'ysf-vfo-identity.patch',
	'vfo-digital.patch',
	'dmr-motorola-privacy.patch',
	'digital-repeater-interop.patch',
	'ysf-dn-narrow.patch',
	'ysf-group-dest.patch',
	'ysf-callsign-fich.patch',
	'fast-scan.patch',
	'unified-tx-splash.patch',
	'radiofoundry-660-audio-fifo.patch',
	# MDC-1200 ID on FM channels (the firmware, then the web editor); off unless CONFIG_MDC1200=y
	'mdc1200-ptt-id.patch',
	'mdc1200-decode.patch',
	'mdc1200-editor.patch',
	# Per-channel FM squelch, including an explicit always-open level 0
	'channel-squelch.patch',
	# Bulk Edit RX Only: apply to every selected row and close without a false Boolean error
	'rxonly-bulk-edit.patch',
	# Bulk Edit: keep Field and Value in labelled form rows, not underneath their selectors
	'bulk-edit-dialog.patch',
	# Quick menu: NAC/RAN/DG-ID and talk group/destination selectors on P25, NXDN and YSF channels
	'quick-digital-selectors.patch',
	# Host tests: the VFO AES flows need CONFIG_AIR_AES (the NoColor build has no air modes)
	'nocolor-aes-flows.patch',
	# DMR: channel-local recent activity, TX hang time, and correct burst-F PI for ARC4/AES late entry
	'dmr-activity-hang-late-entry.patch',
	# Tools: independent, persistent zone-scan dwell; FM 50 ms, digital at least 75 ms
	'zone-scan-speed.patch',
	# DMR scan: discard an unsynchronized carrier after 450 ms; valid sync keeps full late-entry time
	'dmr-scan-probe-speed.patch',
	# Air band AM: use stock's AM audio gain instead of FM's word, and restore FM on exit
	'am-airband-af-gain.patch',
	# P25: alternate the IMBE frame-sync bit through LDU1/LDU2, before FEC and AES
	'p25-imbe-sync.patch',
	# Zone scan: empty digital channels advance after 50 ms; signal probes stay unchanged
	'zone-digital-scan-50ms.patch',
	# Zone scan: 25 ms settle and empty-channel dwell; VFO and dual watch keep their timing
	'zone-scan-25ms.patch',
	# P25/YSF VW: calibrate the software IMBE microphone input to the reference encoder's level
	'p25-tx-voice-level.patch',
	# RadioFoundry #856: dual-watch DMR row fits the full color code beside the PTT pill
	'radiofoundry-856-dual-watch.patch',
	# NXDN dual watch: retain independent digital-monitor latches across same-mode retunes
	'nxdn-dual-monitor.patch',
	# YSF: receive the call's actual AMBE/IMBE mode and restore the configured TX voice path
	'ysf-cross-dt-rx.patch',
	# NXDN96: admit trunked RTCH voice; keep DMon on the selected channel and report its real state
	'nxdn-trunked-dmon.patch',
	# FD6818: clear the FM receive sub-audio on entering DMR; a toned FM channel left it keyed on every digital TX
	'digital-tx-subaudio-off.patch',
	# Codec 2 (LGPL-2.1, 3200 bit/s files only) and M17 stream voice as a per-channel mode; --no-m17 leaves it out
	'codec2-vendor.patch',
	'm17-mode.patch',
	# M17 TX: integer Codec 2 3200 analysis; reference floating-point RX and the 15 ms guard stay in place
	'm17-fixed-tx.patch',
	# DM-32UV: experimental FM RX through 1120 MHz, nine-digit GHz VFO entry, always RX-only
	'dm32-rx-1120.patch',
	# DM-32UV: optional extended RX in Tools, off until the owner enables it and persistent across restarts
	'dm32-rx-tools.patch',
	# CPS CSV: keep conventional NXDN channels as NXDN (rate, RAN and squelch), not FM
	'nxdn-csv-mode.patch',
	# P25 TX (and YSF VW, same voice path): 4:1 soft limiter above a 3/4-scale knee instead of hard clipping
	'p25-tx-limiter.patch',
	# User guide: the ninth VFO digit for GHz RX, and the Tools > RX past bands gate that refuses it while Off
	'vfo-ghz-entry-doc.patch',
	# RX past bands: every mode there (VFO and channels), and GHz channel records with a 0xA/0xB marker nibble
	'rx-ext-ghz-channels.patch',
	# NXDN48/NXDN96 Type-C trunking: follow voice grants, register and request calls on TX-enabled channels
	'nxdn-trunking.patch',
	# The APRS preset uses a new ID so saved Custom settings remain compatible.
	'aprs-brazil.patch',
	# Preserve Fusion channel settings in CSV and use the same deviation rule as the radio.
	'ysf-csv-mode.patch',
	'ysf-cps-deviation.patch',
	'ysf-csv-interop.patch',
	# Restore the selected channel's digital monitor before starting its modem.
	'dual-vfo-monitor.patch',
	'dual-air-monitor.patch',
	'dual-watch-dwell.patch',
	'battery-voltage.patch',
	'scan-carrier-and-persistence.patch',
	'broadcast-fm-scan.patch',
	'gps-position-format.patch',
	'dual-dmr-idle-activity.patch',
	'voice-privacy-indicators.patch',
	'large-channel-name.patch',
	'nxdn-800-diagnostics.patch',
	'issue76-dual-digital-busy.patch',
	'issue63-zone-dwell-observability.patch',
	'issue66-nxdn-dual-monitor-tests.patch',
	'issue26-gps-motion-freshness.patch',
	'issue75-aprs-brazil-menu.patch',
	'issue69-preserve-fusion-mode.patch',
	'issue51-voice-privacy-lock.patch',
	'issue54-ui-settings.patch',
	'issue54-startup-image.patch',
	'issue32-spanish-name-option.patch',
	'issue24-broadcast-fm-vfo.patch',
	'issue53-aes-bulk.patch',
	'issue61-p25-talkgroup.patch',
	'issue33-dmr-dial.patch',
	'issue50-tone-search.patch',
	'issue53-home-display.patch',
	'issue47-dmr-aes128.patch',
	'issue53-lrrp-position.patch',
	'issue61-p25-des.patch',
	'issue53-flasher-startup.patch',
	'issue41-nxdn-scrambler.patch',
	'issue61-des-combined-dropdown.patch',
	'issue53-clear-voice.patch',
	'issue53-zh-glyphs.patch',
	'issue76-dual-preserve-decoded-voice.patch',
	'issue29-p25-rx-wrap.patch',
	'remaining-user-features.patch',
	'dm32-ram-defaults.patch',
	'tier3-codeplug-rx.patch',
	'optional-access-pins.patch',
	# DM-32UV issue regressions: keep scan scheduling responsive and refresh FM, GPS and YSF receive state.
	'issue85-scan-watchdog.patch',
	'issue82-fm-squelch.patch',
	'issue81-gps-session.patch',
	'issue79-ysf-caller.patch',
	'issue80-display-cps.patch',
	'low-band-nfm.patch',
	'air-fm-capture-handoff.patch',
	'hrc7000-air-copy-recovery.patch',
	'dm32-tools-menu.patch',
	'issue79-ysf-channel-deviation.patch',
	'dm32-vfo-broadcast.patch',
	'ysf-caller-crc.patch',
)


def run(*args, cwd=None):
	command = [str(a) for a in args]
	if args[:2] == ('git', 'apply'):
		# The build tree is checked out with LF. Some overlay patches have CRLF in the repository.
		patch = Path(args[-1]).read_bytes().replace(b'\r\n', b'\n')
		subprocess.run([*command[:-1], '-'], input=patch, cwd=cwd, check=True)
	else:
		subprocess.run(command, cwd=cwd, check=True)


def out(*args, cwd=None):
	return subprocess.check_output([str(a) for a in args], cwd=cwd, text=True).strip()


def prepare(tree, dstar=False, data_rx=False):
	if not (tree / '.git').exists():
		tree.mkdir(parents=True, exist_ok=True)
		if any(tree.iterdir()):
			raise SystemExit(f'{tree} is not empty: choose a separate build tree')
		run('git', 'init', '-q', tree)
		run('git', 'config', 'core.autocrlf', 'false', cwd=tree)
		run('git', 'remote', 'add', 'origin', UPSTREAM, cwd=tree)
		run('git', 'fetch', '-q', '--depth=1', 'origin', PIN, cwd=tree)
		run('git', 'checkout', '-q', '--detach', PIN, cwd=tree)
	# Always from the pin: a tree left by an earlier build is reset, so the image is the patch's and nothing else
	if out('git', 'rev-parse', 'HEAD', cwd=tree) != PIN:
		raise SystemExit('%s is not at %s: remove it and build again' % (tree, PIN))
	run('git', 'reset', '-q', '--hard', PIN, cwd=tree)
	run('git', 'clean', '-q', '-fdx', '-e', 'build/', cwd=tree)
	for patch in PATCHES:
		run('git', 'apply', '--binary', PATCH_DIR / patch, cwd=tree)
	if dstar:
		run('git', 'apply', '--binary', PATCH_DIR / 'dstar-mode.patch', cwd=tree)
		run('git', 'apply', '--binary', PATCH_DIR / 'dstar-channels.patch', cwd=tree)
		run('git', 'apply', '--binary', PATCH_DIR / 'dstar-hotspot-routing.patch', cwd=tree)
		run('git', 'apply', '--binary', PATCH_DIR / 'dstar-channel-editor.patch', cwd=tree)
		shutil.copytree(ROOT / 'src/dstar', tree / 'core/dstar')
	# This patch introduces the shared per-profile fit threshold consumed by
	# M17 and P25. It adds no D-STAR sources or enabled modes to lean builds.
	run('git', 'apply', '--binary', PATCH_DIR / 'dstar-gmsk-rx.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'rssi-graph.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'scan-delay-monitor-fields.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'dmr-roger.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'scan-monitor-roger-tests.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'dm32-preset-stacks.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'mbe-q15-speed.patch', cwd=tree)
	if dstar:
		run('git', 'apply', '--binary', PATCH_DIR / 'dstar-voice-deadline.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'vfo-ysf-label.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'vfo-ysf-voice.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'vfo-ysf-quick-data-type.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'vfo-scan-limits-and-digital-sweep.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'dmr-fast-empty-scan.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'low-band-fm-bandwidth.patch', cwd=tree)
	if dstar:
		run('git', 'apply', '--binary', PATCH_DIR / 'dstar-quick-width.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'dm32-bench-tx-1p25m.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'vfo-am-rx.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'ysf-auto-vfo-deviation.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'dm32-satcom-rx-memories.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'release-decode-captures.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'release-mmdvm-captures.patch', cwd=tree)
	if dstar:
		run('git', 'apply', '--binary', PATCH_DIR / 'release-decode-dstar.patch', cwd=tree)
		run('git', 'apply', '--binary', PATCH_DIR / 'issue108-dstar-mic-gain.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'issue105-channel-tx-contact.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'fm-mdc-roger.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'signaling-tones.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'issue117-tx-mic-gain.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'dm32-color-startup-image.patch', cwd=tree)
	if dstar:
		run('git', 'apply', '--binary', PATCH_DIR / 'issue117-dstar-mic-gain-tests-docs.patch', cwd=tree)
	for name in RELEASE_VARIANTS[1:]:
		shutil.copyfile(VARIANT_DIR / (name + '.mk'), tree / 'config/variants' / (name + '.mk'))
	run('git', 'apply', '--binary', PATCH_DIR / 'issue120-module-config.patch', cwd=tree)
	for header in ('monitor_cw.h', 'monitor_session.h'):
		shutil.copyfile(ROOT / 'experimental/monitor-cw' / header, tree / 'core/radio' / header)
	for patch in ('monitor-scan-runtime.patch', 'issue120-cw-envelope.patch', 'issue120-monitor-cw-ui.patch',
	              'monitor-scan-air-validation.patch'):
		run('git', 'apply', '--binary', PATCH_DIR / patch, cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'dm32-kiss-tnc-afsk.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'nxdn-scan-call-replay.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'issue121-aprs-dual-watch.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'issue119-tier3-rx.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'dmr-tms-text-prefix.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'issue118-m17-voice-deadline.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'issue117-mic-gain-range.patch', cwd=tree)
	if dstar:
		run('git', 'apply', '--binary', PATCH_DIR / 'issue117-dstar-gain-range-test.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'dm32-fm-rx-squelch.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'issue130-scan-digital-monitor.patch', cwd=tree)
	if dstar:
		run('git', 'apply', '--binary', PATCH_DIR / 'issue133-dstar-pcm-preamp.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'nearby-repeaters-aprs-frame.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'aprs-scope-waterfall.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'gps-list-mixed-rx.patch', cwd=tree)
	shutil.copyfile(ROOT / 'experimental/sonde/imet.h', tree / 'core/aprs/imet.h')
	if data_rx:
		shutil.copyfile(ROOT / 'experimental/data-rx/data_rx.h', tree / 'core/radio/data_rx.h')
	run('git', 'apply', '--binary', PATCH_DIR / 'imet-sonde-rx.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'issue127-131-139-dmr.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'issue125-pin-migration.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'zone-priority-caller-display.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'scan-channel-number.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'ui-zone-scratch.patch', cwd=tree)
	if dstar:
		run('git', 'apply', '--binary', PATCH_DIR / 'dstar-tx-destination.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'dmr-rx-id48.patch', cwd=tree)
	run('python3', ROOT / 'tools/adapt_portrait_ui.py', tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'issue-fixes-nov29.patch', cwd=tree)
	run('git', 'apply', '--binary', '-C2', PATCH_DIR / 'satellite-tracking.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'monitor-dmr-control.patch', cwd=tree)
	# P25/NXDN: contact names for the called group; a late-entered trunked call keeps its grant's group; an NXDN
	# channel with no contact calls all (#155, #156)
	run('git', 'apply', '--binary', PATCH_DIR / 'issue155-156-air-talk-names.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'issue159-radio-regressions.patch', cwd=tree)
	if dstar:
		run('git', 'apply', '--binary', PATCH_DIR / 'issue159-dstar-integration-tests.patch', cwd=tree)
	# Digital RX level "Auto": a gain for quiet decoded voice (DMR, NXDN, YSF, P25, M17, D-STAR)
	run('git', 'apply', '--binary', PATCH_DIR / 'digital-rx-auto-level.patch', cwd=tree)
	run('python3', tree / 'tools/i18n.py', '--sync', cwd=tree)
	run('git', 'apply', '--binary', '--unidiff-zero', PATCH_DIR / 'issue159-chinese-translations.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'ysf-wiresx.patch', cwd=tree)
	run('python3', tree / 'tools/i18n.py', '--sync', cwd=tree)
	run('git', 'apply', '--binary', '-C1', PATCH_DIR / 'dmr-crc-diagnostics.patch', cwd=tree)
	run('git', 'apply', '--binary', '-C1', PATCH_DIR / 'm17-fixed-rx.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'nxdn48-hotspot-interop.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'issue155-nxdn-rx-list.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'fm-mdc-ptt-default.patch', cwd=tree)
	# Dual watch: the selected VFO keeps its manual AM RX in the UI while the receiver is on the other channel (#166)
	run('git', 'apply', '--binary', PATCH_DIR / 'issue166-dual-watch-vfo-am.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'vox-talkaround-nxdn-ran-only.patch', cwd=tree)
	# Keep live caller and destination names visible in monitored and Large Text Home layouts (#174).
	run('git', 'apply', '--binary', PATCH_DIR / 'issue174-home-caller.patch', cwd=tree)
	# Show M17 RX metadata, preserve scan stops, and expose D-STAR DV slow-data settings.
	run('git', 'apply', '--binary', PATCH_DIR / 'issue187-m17-rx-metadata.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'scan-dstar-am-ui.patch', cwd=tree)
	if dstar:
		run('git', 'apply', '--binary', PATCH_DIR / 'dstar-slow-data-tests.patch', cwd=tree)
	run('python3', tree / 'tools/i18n.py', '--sync', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'scan-dstar-translations.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'monitor-dmr-voice-without-lc.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'p25-trunk-rx-groups.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'm17-hotspot-voice.patch', cwd=tree)
	# Retain received D-STAR text/positions and expose monitor toggle / scan skip on short or held keys.
	run('git', 'apply', '--binary', PATCH_DIR / 'dstar-rx-side-keys.patch', cwd=tree)
	if dstar:
		run('git', 'apply', '--binary', PATCH_DIR / 'dstar-rx-integration-tests.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'remove-diagnostic-logging.patch', cwd=tree)
	# Optional, persistent Classic visual style; no factory assets or codec material.
	run('git', 'apply', '--binary', PATCH_DIR / 'classic-ui.patch', cwd=tree)
	run('git', 'apply', '--binary', '-C2', PATCH_DIR / 'classic-ui-multimode-followup.patch', cwd=tree)
	run('git', 'apply', '--binary', '-C1', PATCH_DIR / 'tools-visible-shortcuts.patch', cwd=tree)
	run('git', 'apply', '--binary', '-C1', PATCH_DIR / 'dec02-radio-cps.patch', cwd=tree)
	# M17 RX: the high-fidelity integer Codec 2 3200 decoder (CONFIG_M17_HIFI_DEC, on with M17), not the fixed-point
	# spectral synthesis: 18 dB SNR against the floating-point decoder instead of 5 to 6, full level, 19 KB more flash
	run('git', 'apply', '--binary', '-C2', PATCH_DIR / 'm17-codec2-hifi-decoder.patch', cwd=tree)
	# Debug link view section m17: the call heard, Codec 2's encode and decode times, the voice path counters
	run('git', 'apply', '--binary', PATCH_DIR / 'm17-debug-view.patch', cwd=tree)
	# MMDVM hotspot as an M17 modem (CONFIG_HOTSPOT_M17): host-coded frames on air, raw frames up, no FEC in the radio.
	# Its screen: M17, the CAN and the last call from each LSF; RX locks only on an LSF or a confirmed stream sync
	run('git', 'apply', '--binary', PATCH_DIR / 'hotspot-m17.patch', cwd=tree)
	# M17 '#' addresses: "#PARROT" is 40^9 plus base-40 of the up to 8 characters after the '#', sent and shown
	run('git', 'apply', '--binary', PATCH_DIR / 'm17-hash-address.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'dm32-dtmf-gnss-home-frequency.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'dm32-gps-bds-default.patch', cwd=tree)
	# RadioFoundry 108d464b (Spencer Fowler N4NQV): admit fast simplex replies.
	run('git', 'apply', '--binary', PATCH_DIR / 'dmr-simplex-echo.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'dm32-rx-iq-readback.patch', cwd=tree)
	run('git', 'apply', '--binary', '-C2', PATCH_DIR / 'dec04-dm32-issue-fixes.patch', cwd=tree)
	if dstar:
		run('git', 'apply', '--binary', PATCH_DIR / 'dec04-dstar-callsign.patch', cwd=tree)
	run('git', 'apply', '--binary', '-C2', PATCH_DIR / 'compact-last-heard-callsigns.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'codeplug-general-identity.patch', cwd=tree)
	# Key editor contributed by javibri in #241, adapted to the current settings layout.
	run('git', 'apply', '--binary', PATCH_DIR / 'vfo-key-types.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'vfo-monitor-default.patch', cwd=tree)
	run('python3', tree / 'tools/i18n.py', '--sync', cwd=tree)
	run('git', 'apply', '--binary', '-C1', PATCH_DIR / 'vfo-key-types-es.patch', cwd=tree)
	# Manual Type-C grants table contributed by javibri in #251.
	run('git', 'apply', '--binary', PATCH_DIR / 'nxdn-trunk-table.patch', cwd=tree)
	run('python3', tree / 'tools/i18n.py', '--sync', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'nxdn-trunk-table-es.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'home-monitor-ysf-cps.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'digital-speaker-eq.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'clone-roger-mode.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'dmr-return-ysf-frame-total.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'dm32-dtmf-mic.patch', cwd=tree)
	run('git', 'apply', '--binary', '-C0', PATCH_DIR / 'ysf-auto-channel-deviation.patch', cwd=tree)
	run('git', 'apply', '--binary', '-C0', PATCH_DIR / 'ysf-hotspot-deviation.patch', cwd=tree)
	# Orange text on black across Home and menus, compatible with older saved preferences.
	run('git', 'apply', '--binary', PATCH_DIR / 'black-orange-theme.patch', cwd=tree)
	# Optional D-STAR microphone tone, preserving the existing sound at Normal.
	if dstar:
		run('git', 'apply', '--binary', PATCH_DIR / 'dstar-tx-eq.patch', cwd=tree)
	run('git', 'apply', '--binary', '-C0', PATCH_DIR / 'ysf-hotspot-channel.patch', cwd=tree)
	# Privacy editor contributed on DM-32 issue 262.
	run('git', 'apply', '--binary', PATCH_DIR / 'channel-privacy-keys.patch', cwd=tree)
	run('python3', tree / 'tools/i18n.py', '--sync', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'channel-privacy-keys-es.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'dec05-radio-fixes.patch', cwd=tree)
	# Tier III owns the system ID, granted slot and access; never send a conventional repeater wake-up.
	run('git', 'apply', '--binary', PATCH_DIR / 'tier3-grant-parameters.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'tier3-access-alignment.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'tier3-send-completion.patch', cwd=tree)
	# Scan every enabled receive band, including analog-only ranges, while keeping the selected VFO mode.
	run('git', 'apply', '--binary', PATCH_DIR / 'scanner-all-rx-bands.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'dm32-scan-full-range.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'frequency-scan-morse-ui.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'signal-tools-defaults.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'signal-tools-docs.patch', cwd=tree)
	# Morse listens to received FM audio independently of APRS, with explicit RF-envelope fallback.
	for patch in ('morse-fm-rx-platform.patch', 'morse-audio-dsp.patch',
	              'morse-audio-receive.patch', 'morse-rx-source-ui.patch', 'morse-request-test.patch'):
		run('git', 'apply', '--binary', PATCH_DIR / patch, cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'ysf-station-info.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'ysf-voice-start.patch', cwd=tree)
	run('git', 'apply', '--binary', '-C1', PATCH_DIR / 'auto-digital.patch', cwd=tree)
	run('git', 'apply', '--binary', '-C1', PATCH_DIR / ('auto-digital-dstar.patch' if dstar else 'auto-digital-nodstar.patch'), cwd=tree)
	run('git', 'apply', '--binary', '-C1', PATCH_DIR / 'auto-mappings.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'aprs-gps-beacon.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'dm32-fm-noise-scale.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'dual-am-ysf-dgid.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'p25-grant-diagnostics.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'nxdn-trunk-scrambler-rx.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'morse-send-key-tone.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'aprs-rx-mute.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'monitor-analog-listen.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'squelch-default-quick-menu.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'dtmf-sidetone.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'p25-hotspot-rx-padding.patch', cwd=tree)
	# P25 Phase 1: receive Motorola patch grants through the configured talkgroup filter.
	run('git', 'apply', '--binary', PATCH_DIR / 'p25-motorola-patch-rx.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'dm32-defer-keyed-rx-status.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'cps-bulk-dmr-privacy.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'cps-protected-backup.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'p25-ignore-stale-voice-terminator.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'nxdn-encrypted-voice-rx.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'aprs-fm-dmr-setup.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'encrypted-scan-late-entry.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'adaptive-zone-scan.patch', cwd=tree)
	# DMR: only digital monitor hears every talkgroup; a leftover FM monitor latch no longer does (#289)
	run('git', 'apply', '--binary', PATCH_DIR / 'dmr-hear-all-fm-monitor-latch.patch', cwd=tree)
	# DMR: an EMB privacy bit no longer mutes a clear call whose LC decoded, and burst F's reverse channel is not
	# privacy (#321)
	run('git', 'apply', '--binary', PATCH_DIR / 'dmr-emb-pi-call-privacy.patch', cwd=tree)
	# DTMF: no speaker copy of a digit where the sidetone reaches the transmitter and over-deviates it (#311, #326)
	run('git', 'apply', '--binary', PATCH_DIR / 'dtmf-sidetone-off-air.patch', cwd=tree)
	# YSF: DG-ID up and down as side key functions (#307)
	run('git', 'apply', '--binary', PATCH_DIR / 'ysf-dgid-side-keys.patch', cwd=tree)
	# Dual watch: what the Left/Right (P1/P2) keys do by default and when assigned to the zone functions (#308)
	run('git', 'apply', '--binary', PATCH_DIR / 'dual-watch-zone-key-docs.patch', cwd=tree)
	# Stock codeplug import: DCS words are BCD nibbles, not a decimal number (#338)
	run('git', 'apply', '--binary', PATCH_DIR / 'stock-dcs-bcd.patch', cwd=tree)
	# DMR without an AES engine (DMR + FM preset): refuse AES and Enhanced Privacy channels with the mode reason (#338)
	run('git', 'apply', '--binary', PATCH_DIR / 'dmr-aes-not-in-build.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'dm32-zone-scan-lists.patch', cwd=tree)
	# The scan lists' tab count builds in every host test, with the board macro unset
	run('git', 'apply', '--binary', PATCH_DIR / 'dm32-zone-scan-lists-host-build.patch', cwd=tree)
	# DMR: once an LC names a call only its privacy option and a PI header decide; the EMB PI bit is not privacy (#321)
	run('git', 'apply', '--binary', PATCH_DIR / 'dmr-emb-pi-named-call.patch', cwd=tree)
	# VFO: manual AM on every receivable frequency and the 25/8.33 kHz airband step setting (#346, #347)
	run('git', 'apply', '--binary', PATCH_DIR / 'vfo-am-rx-and-airband-step.patch', cwd=tree)
	# Zone scan: dwell on the control channel of a P25 trunked channel (#324)
	run('git', 'apply', '--binary', PATCH_DIR / 'p25-trunk-zone-scan.patch', cwd=tree)
	# The graphics tests link radio_am.c, which now calls radio_bcast_band
	run('git', 'apply', '--binary', PATCH_DIR / 'vfo-am-rx-gfx-link.patch', cwd=tree)
	# AUTO acquisition and the adaptive empty-stop path shared by VFO and zone scans
	run('git', 'apply', '--binary', PATCH_DIR / 'auto-scan-acquisition.patch', cwd=tree)
	# DM32's hardware-assisted FM frequency and tone capture
	run('git', 'apply', '--binary', PATCH_DIR / 'frequency-copy.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'fd6818-dcs-copy.patch', cwd=tree)
	# Home names the last P25 and NXDN call, a scan says SCAN not DMon (#363); the channel editor offers dPMR (#362)
	run('git', 'apply', '--binary', PATCH_DIR / 'ui-air-last-heard-scan-word-dpmr.patch', cwd=tree)
	# APRS AFSK twist: a board's 1200 Hz tone gain over 2200 Hz; the DM-32 sent 2200 Hz 3.5 dB louder (measured off air)
	run('git', 'apply', '--binary', PATCH_DIR / 'afsk-twist.patch', cwd=tree)
	if dstar:
		run('git', 'apply', '--binary', PATCH_DIR / 'dstar-tx-gmsk.patch', cwd=tree)
		run('git', 'apply', '--binary', PATCH_DIR / 'dstar-rfb-interop.patch', cwd=tree)
		run('git', 'apply', '--binary', PATCH_DIR / 'dstar-rfa-2100.patch', cwd=tree)
		run('git', 'apply', '--binary', PATCH_DIR / 'dstar-audio.patch', cwd=tree)
		# Jeff Gustafson's D-STAR TX audio update, jeffgus/DM32-nxdn-p25 b50da3a8.
		run('git', 'apply', '--binary', PATCH_DIR / 'dstar-voice-tone.patch', cwd=tree)
		for header in ('voice_mic.h', 'micagc.h', 'miclimit.h'):
			shutil.copyfile(ROOT / 'src/voice_mic' / header, tree / 'core/dsp' / header)
	run('git', 'apply', '--binary', PATCH_DIR / 'talkaround-key-vfo-home.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'battery-poll.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'p25-trunk-display.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'scan-skip-unknown.patch', cwd=tree)
	run('python3', tree / 'tools/i18n.py', '--sync', cwd=tree)
	run('git', 'submodule', 'update', '--init', '--depth=1', 'third_party/FreeRTOS-Kernel', cwd=tree)


def check_monitor_cw():
	"""Run portable RX scan and Morse tests using a native compiler, not C-SKY."""
	root = ROOT / 'experimental/monitor-cw'
	with tempfile.TemporaryDirectory(prefix='dm32-monitor-cw-') as tmp:
		binary = Path(tmp) / 'monitor-cw-test'
		run(*shlex.split(os.environ.get('HOSTCC', 'cc')), '-std=c11',
		    '-Wall', '-Wextra', '-Werror', '-pedantic', '-Os',
		    root / 'test.c', '-o', binary)
		run(binary)
	with tempfile.TemporaryDirectory(prefix='dm32-imet-') as tmp:
		binary = Path(tmp) / 'imet-test'
		run(*shlex.split(os.environ.get('HOSTCC', 'cc')), '-std=c11',
		    '-Wall', '-Wextra', '-Werror', '-pedantic', '-Os',
		    ROOT / 'experimental/sonde/test_imet.c', '-lm', '-o', binary)
		run(binary)
	with tempfile.TemporaryDirectory(prefix='dm-data-rx-') as tmp:
		binary = Path(tmp) / 'data-rx-test'
		run(*shlex.split(os.environ.get('HOSTCC', 'cc')), '-std=c11',
		    '-Wall', '-Wextra', '-Werror', '-pedantic', '-Os',
		    ROOT / 'experimental/data-rx/test_data_rx.c', '-lm', '-o', binary)
		run(binary)


def apply_branch_series(tree, dstar=True):
	"""This branch's patches (jeffgus), on top of every patch of the fork's, including those main() applies after
	prepare()"""
	# The catalogs synced with the fork's sources first (the fork syncs them after its last patch): this branch's
	# patches carry only their own strings
	run('python3', tree / 'tools/i18n.py', '--sync', cwd=tree)
	if dstar:
		run('git', 'apply', '--binary', PATCH_DIR / 'dstar-series.patch', cwd=tree)
	# This branch's series, on top of the fork's own (re-fitted 2026-12-02 onto the fork's main).
	# YSF: Wires-X node control behind the common Link screen (status, room list, search, connect, disconnect);
	# CONFIG_YSF_WIRESX. It takes the place of the fork's ysf-wiresx.patch and ysf-wiresx-reply.patch: the patch backs
	# those out first (the fork's shared receiver fixes, ysf-wiresx-soft-rx.patch, stay)
	run('git', 'apply', '--binary', PATCH_DIR / 'link-wiresx.patch', cwd=tree)
	# M17 Quick menu, gateway commands and META; YSF position; Wires-X favorites
	run('git', 'apply', '--binary', PATCH_DIR / 'm17-ysf-interactive.patch', cwd=tree)
	# DMR repeaters on a network: a channel bound to a network definition, talkgroups by name from a directory file,
	# the node's commands as calls the radio keys itself, the Link and directory screens; CONFIG_DMR_NETWORKS
	run('git', 'apply', '--binary', PATCH_DIR / 'dmr-networks.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'link-fusion.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'link-p25-nxdn.patch', cwd=tree)
	# (its D-STAR sources are in dstar-series.patch, applied above; the rest of it is behind CONFIG_DSTAR)
	run('git', 'apply', '--binary', PATCH_DIR / 'link-dstar.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'sim-live.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'channel-network.patch', cwd=tree)
	# What the network-logic-verifier agent found (docs/channel-networks.md): numbers a prefix can't send, a pick that
	# outlived its channel, the prefix on P25 and NXDN commands, dialed networks offered to those, the editor's saves
	run('git', 'apply', '--binary', PATCH_DIR / 'network-fixes.patch', cwd=tree)
	# A caller's position in a D-STAR call's slow data (CONFIG_DSTAR_GPS; its D-STAR sources are in
	# dstar-series.patch), and a caller's speed, course and altitude read and shown on YSF, M17 and D-STAR
	run('git', 'apply', '--binary', PATCH_DIR / 'call-position.patch', cwd=tree)
	# P25: the position a caller sends in its link control (a manufacturer-specific word, learned off the air), read
	run('git', 'apply', '--binary', PATCH_DIR / 'p25-position.patch', cwd=tree)
	# P25: a caller's name, read from the low speed data (a manufacturer-specific message, learned off the air)
	run('git', 'apply', '--binary', PATCH_DIR / 'p25-alias.patch', cwd=tree)
	# What the re-fit onto the fork's main needed: our YSF call line on the fork's portrait YSF Home, tests matched to
	# the fork's changed setups
	run('git', 'apply', '--binary', PATCH_DIR / 'upstream-refit.patch', cwd=tree)
	# The catalogs, last: every string of the patches above, synced (tools/i18n.py --sync) and translated
	run('git', 'apply', '--binary', PATCH_DIR / 'i18n-catalogs.patch', cwd=tree)
	# The repeater list (Tools > Repeaters): find repeaters near the position or by call or name, try one on the VFO,
	# add it to the channels; its own strings and their translations come with it (CONFIG_REPEATER_LIST)
	run('git', 'apply', '--binary', PATCH_DIR / 'repeater-list-series.patch', cwd=tree)
	# Settings > Display > Units: every distance, speed and altitude the radio shows in metric or imperial (miles,
	# mph, feet); its own strings and their translations come with it
	run('git', 'apply', '--binary', PATCH_DIR / 'units-setting-series.patch', cwd=tree)
	# Tools > Caller details: the last station heard in any mode (its call sign or name, where its call went, its
	# text, position, distance and movement), in place of the D-STAR-only Tools > D-STAR RX
	run('git', 'apply', '--binary', PATCH_DIR / 'caller-details-series.patch', cwd=tree)
	# P25 Soft ID: the caller's name taken from one RS-checked copy, and our radio name sent in the low speed data on a
	# channel whose Talker alias row is on (CONFIG_P25_ALIAS); its own string and translations come with it
	run('git', 'apply', '--binary', PATCH_DIR / 'p25-alias-tx.patch', cwd=tree)
	# Network fixes (GitHub issues #1, #2): the channel editor's binding waits for its channel's write; stored P25 and
	# NXDN channels get Link and the directory; the radio core takes a changed binding once; the list loader keeps one
	# separator per file and warns about lines it leaves out
	run('git', 'apply', '--binary', PATCH_DIR / 'network-bugfixes.patch', cwd=tree)
	# Network follow-ups: the editor hands the binding over before the channel's write (a failing write drops it); a
	# list's first line with a trailing tab and lines that can't be read are warned about; the DMR VFO is on no
	# network; the Wires-X favorites and their names in one storage job
	run('git', 'apply', '--binary', PATCH_DIR / 'network-followups.patch', cwd=tree)
	# RadioFoundry PR #1377 (DM-32UV digital transmit): DAC_CONTROL, the LNA between bursts, FD6818 0x40 and 0x50 at
	# DMR key-up on set-up A. Four sections, one per PR commit; any one can be deleted from the file
	run('git', 'apply', '--binary', PATCH_DIR / 'pr1377-dm32-tx.patch', cwd=tree)
	# Network mode guard: a channel or VFO tuned in any mode but DMR is on no DMR network (the radio core clears the
	# state), and a DMR command call is keyed only on a DMR channel on a network
	run('git', 'apply', '--binary', PATCH_DIR / 'network-mode-guard.patch', cwd=tree)
	# Hotspot prefix: the channel editor's Width row and a line of what the default talkgroup is sent as; the loader's
	# --from-dmrgateway prints [[repeater]] tables to review from a copy of a Pi-Star DMRGateway file
	run('git', 'apply', '--binary', PATCH_DIR / 'hotspot-prefix.patch', cwd=tree)
	# NXDN callers' names from radioid.net's NXDN list (the directory NXDNID), never the DMR ID database
	run('git', 'apply', '--binary', PATCH_DIR / 'nxdn-ids.patch', cwd=tree)
	# Settings keys: nearly every radio-wide setting as a codeplug settings key (0xD900-0xD9FF), applied and written back
	# by the housekeeping task; the Settings fixes (one Talk permit list, the VOX row, Reply window's codeplug choice,
	# what Default does on the side keys, rows for features not built left out, clearer value names)
	run('git', 'apply', '--binary', PATCH_DIR / 'settings-keys.patch', cwd=tree)
	# XLX over DMR: --from-dmrgateway turns the hotspot's XLX network into a dialed network whose list picks the startup
	# reflector's modules by private call (Base + n), named from the gathered reflector data
	run('git', 'apply', '--binary', PATCH_DIR / 'xlx-dmr.patch', cwd=tree)
	# Parrot (echo test) on every mode's Link (D-STAR: PTT to the gateway's echo until off; YSF: room 00001) and one
	# Recent for every digital mode, our own calls included (tester requests, 2026-12-08)
	run('git', 'apply', '--binary', PATCH_DIR / 'parrot-recent.patch', cwd=tree)
	# D-STAR call routing: a call list (a network of kind calls, one for every D-STAR channel) picked from Link, PTT's
	# destination for now (Parrot's), Leave group, reply from Recent (owner's design, 2026-12-08)
	run('git', 'apply', '--binary', PATCH_DIR / 'dstar-calls.patch', cwd=tree)
	# A talkgroup's timeslot from a list column (columns.slot), kept first in its entry's line: the loader only so far
	run('git', 'apply', '--binary', PATCH_DIR / 'tg-slot.patch', cwd=tree)
	# (APRS AFSK twist: the fork's own since e11171e, PR #441, applied in prepare())
	# SmartBeaconing settings (Kenwood's units and defaults) on their own page, codeplug key aprsSmart 0xD970
	run('git', 'apply', '--binary', PATCH_DIR / 'smartbeaconing.patch', cwd=tree)
	# The fork's D-STAR suffix key (0x000B, dstar-rfb-interop.patch) in the codeplug key table, which check_keys reads
	if dstar:
		run('git', 'apply', '--binary', PATCH_DIR / 'dstar-suffix-key-doc.patch', cwd=tree)
	# The D-STAR transmit audio fix is the fork's now (its dstar-voice-tone.patch, ported from ours, b50da3a8); this is
	# what settings-keys needs of it: the D-STAR TX tone key's fourth value (0xD941, 0 Treble to 3 Normal)
	if dstar:
		run('git', 'apply', '--binary', PATCH_DIR / 'dstar-tone-key.patch', cwd=tree)
	# Key assignments in the upstream fork's numbers (layout 3, marker 0x4B03): this branch's earlier releases stored
	# Link as 23 and Timeslot as 24, which the fork now uses for DG-ID up and down; layout 2 is read with those moved
	# to 27 and 28, so a key set before keeps its function (owner's decision, 2026-12-12)
	run('git', 'apply', '--binary', PATCH_DIR / 'keyfn-migrate.patch', cwd=tree)
	# Network command calls: a refusal ends by itself (no PTT is held to let go of), and in dual watch a P25, NXDN or
	# D-STAR command goes out on the selected channel, as PTT does (found by the verifier while porting to the fork).
	# Also uiSignalToolsTest finds the DTMF row by its label: Repeaters follows it in Tools
	run('git', 'apply', '--binary', PATCH_DIR / 'net-cmd-refusal.patch', cwd=tree)
	# List import log: every line of a talkgroup, reflector, call or NXDN ID list that the loader leaves out or changes
	# is listed with its line number and the reason (a number in the second column says to put it first; a repeated
	# number names the line it is on); repeats are counted in a warning
	run('git', 'apply', '--binary', PATCH_DIR / 'list-import-log.patch', cwd=tree)
	# Every mode linked with LTO (the DM-32's default since fork 11fd0ff): the UI task 32 words more (its deepest path was
	# 84 bytes over), the start task 16, and the heap as much more (boards/dm32/freertos_board.h)
	run('git', 'apply', '--binary', PATCH_DIR / 'lto-stacks.patch', cwd=tree)
	# Bubble lists: Link on every mode, Repeaters, Find, the message view and every other list with a help text or a
	# header drawn in the Bubble style (the text in a card, smaller pills below it), not in the classic layout
	run('git', 'apply', '--binary', PATCH_DIR / 'ui-bubble-lists.patch', cwd=tree)
	# The status bar's battery as the icon alone, without the percentage beside it (owner, 2026-12-16)
	run('git', 'apply', '--binary', PATCH_DIR / 'status-battery-icon.patch', cwd=tree)
	# Settings > Display > Battery: the status bar's battery as an icon (default), a percentage or both; key 0xD921
	run('git', 'apply', '--binary', PATCH_DIR / 'battery-style-setting.patch', cwd=tree)
	# A refused PTT (NO TX: a DMR repeater that did not answer, RX only, the TX timeout) on the Bubble cards, not the
	# Classic Home (tester report, 2026-12-17)
	run('git', 'apply', '--binary', PATCH_DIR / 'bubble-tx-denied.patch', cwd=tree)
	# A channel's link target, one per channel in every mode, in its binding (key 0xD400+, with or without a network):
	# a dialed entry, a P25/NXDN talk group, a D-STAR reflector and module, a Wires-X room, an M17 reflector (text);
	# net_cfg.c, the storage job and net_write.py's `link` (owner, 2026-12-17)
	run('git', 'apply', '--binary', PATCH_DIR / 'link-target-record.patch', cwd=tree)
	# The channel editor's Link to row that sets it
	run('git', 'apply', '--binary', PATCH_DIR / 'link-target-editor.patch', cwd=tree)
	# Hold 9 on Home links the channel's link target as its Link would (no target: a toast; trunked: a speed dial)
	run('git', 'apply', '--binary', PATCH_DIR / 'link-hold-9.patch', cwd=tree)
	# "Asked" in every mode: a Wires-X connect or disconnect is confirmed only by a reply naming that room (or none);
	# any other leaves it asked, shown so on Link and the tile; the radio never keys again by itself
	run('git', 'apply', '--binary', PATCH_DIR / 'link-asked.patch', cwd=tree)
	# Network directories, version 2: a second line the same as the record before's is one byte (SAME, 0xFF), so a
	# reflector list's modules don't each repeat their server's description (the shipped lists: 389 KB to 258 KB)
	run('git', 'apply', '--binary', PATCH_DIR / 'net-dir-same-line.patch', cwd=tree)
	# Tools > Repeaters > Scan nearby: the Frequency Scan sweep over the nearby repeaters' outputs (up to 64), with a
	# Heard list whose measured values Try and Add use
	run('git', 'apply', '--binary', PATCH_DIR / 'repeater-scan.patch', cwd=tree)
	# WIRES-X on the fork's engine (its requests, replies, diagnostics, room per channel and hold 9): our Link screen
	# drives it (Status, Directory with the rooms kept, Dial a number from the channel's room, Disconnect, Parrot), the
	# asked mark and the reply diagnostics rows; hold 9 takes the channel's WIRES-X room, else its Link to
	run('git', 'apply', '--binary', PATCH_DIR / 'wiresx-fork-engine.patch', cwd=tree)
	# A frequency typed on Home stays on the Bubble card (single VFO card and the selected dual watch pane) instead of
	# falling back to the Classic Home (tester report, 2026-12-21)
	run('git', 'apply', '--binary', PATCH_DIR / 'bubble-freq-entry.patch', cwd=tree)
	# One way to work across the modes (the owner's rule, 2026-12-21): the directory hint, favorites, tile 8 the talk
	# target, hold 8 talks to what was heard, the Link Status value (common); M17's Link from the common rows with its
	# list and favorites (m17); one YSF target row, a room saved only when confirmed, the WIRES-X directory order (ysf);
	# net_write.py reads a full channel bank (its bitmap all 0xFF, as an erased bank's) (net-write-full-bank)
	for name in ('ui-consistency-common.patch', 'ui-consistency-m17.patch', 'ui-consistency-ysf.patch',
	             'ui-consistency-fixes.patch', 'net-write-full-bank.patch'):
		run('git', 'apply', '--binary', PATCH_DIR / name, cwd=tree)
	# The YSF radio ID made as RadioFoundry makes it (its ysf_id.c, MIT) and sent as a Yaesu portable sends it
	# (recorded on the air): a call to everyone is a Radio-ID call, "*****" and the ID as its destination, the ID in
	# Remarks 4; Settings > About and the debug link show it
	run('git', 'apply', '--binary', PATCH_DIR / 'ysf-radio-id.patch', cwd=tree)


def main():
	ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
	ap.add_argument('--tree', type=Path,
	                help='dedicated build directory (must be empty on first use)')
	ap.add_argument('--cross', default=os.environ.get('CROSS', str(ROOT / 'toolchain/bin/csky-elf-')))
	ap.add_argument('--extension', action='append', default=[], choices=(
		'units', 'saver', 'p25-gps', 'p25-alias', 'dstar-gps', 'ysf-gps', 'm17-gps', 'caller-details', 'networks',
		'repeaters'),
		help='opt-in feature for a custom image, repeatable within the same family')
	ap.add_argument('--lto', action='store_true', help='enable link-time optimization for the firmware image')
	ap.add_argument('--jobs', type=int, default=min(os.cpu_count() or 2, 8))
	ap.add_argument('--variant', choices=RELEASE_VARIANTS, default='full', help='firmware preset')
	ap.add_argument('--without', action='append', choices=OPTIONAL_MODULES, default=[], metavar='MODULE',
	                help='omit a module (repeatable): ' + ', '.join(OPTIONAL_MODULES))
	ap.add_argument('--with', dest='with_modules', action='append', choices=EXPERIMENTAL_MODULES, default=[],
	                metavar='EXPERIMENTAL_MODULE',
	                help='enable a module (repeatable; Frequency Scan and Morse are already on): ' + ', '.join(EXPERIMENTAL_MODULES))
	ap.add_argument('--lang', action='append', nargs='+', type=language_codes, default=[], metavar='CODE',
	                help='select the UI languages to compile (comma or space separated, repeatable): '
	                + ', '.join(LANGUAGE_CODES) + '. English is always built; without --lang the tree defaults apply')
	ap.add_argument('--default-lang', choices=LANGUAGE_CODES, default=None, metavar='CODE',
	                help='the language the radio starts in (default: en): ' + ', '.join(LANGUAGE_CODES)
	                + '; its catalog is built in even without --lang')
	ap.add_argument('--dstar', action=argparse.BooleanOptionalAction, default=True,
	                help='build experimental D-STAR DV for the VFO and stored channels (RF unverified)')
	ap.add_argument('--voice-agc', action=argparse.BooleanOptionalAction, default=None,
	                help='include the Mic AGC option for M17 and D-STAR (default on DM32 when either mode is built)')
	ap.add_argument('--dstar-tx-gmsk', action='store_true',
	                help='use the experimental Gaussian D-STAR transmitter through the modem FM sample RAM')
	ap.add_argument('--hotspot', action=argparse.BooleanOptionalAction, default=False,
	                help='build the MMDVM hotspot mode (11 KB of main RAM): the HTTP status page and the '
	                     'single-frequency repeater are then left out to make room (docs/ram-report.md)')
	ap.add_argument('--ui-kawaii', action=argparse.BooleanOptionalAction, default=True,
	                help="build the upstream fork's cute-style UI layer (CONFIG_UI_KAWAII, which turns on its Bubble UI: "
	                     'bubbles, photo, palettes; about 53 KB of flash, which the full image has only with LTO)')
	ap.add_argument('--no-m17', action='store_true', help='build with CONFIG_M17=n (M17 voice; Codec 2 real time on the MCU unverified)')
	ap.add_argument('--no-mdc1200', action='store_true', help='build with CONFIG_MDC1200=n (MDC-1200 ID on FM channels)')
	ap.add_argument('--weak-uhf-rx', action=argparse.BooleanOptionalAction, default=True,
	                help='experimental adaptive receive gain on 600-900 MHz (default on)')
	ap.add_argument('--p25-phase2', action='store_true',
	                help='enable experimental P25 Phase 2 trunked voice')
	ap.add_argument('--p25-phase2-calibration', type=Path, metavar='FILE',
	                help='override the measured Phase 2 TX profiles in targets/dm32-p25-phase2-tx.json')
	extended = ap.add_mutually_exclusive_group()
	extended.add_argument('--extended-tx', action='store_true',
	                      help='experimental multimode RX/TX, 200-350 MHz, in a separate build directory')
	extended.add_argument('--extended-fm', action='store_true',
	                help='experimental manual narrow FM, 200-350 MHz, in a separate build directory')
	ap.add_argument('--bench-tx-1p25m', action='store_true',
	                help='write the 220–230 MHz bench build with a separate name and output directory')
	ap.add_argument('--monitor-cw-tests-only', action='store_true',
	                help='run native Monitor Scan/CW regression tests without fetching or building firmware')
	ap.add_argument('--tetra', action='store_true', help='experimental receive-only TETRA, English and Spanish')
	ap.add_argument('--tetra-board', choices=('dm32', 'dm1801pro'), default='dm32',
	                help='select the handheld for --tetra')
	args = ap.parse_args()
	if args.tetra_board != 'dm32' and not args.tetra:
		ap.error('--tetra-board requires --tetra')
	if args.tetra:
		if (args.variant != 'full' or args.extended_fm or args.extended_tx or args.bench_tx_1p25m or
		    args.p25_phase2 or args.with_modules or args.without or not args.dstar or args.no_m17 or
		    args.no_mdc1200 or args.dstar_tx_gmsk or args.lang or args.default_lang or args.extension):
			ap.error('--tetra is a separate multimode RX profile')
		if args.tree is None:
			args.tree = ROOT / 'build' / ('tetra' if args.tetra_board == 'dm32' else 'tetra-' + args.tetra_board)
	if (args.extended_fm or args.extended_tx) and args.bench_tx_1p25m:
		ap.error('select only one experimental TX profile')
	if args.p25_phase2_calibration and not args.p25_phase2:
		ap.error('--p25-phase2-calibration requires --p25-phase2')
	if args.p25_phase2 and 'p25' in args.without:
		ap.error('--p25-phase2 requires P25')
	if set(args.without) & set(args.with_modules):
		ap.error('the same module cannot be both enabled and disabled')
	check_monitor_cw()
	if args.monitor_cw_tests_only:
		return
	disabled = set(args.without)
	if not args.dstar or args.variant != 'full' or 'p25' in disabled:
		disabled.add('dstar')
	if 'satellite' in args.with_modules:
		disabled.update(('dstar', 'm17'))
	if args.no_m17 or args.variant != 'full' or {'p25', 'nxdn', 'ysf'} <= disabled:
		disabled.add('m17')
	if args.no_mdc1200 or 'aprs' in disabled:
		disabled.add('mdc1200')
	dstar = 'dstar' not in disabled
	if args.voice_agc and (args.tetra_board != 'dm32' or (not dstar and 'm17' in disabled)):
		ap.error('--voice-agc needs DM32 with M17 or D-STAR')
	if args.dstar_tx_gmsk and not dstar:
		ap.error('--dstar-tx-gmsk requires the full build with D-STAR enabled')
	build_tree = 'p25-phase2' if args.p25_phase2 else 'current'
	if args.dstar_tx_gmsk:
		build_tree += '-dstar-gmsk'
	tree = (args.tree or ROOT / 'build' / build_tree).resolve()
	# Release presets share the same prepared source tree; CONFIG_DSTAR selects what is compiled.
	# --lang selects the catalogs to compile; English is always built. The start language is English unless
	# --default-lang names another one, whose catalog is then built in too.
	languages = {LANGUAGES[code] for group in args.lang for codes in group for code in codes if code in LANGUAGES}
	default_lang = args.default_lang or 'en'
	if default_lang != 'en':
		languages.add(LANGUAGES[default_lang])
	extra = set(args.extension)
	# This branch's series has the caller (Caller details included), networks, repeater and units features built in
	# (the fork's overlays of them are this branch's pull requests); only the battery saver is the fork's own
	if extra - {'saver'}:
		ap.error('--extension %s: this branch builds it in already' % ', '.join(sorted(extra - {'saver'})))
	caller = extra & {'p25-gps', 'p25-alias', 'dstar-gps', 'ysf-gps', 'm17-gps', 'caller-details'}
	directory = extra & {'networks', 'repeaters'}
	if sum((bool(caller), bool(directory), 'units' in extra)) > 1:
		ap.error('caller metadata, networks/repeaters and display units use separate source overlays')
	for feature in sorted(caller):
		if feature.split('-')[0] in disabled:
			ap.error('--extension %s needs its digital mode enabled' % feature)
	prepare(tree, dstar=True, data_rx=args.p25_phase2)
	if args.p25_phase2:
		run('git', 'apply', '--binary', PATCH_DIR / 'p25-phase2.patch', cwd=tree)
		run('git', 'apply', '--binary', PATCH_DIR / 'p25-phase2-rx-acquisition.patch', cwd=tree)
		run('git', 'apply', '--binary', PATCH_DIR / 'p25-phase2-follow-clock.patch', cwd=tree)
		run('git', 'apply', '--binary', PATCH_DIR / 'p25-phase2-sync-fade.patch', cwd=tree)
		run('git', 'apply', '--binary', PATCH_DIR / 'p25-phase2-display-test.patch', cwd=tree)
		run('git', 'apply', '--binary', PATCH_DIR / 'p25-retry-voice-tap.patch', cwd=tree)
		run('git', 'apply', '--binary', PATCH_DIR / 'p25-phase2-factory-tx.patch', cwd=tree)
		run('git', 'apply', '--binary', PATCH_DIR / 'p25-phase2-build-budget.patch', cwd=tree)
		calibration = args.p25_phase2_calibration
		default_calibration = ROOT / 'targets' / 'dm32-p25-phase2-tx.json'
		if calibration is None and default_calibration.is_file():
			calibration = default_calibration
		if calibration is not None:
			from p25_phase2_profiles import write_profiles
			try:
				write_profiles(tree, 'dm32', calibration)
			except (KeyError, OSError, TypeError, ValueError) as error:
				ap.error(f'P25 Phase 2 TX calibration {calibration}: {error}')
	if args.weak_uhf_rx:
		run('git', 'apply', '--binary', PATCH_DIR / 'weak-uhf-rx.patch', cwd=tree)
	for patch in ('ui-bubble-palettes.patch', 'startup-cat.patch', 'ui-bubble-light-pink.patch'):
		run('git', 'apply', '--binary', PATCH_DIR / patch, cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'zone-history-reception.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'p25-retry-rx-open.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'nxdn-passive-type-d.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'broadcast-rds.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'codec2-share-q15-rom.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'reject-erased-modulation.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'rfkv-tag-continuation.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'ysf-vw-mic-start.patch', cwd=tree)
	# FM: reject isolated noise spikes on DM32 and hold a new dual-watch reply before the next peek.
	run('git', 'apply', '--binary', PATCH_DIR / 'fm-rx-continuity.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'broadcast-key-dpmr446.patch', cwd=tree)
	run('git', 'apply', '-C1', '--directory=site', ROOT / 'integration/cps/dpmr446.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'night-shift-green.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'ui-bubble-channels.patch', cwd=tree)
	# WIRES-X acquisition and reply handling on YSF channels and the VFO
	run('git', 'apply', '--binary', PATCH_DIR / 'ysf-wiresx-reply.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'ysf-wiresx-soft-rx.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'update-cat.patch', cwd=tree)
	run('git', 'apply', '-C1', PATCH_DIR / 'p25-adp.patch', cwd=tree)
	if args.p25_phase2:
		run('git', 'apply', '--binary', PATCH_DIR / 'p25-sync-entry.patch', cwd=tree)
	for patch in ('m17-rx-recovery.patch', 'scan-and-fm.patch'):
		run('git', 'apply', '--binary', PATCH_DIR / patch, cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'p25-simulcast.patch', cwd=tree)
	if args.p25_phase2:
		run('git', 'apply', '--binary', PATCH_DIR / 'p25-phase2-rx-tracking.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'dtmf-memory-quick-power.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'radio-feedback-and-alias.patch', cwd=tree)
	if args.weak_uhf_rx:
		run('git', 'apply', '--binary', PATCH_DIR / 'upper-uhf-headroom.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'fd6818-dcs-turnoff.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'dm32-airband-unmute.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'dcs-qualified-release.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'capacity-plus.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'air-grid-dtmf.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'easy-controls.patch', cwd=tree)
	# The board registry step reads each board's make variables without this build's CONFIG_ values, so an extension
	# whose mode another board lacks (--extension p25-gps) no longer fails a check on that board
	run('git', 'apply', '--binary', PATCH_DIR / 'registry-make-env.patch', cwd=tree)
	# Keep all existing styles and use the supported size optimization on full images.
	for patch in ('factory-centered-scroll.patch', 'factory-centered-scroll-tests.patch'):
		run('git', 'apply', '--binary', '-C1', PATCH_DIR / patch, cwd=tree)
	# GPS: MGRS beside UTM as a Position format, from the same WGS 84 projection
	run('git', 'apply', '--binary', PATCH_DIR / 'gps-mgrs.patch', cwd=tree)
	# Optional overlays are independent of the shipped presets. Keep explicit selections
	# and fail the build on overflow rather than switching off an existing mode.
	if 'saver' in extra:
		for patch in ('battery-saver-ratios.patch', 'battery-saver-long-ratios.patch', 'dm32-saver-listen.patch'):
			run('git', 'apply', '--binary', '-C1', PATCH_DIR / patch, cwd=tree)
	if caller:
		for patch in ('p25-caller-position.patch', 'p25-soft-id.patch', 'p25-soft-id-tx.patch',
		              'dstar-caller-position.patch', 'ysf-caller-position.patch', 'm17-caller-position.patch'):
			run('git', 'apply', '--binary', PATCH_DIR / patch, cwd=tree)
		# Tools > Caller details (CONFIG_CALLER_DETAILS): the last station heard in any mode, with what the caller
		# switches chosen read of it
		run('git', 'apply', '--binary', PATCH_DIR / 'caller-details.patch', cwd=tree)
	if directory:
		for patch in ('repeater-networks.patch', 'repeater-list.patch'):
			run('git', 'apply', '--binary', PATCH_DIR / patch, cwd=tree)
	if 'units' in extra:
		run('git', 'apply', '--binary', '-C1', PATCH_DIR / 'units-setting.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'radio-issues-dec14.patch', cwd=tree)
	run('git', 'apply', '--binary', '-C1', PATCH_DIR / 'factory-centered-scroll-ci.patch', cwd=tree)
	# P1 / P2 on Home step past the last zone to the VFO, the GPS pages and the APRS stations heard
	run('git', 'apply', '--binary', PATCH_DIR / 'fast-keys-home.patch', cwd=tree)
	# APRS: the beacon symbol and comment set on the radio
	run('git', 'apply', '--binary', PATCH_DIR / 'aprs-symbol-comment.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'my-radio-digital-identity.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'squelch-level-one.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'ysf-room-memory.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'p25-trunk-manual-hold.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'wiresx-status-confirmation.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'ysf-wiresx-directory.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'ysf-wiresx-reply-diagnostics.patch', cwd=tree)
	# WIRES-X: byte 4 of a reply is the sender's model code; a Yaesu node's '5' means linked (a repeater's node, on air)
	run('git', 'apply', '--binary', PATCH_DIR / 'ysf-wiresx-model-code.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'ysf-wiresx-long-reply.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'nxdn-scrambler-refresh.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'rename-contact.patch', cwd=tree)
	if not args.p25_phase2:
		run('git', 'apply', '--binary', PATCH_DIR / 'dm32-ysf-budget.patch', cwd=tree)
	# NXDN and dPMR: the receive filter their standards give (root raised cosine and inverse sinc) in the soft modem
	run('git', 'apply', '--binary', PATCH_DIR / 'nxdn-rx-filter.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'dstar-rfb-bt55.patch', cwd=tree)
	if args.extended_fm or args.extended_tx:
		run('git', 'apply', '--binary', PATCH_DIR / 'extended-fm.patch', cwd=tree)
	if args.extended_tx:
		run('git', 'apply', '--binary', PATCH_DIR / 'extended-tx.patch', cwd=tree)
	if args.p25_phase2:
		run('git', 'apply', '--binary', PATCH_DIR / 'data-rx.patch', cwd=tree)
		run('git', 'apply', '--binary', PATCH_DIR / 'pocsag-ric.patch', cwd=tree)
	# The start-up task's deepest path without the settings copy on it: more of its stack free
	run('git', 'apply', '--binary', PATCH_DIR / 'start-identity-stack.patch', cwd=tree)
	# UTM / MGRS in integers (and the iMet coordinates, experimental/sonde/imet.h): nothing else links double and its
	# libm, about 8 KB of flash
	run('git', 'apply', '--binary', PATCH_DIR / 'gps-integer-math.patch', cwd=tree)
	# The 64-bit divisions in one assembly body for the four: smaller than libgcc's and no slower in any case
	run('git', 'apply', '--binary', PATCH_DIR / 'div64.patch', cwd=tree)
	# This branch's series, after every patch of the fork's (it has the fork's caller, networks, repeater and units
	# overlays built in)
	apply_branch_series(tree)
	run('python3', tree / 'tools/i18n.py', '--sync', cwd=tree)
	# Pack the final generated UI assets, without dropping languages or visual styles.
	run('python3', ROOT / 'tools/pack_ui_assets.py', tree, cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'lossless-ui-decode.patch', cwd=tree)
	# The version is this repository's commit, the time its commit time: the patched tree is never committed
	if args.tetra:
		patches = ['tetra-rx.patch', 'tetra-es.patch', 'tetra-channels.patch']
		if args.tetra_board == 'dm1801pro':
			patches.append('tetra-dm1801pro.patch')
		for patch in patches:
			run('git', 'apply', '--binary', PATCH_DIR / patch, cwd=tree)
		run('python3', tree / 'tools/i18n.py', '--sync', cwd=tree)
	# Apply after the optional mode overlays. Default follows M17/D-STAR in config/features.mk
	# so direct make, release manifests and the mode presets all see the same audio path.
	# (voice-mic-agc-series.patch: the fork's voice-mic-agc.patch fitted to this branch's series, whose M17 and D-STAR
	# transmit set-up it changes)
	if args.tetra_board == 'dm32':
		run('git', 'apply', '--binary', PATCH_DIR / 'voice-mic-agc-series.patch', cwd=tree)
	version = out('git', 'rev-parse', '--short=8', 'HEAD', cwd=ROOT)
	git_time = out('git', 'log', '-1', '--format=%ct', 'HEAD', cwd=ROOT)
	p25_phase2_options = ()
	if args.p25_phase2:
		version += '-p25p2'
		p25_phase2_options = ('CONFIG_P25=y', 'CONFIG_P25_TRUNK=y', 'CONFIG_DMR_REPLAY=n', 'CONFIG_AIR_RAW=n')
	if args.dstar_tx_gmsk:
		# The CPS firmware-version field carries at most 15 characters.
		version = version[:7] + '-p2gmsk' if args.p25_phase2 else version + '-gmsk'
	# Reserve more main RAM for the private D-STAR build while keeping the host link and APRS enabled.
	dstar_options = ('CONFIG_NET_HTTP=n', 'CONFIG_SFR=n') if dstar or 'satellite' in args.with_modules or args.p25_phase2 else ()
	# Without the hotspot. The HTTP status page is off: its 4.7 KB of flash went to D-STAR call routing (owner's
	# decision, 2026-12-08). The single-frequency repeater is off too: with the upstream fork's f899bdb work the image
	# was 45 KB over flash, and the owner chose SFR and the fork's Kawaii UI layer to go (2026-12-12). The Kawaii UI
	# (and with it the Bubble UI) is back on since the re-fit onto fork 11fd0ff, linked with LTO (the full variant
	# always is). The fork's satellite TLE store (about 30 KB) stays out: the full image is a custom preset here, so the
	# fork's Full-only SATELLITE_TLE=y below does not apply (--with satellite builds it, without D-STAR and M17)
	if not args.hotspot:
		dstar_options = ('CONFIG_HOTSPOT=n', 'CONFIG_NET_HTTP=n', 'CONFIG_SFR=n')
	variant = ('VARIANT=' + args.variant,) if args.variant != 'full' else ()
	bench_options = ()
	if args.bench_tx_1p25m:
		variant_suffix = '' if args.variant == 'full' else '-' + args.variant
		bench_options = (f'BUILD=build/dm32{variant_suffix}-bench-1p25m',)
		version += '-bench-1p25m'
	extended_options = ()
	if args.extended_fm or args.extended_tx:
		variant_suffix = '' if args.variant == 'full' else '-' + args.variant
		profile = 'tx' if args.extended_tx else 'fm'
		extended_options = (f'BUILD=build/dm32{variant_suffix}-ext-{profile}',)
		version = version[:11] + '-x' + profile
	custom = (args.without or args.with_modules or not args.dstar or args.no_m17 or args.no_mdc1200 or bench_options
	          or args.p25_phase2 or args.dstar_tx_gmsk or args.lang or args.default_lang or args.lto or extra
	          or not args.hotspot or not args.ui_kawaii)
	preset = 'custom' if custom else args.variant
	options = {name: 'n' for key, name in OPTIONAL_MODULES.items() if key in disabled}
	options['M17'] = 'n' if 'm17' in disabled else 'y'
	options['MDC1200'] = 'n' if 'mdc1200' in disabled else 'y'
	options['DSTAR'] = 'y' if dstar else 'n'
	options['UI_KAWAII'] = 'y' if args.ui_kawaii else 'n'
	if args.voice_agc is not None and args.tetra_board == 'dm32':
		options['VOICE_MIC_AGC'] = 'y' if args.voice_agc else 'n'
	# --lang is a selection: the languages it does not name are left out, so several catalogs share the flash.
	# Without it, the tree's own defaults apply; --default-lang only adds its catalog and the start switch.
	if args.lang:
		options.update({f'LANG_{code}': 'y' if code in languages else 'n' for code in LANGUAGES.values()})
	elif languages:
		options.update({f'LANG_{code}': 'y' for code in sorted(languages)})
	if args.default_lang:
		options.update({f'LANG_DEFAULT_{code}': 'y' if code == LANGUAGES.get(default_lang) else 'n'
		                for code in LANGUAGES.values()})
	if args.dstar_tx_gmsk:
		options['DSTAR_TX_GMSK'] = 'y'
	options.update({name: 'y' if key in args.with_modules or (key in SIGNAL_MODULES and key not in disabled)
	                else 'n' for key, name in EXPERIMENTAL_MODULES.items()})
	# The published Full image has a satellite store. Keep the dedicated
	# --with satellite preset and custom/Phase 2 configurations independent.
	if preset == 'full':
		options['SATELLITE_TLE'] = 'y'
	for feature in sorted(caller):
		options[feature.upper().replace('-', '_')] = 'y'
	if 'units' in extra:
		options['UNITS'] = 'y'
	if 'networks' in extra:
		options['DMR_NETWORKS'] = 'y'
	if 'repeaters' in extra:
		options['REPEATER_LIST'] = 'y'
	lto_options = ('LTO=1',) if args.lto or args.variant == 'full' else ()
	if args.tetra:
		# Leave the codec region untouched and keep every voice mode in this profile.
		version += '-tetra'
		preset = 'custom'
		options.update(TETRA='y', NET_PPP='n', DMR_IP_GATEWAY='n', SATELLITE_TLE='n',
		               LANG_ES='y', LANG_DEFAULT_ES='y')
		if args.tetra_board == 'dm1801pro':
			options.update(UI_KAWAII='n', MONITOR_SCAN='n', CW='n')
	# The board registry first, by itself: its rule reads every board's switches, and the CONFIG_ values below
	# reach it through the environment (CONFIG_NET_HTTP=y stops on a board without TCP)
	run('make', 'BOARD=' + args.tetra_board, 'CROSS=' + args.cross, 'registry', cwd=tree)
	run('make', '-j%d' % args.jobs, 'BOARD=' + args.tetra_board, 'CROSS=' + args.cross, 'GITVERSION=' + version,
	    'GITDIRTY=', 'RFOUNDRY_GIT_TIME=' + git_time, 'RFOUNDRY_PRESET=' + preset, *variant, *bench_options, *extended_options, *lto_options,
	    *(f'CONFIG_{name}={value}' for name, value in options.items()), *dstar_options, *p25_phase2_options, 'all', 'stack-check', cwd=tree)


if __name__ == '__main__':
	main()
