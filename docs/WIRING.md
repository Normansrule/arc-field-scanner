# Wiring — pin by pin

**Rule zero: every General-Purpose Input/Output (GPIO) pin on the ESP32-S3 is 3.3 V logic. Never connect a 5 V signal to it.** The supply a module *runs from* (its VCC) and the voltage its *signals* use are different questions — don't confuse them.

Verify every label against the silkscreen of **your** boards before you plug anything in.

![Wiring at a glance](img/wiring_overview.png)

**Every wire, pin by pin, with colour, gauge and cut length: [CONNECTIONS.md](CONNECTIONS.md)** (generated from `hardware/connections.csv`, full harness drawing in [SVG](img/harness.svg)). The pin numbers are the single source in `firmware/main/pins.h`; `tools/verify_project.py` and `tools/build_mfg.py` check that the firmware, this page and the wire list agree.

## Signal wiring

| ESP32-S3 | Direction | Goes to | Notes |
|---|---|---|---|
| GPIO4 | ↔ | Camera **SDA** | Inter-Integrated Circuit (I2C) data, via breadboard col 3 (bottom) |
| GPIO5 | → | Camera **SCL** | I2C clock, via breadboard col 5 (bottom) |
| GPIO6 | → | TFT **LED/BL** | **Default build.** Do the Stage 0 backlight test first: a display with its own backlight driver connects straight to GPIO6 (`ARC_BACKLIGHT_GPIO_ENABLED=y`); one without goes through the BC327 PNP fallback below (`ARC_BACKLIGHT_INVERT=y` as well) |
| GPIO7 | → | TFT **RESET** | |
| GPIO8 | → | TFT **DC/RS** | data/command select |
| GPIO9 | → | Touch **T_CS** | via breadboard col 5 (top) + 10 kΩ pull-up to 3V3 |
| GPIO10 | → | TFT **CS** | via breadboard col 3 (top) + 10 kΩ pull-up to 3V3 |
| GPIO11 | → | TFT **MOSI** *and* touch **T_DIN** | shared Serial Peripheral Interface (SPI) data out, split on breadboard col 9 |
| GPIO12 | → | TFT **SCK** *and* touch **T_CLK** | shared SPI clock, split on breadboard col 11 |
| GPIO13 | ← | Touch **T_DO** | the only device driving this line |
| GPIO14 | ← | Touch **T_IRQ** | touch interrupt |
| GPIO15 | → | Camera **CS** | via breadboard col 7 (top) + 10 kΩ pull-up to 3V3 |
| GPIO16 | ← | Camera **MISO** | |
| GPIO17 | → | Camera **MOSI** | |
| GPIO18 | → | Camera **SCLK** | |
| GND | — | every module GND | one common ground |

- **Leave TFT MISO/SDO and the SD-card pins unconnected.** Only the touch controller drives GPIO13.
- **The camera needs both SPI and I2C.** An Arducam Mini with only SPI wired will fail the I2C sensor-ID check in commissioning.
- **Reserved:** GPIO19/20 (native USB — needed for programming), GPIO0/3/45/46 (boot strapping), GPIO26–37 (flash and octal PSRAM on N16R8 modules), GPIO43/44 (serial console).
- The display and touch share one SPI bus (SPI3 in firmware); the camera has its own bus (SPI2) so a slow camera read never fights the screen.

## The breadboard hub

![Breadboard map](img/breadboard_layout.png)

A SYB-170 mini breadboard (17 columns; each column is a 5-hole strip above the centre channel and another below it) sits on the left head wall beside the ESP32, toward the nose. It carries **only low-current nets**:

