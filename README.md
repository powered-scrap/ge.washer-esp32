# washer-esp32: replace a broken washer timer with an ESP32

The mechanical timer in many top-load washers is the part that fails. A replacement costs a
lot, if you can still find one. This project replaces it with a cheap **ESP32 4-relay board**
running [ESPHome](https://esphome.io), plus two relay modules. The ESP32 runs the whole wash
itself, and you drive it from a web page on your phone.

![The web page served by the ESP32, mid-wash: time left, program buttons with estimated times, relays, this wash's steps, and the programs table](docs/images/web-page.png)

*The page the ESP32 serves, during a Heavy duty wash (demo data).*

**Replaces the GE 175D2750G004 timer (Kingston M280)**, the mechanical timer in the
**GE WCXR1070T4WW** top-load washer.

Built and used on a **GE WCXR1070T4WW** top-loader. The firmware and web pages fit most
top-loaders that have a mechanical timer, a pressure (level) switch, hot and cold valves, a
drain pump and a reversing motor. The **wiring** in `docs/` is for the WCXR1070T4WW: on any
other washer, work it out from that washer's own wiring diagram.

### Which timers and washers this covers

The timer in the prototype is labelled **GE 175D2750G004** (made by Kingston, **M280**). GE's
service part for it is **WH12X1000**, which is discontinued. Parts sites list WH12X1000 as the
same part as:

| Number | What it is |
|---|---|
| **WH12X1000** | GE service part number (discontinued, no substitute listed) |
| **175D2307P013** | Older GE timer number that WH12X1000 replaces |
| **175D2750G004** | Number on the prototype's timer label (Kingston **M280**) |
| AP2045830, PS269722, 278176, AH269722, EA269722 | Parts-store numbers for WH12X1000 |

**Washers listed for the WH12X1000 timer.** This is a partial list (50 of the 74 models one
parts site lists):
- **WCXR1070**: T2AA, T2WW, T3AA, T4WW, T5AA, T5WW, T8WW, TAAA, TAWW, TBWW, A0AA, A0WW, A1WW
- **WBXR1060**: T2AA, T2WW, T3WW, T4AA, T4WW, T5AA, T5WW, T8WW, TAWW, TBWW, and others
- **VBXR1070**: W0AA, W0WW, W1AA, W1WW
- **VBXR1090**: B0WW, B0CC
- **VBXR1060** and **YBXR1060**: several versions each
- **S1070**: A0WW, A1WW, A2WW

Washers that use the same timer should have the same timer-plug wiring, but **only the
WCXR1070T4WW has been checked**. On any other model, compare each wire against that washer's own
wiring diagram before you connect anything. Where they differ, the washer's diagram wins. Part
numbers come from parts-retailer listings, and GE may list them differently.

> ## ⚠ Safety first
> - **This is mains wiring (120 V), a motor and water.** Mistakes can start a fire, flood the
>   house or kill you. Unplug the washer at the wall before every step. If you're not
>   comfortable working on mains wiring, don't build this.
> - **Wire the lid switch.** This design uses the washer's own lid switch as an input. Opening
>   the lid stops the motor at once (spin and agitate), and a broken lid wire reads as "open".
>   Don't skip it or bridge it.
> - **No warranty, no certification.** The original timer was part of a safety-listed product;
>   this is not. You use it at your own risk (MIT licence, see [LICENSE](LICENSE)).
> - Test every safety function yourself before the first real wash
>   ([WIRING.md → Test order](docs/WIRING.md#test-order)).

## What it does

- **Programs:** Normal wash (7/3/7/7 min), Heavy duty (14/5/6/8 min), Custom (your own times),
  Rinse only, and Spin / empty. Optional double rinse.
- **Water temperature** on the page for the wash, rinse and spray (hot, warm = both valves, or cold).
- **Spray rinse:** short water bursts during the first spin, with adjustable length and spacing.
- **Fills until the level switch says full**, with a per-temperature time limit that it learns.
  The drain time follows how long the fill took.
- **Board-hosted web page** at `http://washer.local/washer`:
  - live stage and countdown, with the time left and the finish time;
  - relays, water level and lid;
  - start, pause and stop buttons, each showing its expected time;
  - all settings;
  - the last 40 washes, stored in the board's flash.
  No other computer is needed.
- **Settings survive** power cuts and updates.
- **Optional recorder** (`monitor/washmon.py`, one Python file) on any always-on computer.
  It keeps every event of every wash in SQLite and serves a second page with the full history.
- **`washerctl`** command-line tool.
- **Learns its timings** from your real washes, so the time-left estimates get better with use.

### Safety rules (enforced on the ESP32 itself, whatever the page or network does)

- **Lid open → motor off** at once, and it won't start until the lid is shut.
- **No flood:**
  - A water valve can't open while the tub reads full (raw pin, no delay).
  - It can't open while the pump runs, except for spray bursts during a running spin.
- **Fill timeout:** valves close, the tub is drained, and the page shows a FAULT.
- **Water in a spin:** if the tub reads full during a spin, the motor stops, the pump keeps
  draining, and the page shows a FAULT.
- **The motor direction relays switch only with the motor off:** 2 s after a stop, 20 s after a spin.
- **The pump never runs during a fill.**
- **Every reset or update leaves every relay off.**
- **Wi-Fi loss doesn't stop a wash**, and the board never reboots itself mid-wash.

## Hardware

| Part | Job |
|---|---|
| **ESP32_Relay 4** board (ESP32-WROOM-32E, 4× 10 A relays, 7-30V input) | Controller. RY1 hot valve, RY2 cold valve, RY3 pump, RY4 motor trigger |
| 1-ch **30 A** relay module, 12 V coil (SLA-12VDC-SL-C) | Motor on/off |
| 4-ch 10 A opto relay module | Motor direction (agitate / spin) |
| 12 V DC adapter, at least 1 A | Power (no 120 V reaches the ESP32 board's power input) |
| 15 A fuse, terminal block, wire, wire nuts, connectors | See [docs/PARTS.md](docs/PARTS.md) |

| Signal | GPIO | Active |
|---|---|---|
| Hot valve (RY1) | 32 | HIGH |
| Cold valve (RY2) | 33 | HIGH |
| Pump (RY3) | 25 | HIGH |
| Motor (RY4 → 30 A module IN) | 26 | HIGH |
| Direction (4-ch module IN1 + IN2) | 17 | LOW |
| Level "not full" (switch to GND) | 13 | LOW = below full |
| Level "full" (switch to GND) | 4 | LOW = full |
| **Lid switch to GND** | **27** | **LOW = lid shut** |
| Status LED | 23 | |

## Getting started

1. **Read [docs/WIRING.md](docs/WIRING.md)** and print
   [docs/wiring-picture.pdf](docs/wiring-picture.pdf): two pages, with every wire numbered.

   | Side 1: 120 V wires | Side 2: low-voltage wires and lid switch |
   |---|---|
   | [![Wiring picture, side 1](docs/images/wiring-side1.png)](docs/wiring-picture.pdf) | [![Wiring picture, side 2](docs/images/wiring-side2.png)](docs/wiring-picture.pdf) |

2. **Install ESPHome:** `pipx install esphome` (or see esphome.io).
3. **Secrets:** copy `firmware/secrets.example.yaml` to `firmware/secrets.yaml` and fill it in.
   That's your Wi-Fi, the API key (the file shows how to make one), and the OTA, web and
   fallback passwords. `secrets.yaml` is git-ignored: keep it that way.
4. **Timezone:** set `timezone:` at the top of `firmware/washer.yaml`.
5. **First flash, on the bench**, with the board *not* in the washer and *not* on the 12 V
   adapter. Wire a 3.3 V USB-serial adapter to the 6-pin header:
   - adapter TXD → **RX**, adapter RXD → **TX**;
   - GND → **GND**, and adapter 5V → **5V**.

   Enter download mode: hold **IO0**, tap **EN**, release IO0. Then:
   ```
   esptool --port /dev/ttyUSB0 read-flash 0 0x400000 factory-backup.bin   # keep the original firmware
   cd firmware && esphome run washer.yaml --device /dev/ttyUSB0
   ```
   After this, update over Wi-Fi with `esphome run washer.yaml --device washer.local`
   (washer idle only).
6. **Bench test:** with the board on its 12 V adapter (USB-serial unplugged), run
   `./washerctl test 1` … `test 4` and `./washerctl test dir`. `test 4` (the motor relay)
   only clicks with the lid input shut: on the bench, put a jumper from GPIO27 to GND, and
   check it *doesn't* click without the jumper.
7. **Wire it into the washer** following WIRING.md, and do **every step of its Test order**,
   including the lid test.
8. Open `http://washer.local/washer` (or the board's IP) and read
   **[docs/USER-GUIDE.md](docs/USER-GUIDE.md)**.

## Repository layout

| Path | What |
|---|---|
| `firmware/washer.yaml` | ESPHome firmware: programs, timers, every safety rule |
| `firmware/washlog.h` | On-board wash history (flash) and event log, and serves `/washer` |
| `firmware/ui-esp.html` → `make_ui.py` → `washer_ui.h` | The board's web page (run `make_ui.py` after editing the HTML) |
| `firmware/secrets.example.yaml` | Template for your private `secrets.yaml` |
| `monitor/washmon.py`, `monitor/ui.html`, `monitor/washmon.service` | Optional recorder with full history, and a systemd unit |
| `washerctl` | Command-line control |
| `docs/WIRING.md`, `docs/wiring-picture.pdf`, `docs/wiring.txt` | Wiring: steps and tables, printable picture, netlist |
| `docs/images/` | README pictures: the web page and previews of the two wiring pages |
| `docs/diagram/` | Source of the wiring picture (`python3 make_diagram.py out.html`) |
| `docs/PARTS.md` | Parts list |
| `docs/USER-GUIDE.md` | How to use it day to day |

## Status and known limits

- Built, and used for real washes, on one GE WCXR1070T4WW. The pin map and the hot valve, cold
  valve, pump, motor, direction, level switch, drain timing and spray rinse were all checked
  on that machine.
- **The lid-switch input has not yet been tested on a washer.** The prototype ran with its lid
  switch bypassed. The firmware's lid logic has been compiled and reviewed, but not run with a
  real lid switch. That's why the lid test in WIRING.md is mandatory.
- The no-flood valve interlocks were reviewed in code, but no fault was forced on the hardware
  to test them.
- The board's **5V** screw powering the direction module is unconfirmed. The prototype used a
  separate 5 V supply. See WIRING.md.
- The ESP32 can't read the washer's load-size knob: you set the same size on the page.
- The board page and API use HTTP Basic auth, which isn't encrypted. Keep the board on your home
  network and never forward its ports to the internet. The recorder has no login of its own,
  and only answers private-network addresses.

## Security

- **Keep it on your home network.** Never forward the board's or the recorder's ports to the
  internet, and don't put them behind a public reverse proxy.
- **Change every placeholder** in `secrets.yaml`. The build fails until you replace the API key,
  but it can't tell whether you changed the passwords.
- **The board's page uses HTTP Basic auth** (ESPHome's `web_server`), which isn't encrypted.
  Like any ESPHome device, a browser that is logged in to it could in principle be tricked by a
  malicious website into pressing one of its buttons. To limit this, close the board page when
  you're done. Even then, the board's own rules stay in force: no water while full, no water
  while pumping, and no motor with the lid open.
- **The recorder has no login.** Instead:
  - it answers only private-network addresses;
  - it accepts commands only as JSON from its own page, so other websites can't send them;
  - it refuses requests that arrive under a hostname it doesn't know (this guards against DNS
    rebinding). If you open it by a name other than this machine's hostname, add that name to
    `WASHMON_HOSTNAMES`.
- **`washerctl ota` refuses to update unless the washer is idle** with every relay off.
  `--force` overrides this, for a board that can't be reached.

## Building notes

- Tested with **ESPHome 2026.8.1** (Arduino framework). `firmware/washlog.h` uses ESPHome's
  web-server internals to serve `/washer`, so a much newer ESPHome may need small changes. If so,
  the build fails at compile time; it won't misbehave at run time.
- These low-cost ESP32 relay boards vary between batches. This design doesn't use the board's
  onboard 120 V power supply (L / N stay empty). See the
  [Home Assistant community warning](https://community.home-assistant.io/t/esp32-4channel-relay-board-ac-30a-x4-warning/958817)
  about these boards. The valves and pump draw well under 1 A; the motor goes through the 30 A module.

## Credits

The board's pin map comes from
[devices.esphome.io: AC DC ESP32 Relay x4](https://devices.esphome.io/devices/ac-dc-esp32-relay-x4),
and the
[ESP32WRM Relay X4 board notes](https://github.com/jcassel/OctoPrint_SIOControl_Firmware/wiki/ESP32WRM-Relay-X4-Board-Info).
GE and the model numbers named here are only used to say which washer this was built for.
This project isn't affiliated with or endorsed by GE Appliances.
