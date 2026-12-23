# Bill of materials

Generated from [`hardware/bom.csv`](https://github.com/Normansrule/arc22-scanner/blob/main/hardware/bom.csv) (open it in any spreadsheet) by `tools/build_mfg.py`. **KEEP** = core part, measure your unit · **CANDIDATE** = chosen but not yet validated in this build · **OPTIONAL** = only if a check says so. Buy against the specification, then measure ([MEASUREMENTS.md](MEASUREMENTS.md)).

## Electronics

| ID | Part | Qty | Specification | Where | Status |
|---|---|---|---|---|---|
| E1 | ESP32-S3-N16R8 development board | 1 pc | ESP32-S3-WROOM-1-N16R8 module (16 MB flash, 8 MB octal PSRAM), DevKitC-1 header layout, USB-C — measure your exact board; N16R8 is a memory option not an outline | search: ESP32-S3-DevKitC-1 N16R8 | KEEP |
| E2 | 4.0 in SPI TFT with resistive touch | 1 pc | 480x320, ST7796S driver, XPT2046 touch, 14-pin header (MSP4021-style) — no rigid glass over resistive touch | search: Hosyond 4.0 inch ST7796S XPT2046 | KEEP |
| E3 | Arducam Mini 2MP Plus (or Mini 2MP) OV2640 | 1 pc | SPI + I2C, 8-pin header, S-mount (M12) lens — not an ESP32-CAM / bare OV2640 / Arducam Mega | [link](https://www.arducam.com/arducam-2mp-spi-camera-b0067-arduino.html) | KEEP |
| E4 | Mini breadboard SYB-170 (wiring hub) | 1 pc | 170 tie points, 17 columns x (5+5), ~47 x 35 x 8.5 mm, adhesive back — measure BB_L / BB_W / BB_T; low-current nets only | search: SYB-170 mini breadboard | CANDIDATE |

## Power

| ID | Part | Qty | Specification | Where | Status |
|---|---|---|---|---|---|
| P1 | Li-ion battery pack 3.7 V 4400 mAh (2 x 18650 cells) | 1 pc | 1S2P: two 18650 cells side by side in one wrap, built-in protection, JST-PH lead, ~69 x 37 x 18 mm; sits upright in the handle — keep factory wrapper and leads | [link](https://www.adafruit.com/product/354) | CANDIDATE |
| P2 | bq25185 USB/DC/solar charger with 5 V boost | 1 pc | 5 V / 1 A boost, EN pin, 6 h charge timer, USB-C; sits in the back of the arc, USB-C facing back — boost stalls if switched on into >~200 mA; test before trusting | [link](https://www.adafruit.com/product/6106) | CANDIDATE |
| P3 | 12 mm latching push button (power) | 1 pc | SPDT or DPDT (has a normally-closed contact), panel hole 12.5 mm, <= 22 mm deep incl. lugs; wire C + NC so pushed in = ON | search: 12mm latching push button self-locking | CANDIDATE |
| P4 | JST-XH 2-pin connector pair (RUN pigtail) | 1 set | keyed male + female housings with crimps — unplug before programming | search: JST-XH 2.54 2 pin connector kit | KEEP |
| P6 | JST-PH 2.0 mm 2-pin battery extension 300 mm | 1 pc | female to male, 2 A rated, red = +; carries the battery lead from the handle to the charger at the back of the arc — check red lands on the charger + pin at both ends | search: JST PH 2.0 2 pin extension 300mm (Adafruit #1131 is 500 mm: coil the spare loosely in the bottom bar) | KEEP |

## Controls

| ID | Part | Qty | Specification | Where | Status |
|---|---|---|---|---|---|
| P5 | 12 mm momentary push button (hold-to-scan) | 1 pc | SPST normally open, self-reset; panel hole 12.5 mm; bezel <= 16 mm; <= 20 mm deep incl. lugs — left side of the handle top; measure SBTN_* before printing | search: 12mm momentary push button self-reset | CANDIDATE |

## Audio

| ID | Part | Qty | Specification | Where | Status |
|---|---|---|---|---|---|
| A1 | MAX98357A I2S class-D mono amplifier breakout | 1 pc | Adafruit #3006: 19.4 x 17.8 x 3.0 mm, 2.5-5.5 V, 3.3 V logic OK, 9 dB default gain — solder the 7-pin header and the terminal; powered from the 5 V splice | [link](https://www.adafruit.com/product/3006) | CANDIDATE |
| A2 | Mini metal speaker 28 mm 8 ohm | 1 pc | Adafruit #1890: 28 mm diameter, 4.5 mm high, 0.25 W rated / 0.5 W max — firmware caps the level at -12 dBFS for this speaker | [link](https://www.adafruit.com/product/1890) | CANDIDATE |
| A3 | Double-sided foam pads | 1 set | 2 mm thick under the amp; 0.8 mm ring gasket under the speaker — non-conductive | search: double sided foam tape 2mm | KEEP |

## Wiring

| ID | Part | Qty | Specification | Where | Status |
|---|---|---|---|---|---|
| W1 | Dupont jumper wires female-female | 10 pc | 2.54 mm, 26 AWG, 20 and 30 cm, assorted colours — point-to-point signals (connections.csv) | search: dupont jumper wire female to female | KEEP |
| W1b | Dupont jumper wires male-female | 20 pc | 2.54 mm, 26 AWG, 10, 20 and 30 cm, assorted colours — ESP32 and modules to the breadboard | search: dupont jumper wire male to female | KEEP |
| W1c | Dupont jumper wires male-male | 10 pc | 2.54 mm, 10 cm (cut one short for the 3V3 link) — channel link + your own experiments | search: dupont jumper wire male to male | KEEP |
| W2 | Stranded silicone wire 22 AWG red + black | 1 m each | for 5 V and ground distribution — no battery current through breadboard jumper chains | search: 22 AWG silicone wire | KEEP |
| W3 | Resistor 10 kOhm 1/4 W | 3 pc | CS pull-ups to 3V3 (TFT CS, touch CS, camera CS), plugged into the breadboard | any electronics supplier | KEEP |
| W4 | Resistor 4.7 kOhm 1/4 W | 2 pc | I2C pull-ups SDA/SCL to 3V3 — only if the camera has none fitted | any electronics supplier | OPTIONAL |
| W5 | Resistor 100 kOhm 1/4 W | 1 pc | backlight pull-down on the LED line (keeps the light dark during boot) — default build after the Stage 0 backlight test | any electronics supplier | KEEP |
| W8 | PNP transistor BC327-25 + 1 kOhm + 10 kOhm | 1 set | TO-92, 800 mA; high-side backlight switch from 3V3 for a display with no backlight driver — only if the Stage 0 backlight test reads more than 30 mA; set ARC_BACKLIGHT_INVERT=y | any electronics supplier | OPTIONAL |
| W6 | Heat-shrink tubing assortment | 1 set | 1.5-6 mm, 2:1 — every soldered 5 V / GND splice | any | KEEP |
| W7 | Soft removable cable restraints | 1 set | fabric tape or hook-and-loop strap — never trap a bundle under a rib | any | KEEP |

## Mechanical

| ID | Part | Qty | Specification | Where | Status |
|---|---|---|---|---|---|
| M1 | Printed LEFT shell | 1 pc | cad/out/print/3mf/ARC22_LEFT_2COLOR.3mf, or the two aligned STLs ARC22_LEFT_WHITE/_BLUE (one object, two colours) | print it (docs/PRINTING.md) | KEEP |
| M2 | Printed RIGHT shell | 1 pc | cad/out/print/3mf/ARC22_RIGHT_2COLOR.3mf, or the two aligned STLs ARC22_RIGHT_WHITE/_BLUE (one object, two colours) | print it (docs/PRINTING.md) | KEEP |
| M3 | Screw M2 x 12 mm | 10 pc | M2 only: self-tapping (PT / KA style) pan head, any drive (cross or hex), head <= 4 mm, into the printed boss — 9 used + 1 spare; no heat-set inserts; the only screw size in the build | search: M2x12 self tapping screw | KEEP |
| M4 | Non-conductive foam tape 0.5-1.0 mm | 0.1 m2 | EVA or PE, adhesive back; model assumes 0.8 mm — on every pad and slot jaw | search: EVA foam tape 1mm | KEEP |
| M5 | Fit samples 01-03 | 1 set | cad/out/fit_samples/*.stl, single colour — test pieces; not installed | print first | KEEP |

## Filament

| ID | Part | Qty | Specification | Where | Status |
|---|---|---|---|---|---|
| F1 | Matte PLA white (#F2F4F5 or close) | 1 kg | body (~247 cm3) plus supports; AMS slot 1 | any matte PLA (PETG also works) | KEEP |
| F2 | Matte PLA deep ocean blue (#0B3D91 or close) | 0.5 kg | handle sleeve, side panels, arc inner face and band, side lines, lens halo and dish, screen rim and bezel, seam band, handle line (~128 cm3); AMS slot 2 — plus purge allowance | any matte PLA | KEEP |

## Cables

| ID | Part | Qty | Specification | Where | Status |
|---|---|---|---|---|---|
| C1 | USB-C cable + 5 V USB charger | 1 pc | charges through the charger board's USB-C | any | KEEP |
| C2 | USB-C data cable | 1 pc | programs the ESP32; measure its overmold (USB_PLUG_T/W) | any | KEEP |

## Tools

| ID | Part | Qty | Specification | Where | Status |
|---|---|---|---|---|---|
| T1 | Digital calipers | 1 pc |  — stage 0 measurements | any | KEEP |
| T2 | Multimeter | 1 pc |  — power commissioning | any | KEEP |
| T3 | Soldering iron + solder + flux | 1 set |  — 5 V and GND splices | any | KEEP |
| T4 | Crimping tool for Dupont / JST-XH | 1 pc |  — if you crimp custom-length leads | any | OPTIONAL |
| T5 | Slim screwdriver >= 60 mm shaft | 1 pc | <= 4 mm diameter, magnetic tip, bit to match your M2 screws (wells up to 47 mm deep) | any | KEEP |
| T6 | 3D printer with multi-filament support | 1 pc | Bambu Lab P1S + AMS (2 of its slots, 256 mm bed); single-colour printers can print everything in one colour | any | KEEP |

## Deliberately not in this build
The old 470 µF capacitor, M3 hardware, 8-LED lighting, separate charger + boost boards, a scan trigger, SD card, light diffuser, custom PCB or AI accelerator.

The wire-by-wire cut list (colour, gauge, length) is in [CONNECTIONS.md](CONNECTIONS.md); WireViz also writes it as `hardware/harness/arc22_harness.tsv`.