| Strip | Net | In | Out |
|---|---|---|---|
| col 1 top + bottom (linked across the channel) | 3V3 | ESP32 **3V3** pin (the only 3V3 source) | camera VCC, the pull-up resistors |
| col 3 / 5 / 7 top | TFT_CS / TOUCH_CS / CAM_CS | GPIO10 / 9 / 15 | display CS / touch T_CS / camera CS, each with a 10 kΩ to the 3V3 row |
| col 9 / 11 top | MOSI / SCK | GPIO11 / 12 | display SDI + touch T_DIN / display SCK + touch T_CLK |
| col 3 / 5 bottom | CAM_SDA / CAM_SCL | GPIO4 / 5 | camera SDA / SCL (+ optional 4.7 kΩ to 3V3) |
| col 17 top | GND reference | BGND splice | your own low-current experiments only |
| everything else | free | — | add a sensor, an LED with its resistor, a test point |

Wires from a female header pin (ESP32, display, camera) to the breadboard are **female-to-male** Dupont jumpers. Signals that go point to point (camera MOSI/MISO/SCK, display RESET, DC, T_DO, T_IRQ, LED) stay **female-to-female**.

**Never** put 5 V, battery current or a module's main ground on the breadboard: those stay on the soldered, heat-shrunk B5V / BGND splices. `tools/build_mfg.py` fails the build if the wire list breaks this rule.

### Pull-ups (3 × 10 kΩ, optional 2 × 4.7 kΩ)
A 10 kΩ resistor from each chip-select row (TFT CS, touch CS, camera CS) to the 3V3 row keeps every device deselected while the ESP32 boots, which stops a half-booted bus from confusing the others. On the breadboard they are plugged in: bend the legs to length and keep them flat.
Add 4.7 kΩ I2C pull-ups on SDA/SCL **only if** your camera board has none fitted (look for two resistors near the header, or measure SDA→VCC with the board unpowered).

### Backlight control (default build)
The backlight is the largest load at switch-on, and the charger's boost can stall when it is switched on into more than about 200 mA ([SAFETY.md](SAFETY.md)). So the backlight is always switched by GPIO6 and stays dark until the firmware fades it up.

**Stage 0 backlight test (display loose on the bench, nothing else connected):** feed the display's VCC and GND, then put a multimeter on its mA range between 3V3 and the LED/BL pin.

| Reading | What the display has | Wiring | Kconfig |
|---|---|---|---|
| under about 5 mA and the light comes on | its own backlight transistor | GPIO6 → LED/BL, plus **100 kΩ from LED/BL to GND** (keeps it dark while GPIO6 floats during boot) | `ARC_BACKLIGHT_GPIO_ENABLED=y` |
| more than about 30 mA | the LED pin goes straight to the LEDs; **never wire it to a GPIO** (a pin gives 40 mA at most) | **BC327 PNP fallback:** emitter to 3V3, collector to LED/BL, 1 kΩ from GPIO6 to the base, 10 kΩ from base to 3V3 (keeps it dark during boot). Solder it in the display harness and heat-shrink it, off the breadboard | `ARC_BACKLIGHT_GPIO_ENABLED=y` and `ARC_BACKLIGHT_INVERT=y` |
| anything else | unclear | stop and look at the board | — |

## Module supply (VCC) — resolve the camera conflict for YOUR board

| Module | Supply | Check before connecting |
|---|---|---|
| ESP32-S3 board | system 5 V → **5V / VIN** pin | the board's own regulator makes 3V3 |
| Display | 5 V **or** 3.3 V | many MSP4021-style boards have a 3.3 V regulator and accept 5 V on VCC — **verify on yours** (find the regulator, read its marking) |
| Camera | **conflict in old notes** | later ARC notes run the Arducam from regulated 5 V; older firmware notes say 3.3 V. Arducam Mini *Plus* boards carry their own regulator; plain Mini boards may not. Identify the regulator on **your** board; if unsure, use 3.3 V from the ESP32 3V3 pin and measure the current draw first |

Whatever VCC a module uses, its **signal pins still go straight to 3.3 V ESP32 GPIO** — if a module would output 5 V logic, it does not belong on this bus.

## Power path

