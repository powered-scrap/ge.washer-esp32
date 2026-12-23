# Parts

| Qty | Part | Role |
|---|---|---|
| 1 | **ESP32_Relay 4** board: ESP32-WROOM-32E, 4× SRD-05VDC-SL-C 10 A relays, 7-30V input (sold as "ESP32 4-channel relay board, AC/DC") | The controller. RY1 hot valve, RY2 cold valve, RY3 pump, RY4 triggers the 30 A module. Pin map: [devices.esphome.io](https://devices.esphome.io/devices/ac-dc-esp32-relay-x4). |
| 1 | 1-ch **30 A** relay module, **SLA-12VDC-SL-C** (12 V coil), high/low trigger jumper | K4: motor on/off. Jumper on **L**. |
| 1 | 4-ch 10 A opto-isolated relay module (pins GND IN1–IN4 VCC, JD-VCC jumper) | K5: motor direction (CH1 + CH2). |
| 1 | **12 V DC wall adapter**, at least **1 A** | Powers the ESP32 board (7-30V) and K4's coil. Round tip cut off. |
| 1 | 3.3 V USB-serial adapter (CP2102 or similar) | First flash only; after that, updates go over Wi-Fi. |
| 1 | 15 A fuse and inline holder | In the 120 V hot (R2) feed. |
| 1 | Terminal block rated 20 A or more | The blue join (6 wires). |
| 5+ | Wire nuts | Caps (R13, R3, the lid switch's old wires), R2 to the fuse lead, the adapter −. |
| 2 | Insulated female push-on (spade) connectors to fit your lid switch | New low-voltage wires onto the lid switch. |
| 1 | 1 kΩ resistor (recommended) | GPIO27 to 3V3: extra wetting current for the lid switch contacts. |
| — | Wire: 14 AWG in red, blue, yellow (120 V); 22 AWG in red, black, orange, green (low voltage) | |
| 1 pack | Female Dupont jumper wires (F-F, 20 cm) | Onto header pins (4-ch module, GPIO header, 6-pin header). Cut one end off where the other side is a screw or a harness wire. |
| 1 | Plastic enclosure, UL94 V-0 | Mount it high and dry, away from water and the motor. |

## Fallbacks

| Part | When |
|---|---|
| 2× more 30 A modules (one per pole) | Replace K5 if its 10 A contacts ever pit or weld. |
| Separate 5 V supply | Only if the ESP32 board's 5V screw doesn't power the 4-ch module (see WIRING.md). |
| 1–2.2 kΩ resistors | Extra pull-ups on GPIO13 / GPIO4 if the level-switch inputs flicker. |
