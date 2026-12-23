# Wiring: GE WCXR1070T4WW timer → ESP32 controller

Replaces the washer's mechanical timer, **GE 175D2750G004 (Kingston M280)**.

> ⚠ **120 V, a motor and water.** Unplug the washer at the wall before every step and
> keep it unplugged until the checks in "Test order" say otherwise. If you're not
> comfortable working on mains wiring, don't build this. No warranty (see LICENSE).

**Read first.** The wire colours and timer-plug positions (R1–R24) below are what we
found on one WCXR1070T4WW, checked against its wiring diagram and photos of the plug.
Your washer's own wiring diagram (usually folded inside the control console or taped
behind the back panel) is the authority. If anything here disagrees with it, or with
your meter, believe the washer and stop.

The printable version is **[`wiring-picture.pdf`](wiring-picture.pdf)**: two landscape
pages (120 V side, low-voltage side), every wire drawn and numbered 1–36 exactly as in
the table below.

## What goes where (overview)

| Part | Job |
|---|---|
| **ESP32 board** ("ESP32_Relay 4": ESP32-WROOM-32E + 4 onboard 10 A relays) | The controller. **RY1** hot valve, **RY2** cold valve, **RY3** drain pump, **RY4** switches the motor relay's input. Powered from a 12 V adapter on its **7-30V / GND** screws. Its **L / N** screws stay **empty**: no 120 V goes to the ESP32 board's power input. |
| **30 A relay module** (1 channel, 12 V coil, SLA-12VDC-SL-C, jumper on **L**) | **K4**: motor on/off. |
| **4-channel 10 A relay module** (opto-isolated, JD-VCC jumper) | **K5**: motor direction, CH1 + CH2 driven together. Off = agitate, on = spin. CH3 and CH4 unused. |
| Washer **level switch** | Reused as a dry contact: "full" and "not full" to two GPIOs. |
| Washer **lid switch** | Reused as a dry contact: lid shut connects GPIO27 to GND. |

Hot path, chained screw to screw (no hot bus): R2 **red/black** → **15 A fuse** →
30 A module COM → RY1 COM → RY2 COM → RY3 COM.

The **blue join** is one terminal block that ties together all three **dark blue** wires
(R16, R21 and a third), 30 A NO, CH1 NO and CH2 NC: the motor's hot side.

## Step 1: cut the timer out

The timer to remove is the **GE 175D2750G004** (made by Kingston, **M280**).

1. Unplug the washer. Photograph the timer plug from both sides.
2. Cut every wire close to the timer plug, so each one keeps as much length as possible.
   Label each wire with its plug position (R1…R24) as you cut.
3. The two loose ends that are not used, **R13 orange/black** and **R3 orange**, each get
   their own wire nut (wires 1 and 2). **R13 can be live.**

## Step 2: the lid switch (the washer's own)

The washer already has a lid switch. On this model it sits in the 120 V neutral feed to
the old timer (it reaches the timer plug as **R3 orange**, which is capped in step 1).
Here it is taken off 120 V completely and becomes a plain on/off contact for the ESP32:
**lid shut = switch closed = GPIO27 connected to GND.** The firmware stops the motor (spin
or agitate) the moment the lid opens, and won't run it until the lid is shut again.

1. Find the lid switch: lift or remove the washer's main top to reach it. It is pressed
   by a tab on the lid.
2. **Pull both of its 120 V wires off.** If a terminal had two wires on it, join those two
   to each other with a wire nut, so whatever else they fed stays connected. Otherwise cap
   each wire alone with its own wire nut. Tape the nuts.
3. Fit two new thin wires (22 AWG, or one 2-core cable) to the switch's terminals, with
   insulated push-on connectors that fit them. Which terminal goes where doesn't matter.
   - If your switch has more than two terminals, use the two that read **closed with
     the lid shut and open with the lid up**.
4. Route the new pair to the ESP32 board away from the 120 V wires, and fasten it so it
   can't reach the motor or the basket.
5. **Wire 35:** one lead → ESP32 **GPIO27**. **Wire 36:** the other lead → **GND** (the
   2nd GND pin of the 6-pin programming header).
6. **Recommended:** a **1 kΩ resistor from GPIO27 to 3V3**. A switch built for 120 V may not
   make reliable contact at the tiny current of the chip's internal pull-up. The resistor
   gives it about 3 mA. The fail-safe still works: a broken wire then reads as "open".

**Fails safe:** if either lid wire breaks or comes loose, GPIO27 reads high = "lid open",
so the motor stays off and the page shows *Lid OPEN*.

## Step 3: every wire, numbered (matches the picture)

Do them in order and tick each one. "New" wires are ones you add. 14 AWG for 120 V,
22 AWG for low voltage. Wires 32–34 reuse the washer's own harness wires (they now run only
to the level switch).

