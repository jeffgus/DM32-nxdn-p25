# Factory Classic display style (DM-32UV)

This optional visual style is inspired by the original radio interface, without distributing the factory firmware, its artwork or the AMBE codec. All seven menu entries have independently drawn icons (including the gold Z, antenna and wrench); the larger numeric bitmap is derived from the bundled OFL-1.1 JetBrains Mono font. The existing Pink, RadioFoundry and Centered Home styles remain selectable.

## Select on the radio

Menu → Settings → Display → Visual style → Factory Classic. Exit to Home. The style is stored in the existing style setting; choose another style to return. Factory Classic stays selected on supported color displays across Home/menu transitions, including Wires-X Find Node. The theme remains a separate setting.

The About page lists lyra XE1POC for DM32-NXDN-P25 alongside the upstream RadioFoundry maintainers. WG5EEK contributed Factory Classic.

## Build and install (experimental)

Use the repository's documented GCC 14.3.0 C-SKY toolchain and build from the root of this branch:

```sh
sh tools/bootstrap_toolchain.sh
sh tools/bootstrap_newlib.sh
python3 tools/build_current.py --jobs 4
```

The Full preset keeps DMR, P25, NXDN, YSF, M17 and D-STAR, with Satellite, Monitor Scan and CW off by default. Do not enable Satellite if you want M17 and D-STAR in the same build. The standard build produces a codec-free image at `build/current/build/dm32/rfoundry_dm32.bin`. For distribution, use the existing Firmware workflow's verified BIN and matching rfoundry-release/1 JSON from its artifact, or package the local build as documented in the workflow. For a custom local flasher, choose Custom local BIN, load the corresponding JSON manifest first, then the codec-free BIN. Keep the backup option enabled; never substitute a private codec-merged image. If your web flasher has no local upload option, use the documented RadioFoundry local flashing method with the correct image format, not its stock-firmware codec selector.

Keep a working firmware and codeplug backup. The follow-up Classic UI and Wires-X Find Node return were tested on a physical DM-32UV by WG5EEK. Full CI and broader mixed-mode on-air validation remain pending. No AMBE material or factory bitmap data is included.

## Verification

Run `make -C build/current/tests/host check-classic-ui` after building. The simulator checks that the setting survives a reboot, shows the fork and upstream credits in About, and renders the seven menu icons, RSSI and VHF/GHz tuning on both the 240×320 display and the inset geometry. The public artwork still needs verification on a physical DM-32UV.

## Multimode layout follow-up

Factory Classic provides persistent channel, frequency, zone and signal information on the supported home display geometries, with idle S0 meters and protocol-specific caller/access details where available. The A/B panes retain independent zone and channel information. Last-heard information is retained on the supported digital home paths, and menu return restores the saved style rather than selecting a different one. Specialized operational screens may retain their existing layouts.

The follow-up shares only transient UI-task splash/menu text scratch; it leaves RF protocol workspaces, task stacks and dual-watch scheduling unchanged. Diagnostic logging is controlled by the upstream logging patch, not this UI patch.

The expanded Classic checks exercise digital idle/RX/TX, menu return, Wires-X Find Node/Connect by ID and search timeout, and dual-zone display on both geometries. `make -C build/current/tests/host uiFlowTestClassicRam` builds the splash-enabled variant; run that executable with `--classic` to exercise the shared workspace. Local targeted checks passed; full upstream CI is required before integration.
