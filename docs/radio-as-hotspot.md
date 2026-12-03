# A DM-32UV as a dedicated hotspot

A DM-32UV with a faulty power switch or a dead speaker can still be a good DMR or M17 hotspot. Hotspot mode doesn't
use the speaker, the microphone, the AMBE codec or Codec 2: the radio only passes frames between the host and the
air.

## Power switch bypass

The power knob doesn't carry the supply on its own. At start-up the firmware sets a power latch (GPIO 0x11) that
holds the supply on in parallel with the switch. A second pin (GPIO 0x10) tells the firmware when the knob is turned
off. The firmware then saves its state and drops the latch.

On a unit whose switch makes poor contact, bridge it:

- On the main board, solder the **BAT** and **SW** pads together.
- The radio then boots as soon as a battery (or a battery eliminator) is connected, and stays on.
- Power it off by removing the battery or switching off the supply.

The switch has two pins, part of the volume knob on the top board. As measured on one unit, it only connects the
BAT and SW pads. The off signal (GPIO 0x10) therefore comes from the main board watching SW. With the pads bridged,
SW always carries the battery voltage and the firmware always reads the knob as on. A damaged top board (channel
knob, volume, LEDs) can't switch the radio off.

This was done on one unit with a shaky switch and a damaged top board: it boots and stays up with the pads bridged.
The firmware needs no change.

Instead of a solder bridge, a small toggle switch wired across BAT and SW gives the radio a working power switch
again. The firmware treats it as the knob: switching off saves the state and powers down normally.

## Setup

- Settings > Power saving > **Auto power off**: off, so an idle hotspot doesn't shut down.
- Lowest TX power that reaches your radios. A handheld isn't made for a hotspot's duty cycle.
- For 24/7 use, a battery eliminator (a dummy battery with a DC input, 7.4–8.4 V) is better than a Li-ion pack kept
  on charge.
- Host: Pi-Star, WPSD or MMDVMHost on a Raspberry Pi, a USB MMDVM modem on the programming cable's port
  (`/dev/ttyUSB0`, 115200), simplex. DMR uses timeslot 2 only. The `MMDVM.ini` settings, including an M17-only
  set-up, are in RadioFoundry's `docs/user/14-hotspot.md` (in the `build/current` tree after a build).
- M17: the host codes the frames (MMDVMHost with `[M17] Enable=1`, M17Gateway for reflectors). The radio sends them
  as 4FSK and passes what it hears back up. The hotspot screen then shows M17, the CAN and the last call.
- The radio enters hotspot mode by itself when the host opens the port and sends its first request. It leaves it when
  the host goes quiet for 20 s.
- The radio doesn't boot with the programming cable plugged in: plug the cable in after power-on.

## Flashing

As any DM-32UV, with the web flasher. With the switch bridged, enter update mode by holding PTT and SK1 while
connecting the battery, then plug in the cable.