### Side 1: 120 V (thick wires, 14 AWG)

| # | Wire | Goes to | ☐ |
|---|---|---|---|
| 1 | R13 orange/black | wire nut, alone | ☐ |
| 2 | R3 orange | wire nut, alone | ☐ |
| 3 | R2 red/black | 15 A fuse lead (wire nut) | ☐ |
| 8 | 15 A fuse, other lead | 30A COM | ☐ |
| 9 | New red | 30A COM → RY1 COM | ☐ |
| 10 | New blue | 30A NO → blue join | ☐ |
| 14 | 3 dark blue (R16, R21, 3rd) | blue join | ☐ |
| 15 | New blue | join → CH1 NO | ☐ |
| 16 | New blue | join → CH2 NC | ☐ |
| 17 | R17 red | CH1 COM | ☐ |
| 18 | R18 yellow | CH1 NC | ☐ |
| 19 | R19 yellow | CH2 NO | ☐ |
| 20 | New yellow | CH1 NC → CH2 NO | ☐ |
| 21 | R20 violet/white | CH2 COM | ☐ |
| 27 | R5 gray | RY1 NO | ☐ |
| 28 | New red | RY1 COM → RY2 COM | ☐ |
| 29 | R15 tan | RY2 NO | ☐ |
| 30 | New red | RY2 COM → RY3 COM | ☐ |
| 31 | R9 black | RY3 NO | ☐ |
| J | 30 A module **trigger jumper** (not a wire) | on **L**, if your module has an H/L jumper (see K4 below) | ☐ |

### Side 2: low voltage (thin wires, 22 AWG)

| # | Wire | Goes to | ☐ |
|---|---|---|---|
| 4 | Adapter + | ESP32 7-30V | ☐ |
| 5 | Adapter − | wire nut | ☐ |
| 6 | New black, thin | that nut → ESP32 GND | ☐ |
| 7 | New black, thin | that nut → 30A DC− | ☐ |
| 11 | New red, thin | 30A DC+ → ESP32 7-30V | ☐ |
| 12 | New black, thin | 30A DC− → RY4 COM | ☐ |
| 13 | New green, thin | 30A IN → RY4 NO | ☐ |
| 22 | New red, thin | blue JD-VCC → ESP32 5V | ☐ |
| 23 | New black, thin | blue GND → ESP32 GND | ☐ |
| 24 | New orange, thin | blue VCC → ESP32 3V3 | ☐ |
| 25 | New green, thin | blue IN1 → ESP32 GPIO17 | ☐ |
| 26 | New green, short | blue IN1 → IN2 | ☐ |
| 32 | R1 yellow/black | 6-pin header GND (1st) | ☐ |
| 33 | R11 brown | ESP32 GPIO13 | ☐ |
| 34 | R23 violet | ESP32 GPIO4 | ☐ |
| 35 | Lid switch lead, thin | ESP32 GPIO27 | ☐ |
| 36 | Lid switch other lead | 6-pin header GND (2nd) | ☐ |

## Per-module detail

**Relay terminals:** COM = common, NO = closed when the relay is on, NC = closed when it is off.

### Power: one 12 V DC wall adapter (at least 1 A)

Cut the round tip off and find **+** with a meter: reversed wires can kill the board.

| From | To | Gauge |
|---|---|---|
| Adapter **+** | ESP32 board **7-30V**; a second wire in that screw → 30 A module **DC+** | 22 AWG |
| Adapter **−** | wire nut → ESP32 board **GND** and → 30 A module **DC−** | 22 AWG |
| ESP32 board **5V** | 4-ch module **JD-VCC** (jumper removed) | 22 AWG |
| ESP32 board **L**, **N** | **empty** | — |

**The 5V screw:** the board's relays have 5 V coils, so its 7-30V input makes a 5 V rail,
and the vendor marks 7-30V / GND / 5V as one block. If the 4-ch module doesn't click on
`washerctl test dir`, measure that screw with the adapter on. If it doesn't give 5 V, feed
JD-VCC from a separate 5 V supply instead, with that supply's **−** tied to the board's GND.