```
 Li-ion 1S 4400 mAh (protected, factory leads)
        │  JST-PH + 300 mm extension (handle → bottom bar → back of the arc)
        ▼
 Charger board (Adafruit #6106, bq25185 + 5 V boost)   ◄── charge here: the CHARGER USB-C port, on the back
   BATT          5V+ ──► [RUN two-pin pigtail, removable] ──► system 5 V ──► ESP32 5V, display VCC*, camera VCC*
   GND ─────────────────────────────────────────────────────► common GND
   EN  ──► [12 mm latching button, C + NC] ──► GND   (NC contact: pushed in = 5 V ON, out = 5 V OFF)
                                                        * only if verified 5 V-compatible
```

- **EN here is the charger's boost enable, not the ESP32 reset/EN pin.**
- Wire the button's **common (C) and normally-closed (NC)** lugs, so the button reads the usual way: latched in = on, out = off. Find NC with the meter's continuity beep (beeps with the button out). A button with no NC contact still works on its two lugs, but then latched in means off.
- **Check the battery plug's polarity before it goes in.** JST-PH battery leads are not all wired the same way. Red must land on the charger's **+** marking; if it doesn't, use a pack wired to match or have the plug re-pinned properly. Never force or file a plug.
- **No extra bulk capacitor on the 5 V rail.** Each module already has its own; a large one adds to the switch-on surge the boost has to start into.
- Use ~22 AWG stranded wire, properly insulated, for battery and 5 V distribution. **Do not carry battery current through a chain of loose breadboard jumpers.**
- **Never connect the raw cell to the ESP32 3V3 or 5V pins.**
- The button may not isolate every supply path (for example, the ESP32 USB). Follow the programming sequence in [SAFETY.md](SAFETY.md).

## Scan button and sound (ESP32 header J3)

| From | To | Wire |
|---|---|---|
| J3 GPIO1 | scan button lug A | 26 AWG, Dupont female on the ESP32 end, soldered to the lug |
| scan button lug B | J3 pin 1 GND | 26 AWG |
| J3 GPIO40 / 41 / 42 | amp BCLK / LRC / DIN | 26 AWG female-female |
| B5V splice | amp Vin | 24 AWG splice lead, Dupont end |
| BGND splice | amp GND | 24 AWG splice lead, Dupont end |
| amp OUT+ / OUT− | speaker + / − | factory leads, screw terminal |

The scan button is **momentary**: GPIO1 is pulled up inside the ESP32 and the button pulls it to GND while held. The amp runs from 5 V (never from the breadboard) and takes 3.3 V logic on its I2S inputs; GAIN and SD stay unconnected. Verify the J3 pin order (pin 1 = GND at the antenna end on DevKitC-1 layouts) on your board's silkscreen. Details: [AUDIO.md](AUDIO.md).

## Where the wires run inside the case

Seven reserved routes are modelled as tubes and checked against both shells and every module ([CAD.md](CAD.md)):

| Route | From → to | Notes |
|---|---|---|
| camera_to_breadboard | camera header (back) → straight back at header height → breadboard | 8 jumpers, 15–25 cm |
| display_to_breadboard | display header (rear end, pins down) → breadboard | 14-pin bundle, some straight to the ESP32 |
| esp32_to_breadboard | ESP32 header rows → breadboard right beside it | short 10 cm female-male jumpers |
| power_trunk | charger at the back of the arc → up the arc → head floor | 5 V + GND trunk (22 AWG), RUN pigtail lives at its top, under the head |
| battery_lead | battery (leads down) → handle foot → along the bottom bar → up the arc → charger | factory JST-PH lead + 300 mm JST-PH extension |
| scan_button_to_esp32 | handle top (scan button lugs) → head floor → ESP32 header J3 | 2 wires, 26 AWG |
| amp_to_esp32 | amp header on the RIGHT head wall → across the seam → ESP32 J3 | 3 I2S jumpers + 2 power leads; wire before closing, fold the right shell shut like a book |
| button_to_charger | button (left side of the head) → down the back of the arc → charger | charger EN / GND, about 18 cm |

![Inside the LEFT shell: modules and reserved cable routes (orange)](img/arc22_cutaway_labeled.png)

Dress bundles along these routes **before** closing; hold them with soft, removable restraints (fabric tape, hook-and-loop strap), never by trapping them under a rib or a screw boss.
