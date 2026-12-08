# Network services over the cable (DM-32UV)

What the radio's network features are, which of them this branch's image has, and what each costs, written so the
decision to keep or drop them can be made later. **Nothing was changed for this document.**

**As of:** 2026-11-25, this branch's image (hotspot off; `docs/ram-report.md`).

**Sources:** the built tree's own documents (`build/current/docs/user/15-usb-network.md`,
`docs/spec/tcp-services.md`, `docs/build-config.md`, `docs/user/23-radios.md`) and the build's switches. None of it
was tried on a radio here.

## How the computer reaches the radio

The DM-32UV has no USB port, so everything here runs on the programming cable's serial line. None of it goes over
the air, except IP over DMR (below).

1. The computer runs `sudo tools/rfoundry_ppp.sh /dev/ttyUSB0` (pppd; Linux or macOS).
2. The radio switches the cable to a network link (PPP) by itself when pppd starts.
3. The radio gives the computer an address made from the DMR ID (12.x.y.z) and answers at the neighboring address.
4. `--stop` hangs up, and the cable goes back to programming and the debug link.

Speed is about 10 KB/s at 115200 baud. While the link is up, the cable is not available to the codeplug editor or
the flasher.

## Services

"TCP services" (`CONFIG_NET_TCP`) is not a feature by itself: it is the small TCP stack that the servers marked TCP
below run on. Each service has its own switch.

| Service | Runs on | Switch | In this image | What it is for |
|---|---|---|---|---|
| HTTP status page | TCP, port 80 | `CONFIG_NET_HTTP` | no (since 2026-12-08: its 4.7 KB of flash went to D-STAR call routing) | A read-only page in a browser (details below) |
| KISS over TCP | TCP, port 8001 | `CONFIG_NET_KISS` | yes | APRS programs (Xastir, YAAC, APRSdroid) use the radio as their TNC. Needs **KISS on USB** on in Tools > APRS. The radio sends only packets from your own call sign |
| Web control | TCP, port 80 | `CONFIG_NET_WEBCTL` | no | The radio's front panel in a browser: live screen, clickable keys, PTT, receive audio. Replaces the status page when on |
| Hamlib rig control | TCP, port 4532 | `CONFIG_NET_RIGCTL` | no | Loggers, SDR and satellite programs read and set the frequency, read the mode and S meter, key PTT |
| APRS-IS client | TCP | `CONFIG_NET_APRSIS` | no | The radio logs in to an APRS-IS server itself; the computer must forward its traffic to the Internet |
| Codeplug over TFTP | UDP, port 69 | `CONFIG_TFTP` | yes | Read and write `codeplug.bin` with any TFTP client (`curl`). A write is checked before it is stored |
| ID database over TFTP | UDP, port 69 | `CONFIG_TFTP_IDDB` | yes | Read and write `iddb.bin`, the RadioID contact database |
| Find by name | UDP (mDNS) | `CONFIG_MDNS` | yes | The radio answers as `rfoundry-<DMR ID>.local` and advertises its services |
| Debug link, CPS and MMDVM over UDP | UDP, port 3334 | part of the link | yes | The serial tools, reachable while the cable is a network link |
| IP over DMR | the link + RF | `CONFIG_DMR_IP_GATEWAY` | yes | Packets to another radio's address (12.x.y.z from its ID) go out as DMR packet data on the current channel. The tree's docs call this host tested only |
| Control station | the link | `CONFIG_DMR_CONTROL_STATION` | yes | Dispatch software (TRBOnet, SmartPTT) uses the radio as its control station |
| USRP audio | UDP, port 34001 | `CONFIG_NET_USRP` | no | AllStarLink and DVSwitch hear and talk through the radio |
| SNMP | UDP, port 161 | `CONFIG_SNMP` | no | Monitoring with an SNMP manager |

## The HTTP status page

`http://<radio address>/` in a browser. It shows; it does not control.

| Address | Gives |
|---|---|
| `/` | A page refreshed every 3 seconds: a status table and a picture of the radio's screen |
| `/status` | The status as JSON: firmware version, uptime, state (idle, rx, tx, tx denied), zone, channel, frequencies, mode, bandwidth, power, signal level, squelch, battery; on a DMR channel its IDs and call details |
| `/api/screen.bmp` | The display's contents as an image |
| `/api/view` | The firmware's diagnostic views as JSON (the same ones the debug link reads) |

Uses: watching the radio from a computer, taking screenshots, and scripts that log signal level or state. Over the
cable a large color screen takes up to a few seconds to update.

## What they cost

| Item | RAM | Flash | Basis |
|---|---|---|---|
| HTTP status page | 2,184 | 4,668 | measured (`ram-report.md`) |
| TCP stack with KISS over TCP | 3,208 | 5,860 | measured, with HTTP already off |
| Both together | about 5,400 | about 10,500 | the sum of the two; that build was not made |
| TFTP | about 100 | | the tree's `build-config.md`, not measured |
| Find by name (mDNS) | about 400 | | the same |
| Web control, if turned on | about 1,000 | about 12,000 | the same |
| Rig control, if turned on | about 800 | | the same |

The image has 10,056 bytes of main RAM free now. Dropping TCP and the status page would make that about 15,400.
The PPP link, the IP gateway, TFTP and find-by-name were not measured as a group; `tools/ram_matrix.sh` can do it.

## State of testing

- The upstream radio reference says the network over PPP and its services work on the DM-32UV. That was written
  before the fork's patches.
- The fork turned the status page off on 2026-11-23 to save RAM; this branch turned it back on when the hotspot
  went.
- Nothing here was run on a radio in this work.

## The decision

| Option | Keeps | Frees |
|---|---|---|
| A. As now | Status page, KISS over TCP, TFTP, find by name | nothing |
| B. Drop the status page (`CONFIG_NET_HTTP=n`) | KISS over TCP, TFTP, find by name | 2,184 B RAM |
| C. Drop TCP (`CONFIG_NET_TCP=n`) | TFTP, find by name, the UDP tools | about 5,400 B RAM |
| D. Swap the status page for web control (`CONFIG_NET_WEBCTL=y`) | A front panel in the browser | costs about 1,000 B RAM and 12 KB flash more |

Questions that settle it:

1. Is the radio ever left cabled to a computer while in use? If not, none of the TCP services is used.
2. Is APRS software on a computer (Xastir, YAAC) part of the plan? If so, keep TCP for KISS.
3. Would screenshots or a browser view of the screen help the UI work? The status page gives them, though the UI
   simulator already renders every screen on the computer.
4. Is the codeplug or the RadioID database loaded with `curl` over the network, or with the web editor over
   serial? TFTP does not need TCP either way.