Load on the adapter, worst case: about 0.45–0.8 A (ESP32 with Wi-Fi, up to 6 relay coils
at 5 V, and the 30 A module's 12 V coil). **1 A is the smallest adapter that is enough.**

### RY1: hot valve (onboard, 10 A), GPIO32

| COM | NO | NC | Gauge |
|---|---|---|---|
| From 30 A COM (in), to RY2 COM (out) | R5 **gray** | — | 14 AWG |

The washer's temperature knob must stay on **WARM** for gray to reach the hot valve
(the knob is no longer used for anything else: water temperature is set on the web page).

### RY2: cold valve (onboard, 10 A), GPIO33

| COM | NO | NC | Gauge |
|---|---|---|---|
| From RY1 COM (in), to RY3 COM (out) | R15 **tan** | — | 14 AWG |

### RY3: drain pump (onboard, 10 A), GPIO25

| COM | NO | NC | Gauge |
|---|---|---|---|
| From RY2 COM | R9 **black** | — | 14 AWG |

### RY4: switches the 30 A module (onboard), GPIO26

| COM | NO | NC | Gauge |
|---|---|---|---|
| 30 A module **DC−** | 30 A module **IN** | — | 22 AWG |

RY4 closing pulls IN to DC−, which turns the 30 A module on (jumper on **L**). The grounds
are shared, which is fine: IN only ever sees RY4's dry contact, never a GPIO.

### K4: motor on/off (30 A module)

Big screws, top to bottom: NC, NO, COM. Small screws: IN, DC−, DC+.

**Trigger jumper → L.** If the module has an H/L (high/low trigger) jumper, put it on **L**
(low-level trigger): RY4 turns the module on by pulling IN down to DC−. On **H** the motor
won't run. On the prototype, a jumper left on H was exactly why agitate didn't work at first.
If your module has no jumper, it must be a low-level-trigger module.

| COM | NO | NC | Gauge |
|---|---|---|---|
| 15 A fuse lead, and a new red to RY1 COM | **Blue join** | — | 14 AWG |

### K5: direction (4-ch module, CH1 + CH2 together), GPIO17

| Channel | COM | NC (off = agitate) | NO (on = spin) | Gauge |
|---|---|---|---|---|
| CH1 | R17 **red** | R18 **yellow** + jumper to CH2 NO | **Blue join** | 14 AWG |
| CH2 | R20 **violet/white** | **Blue join** | R19 **yellow** + jumper from CH1 NC | 14 AWG |

- Agitate (relay off): red to yellow, violet/white to blue. Spin is the reverse.
- **If agitate turns the wrong way:** swap red and violet/white at the COM terminals.
- Low-voltage pins, left to right: GND, IN1, IN2, IN3, IN4, VCC. GPIO17 → IN1, short jumper
  IN1 → IN2, VCC → **3V3**, GND → board GND, JD-VCC → board **5V**, JD-VCC jumper **off**.
- These contacts are 10 A. They are only safe because the firmware never switches them
  under load (it changes direction only with the motor off, 2 s after a stop and 20 s
  after a spin). If they ever pit or weld, use two more 30 A modules, one per pole.

### Inputs: dry contacts, low voltage only

| From | To | Reads |
|---|---|---|
| R1 **yellow/black** (level switch 7, common) | 6-pin header **GND** (1st) | — |
| R11 **brown** (level switch 15, "not full") | **GPIO13** (internal pull-up) | LOW = below full |
| R23 **violet** (level switch 16, "full") | **GPIO4** (internal pull-up) | LOW = full |
| Lid switch, lead 1 | **GPIO27** (internal pull-up; 1 kΩ to 3V3 recommended) | LOW = lid shut |
| Lid switch, lead 2 | 6-pin header **GND** (2nd) | — |

With the timer gone, R1, R11 and R23 run only to the level switch, so they're reused as
they are. If an input flickers, add 1–2.2 kΩ pull-ups from GPIO13 and GPIO4 to 3V3 too.

## Test order

1. **Washer unplugged, meter on ohms:**
   - Level switch R1 to R11: **closed** with the tub empty.
   - Lid pair (wires 35–36, not yet on the board): **closed** with the lid shut, **open**
     with it up.
2. **Washer plugged in, board not connected:** R1, R11, R23 and both lid wires each read
   **0 V** AC to the cabinet. Anything else means a 120 V wire is still on that switch:
   unplug and find it.
3. **Bench: board on the 12 V adapter, USB-serial unplugged, nothing on the relay contacts:**
   - The 30 A module's jumper is on **L** (tick item J).
   - `washerctl test 1` to `test 3`: RY1 to RY3 click in turn. `washerctl test 4`: RY4 and
     the 30 A module click (with the lid input shut, or a jumper from GPIO27 to GND).
   - `washerctl test dir`: the 4-ch module's CH1 and CH2 click.
   - `washerctl status`: short each input to GND in turn and watch it change.
4. **Wired, washer plugged in, tub empty:**
   - `washerctl manual fill-cold` stops by itself at full.
   - `washerctl manual drain` empties it.
5. **Agitate**, a few seconds with water in: check the direction.
6. **Lid test (empty tub):** start `washerctl manual spin`, then lift the lid. The motor
   must stop at once and the page must show *Lid OPEN*. Shut it: it runs again. Do the
   same during agitate. **Don't use the washer until this works.**
7. **First full wash:** Normal wash from the web page, and watch it the whole way through.
