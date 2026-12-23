# Pin-by-pin connections

Generated from [`hardware/connections.csv`](https://github.com/Normansrule/arc22-scanner/blob/main/hardware/connections.csv) by `tools/build_mfg.py`, and checked against the firmware pin map (`firmware/main/pins.h`). Every ESP32-S3 GPIO is **3.3 V logic**. Verify each header label on your own boards first.

![Wiring at a glance](img/wiring_overview.png)

Full harness drawing (every wire, splice and colour): [SVG](img/harness.svg) · [PNG](img/harness.png)

**Breadboard hub.** Low-current nets meet on a mini breadboard on the left head wall: the 3V3 row (fed only by the ESP32 3V3 pin), the shared display/touch MOSI and SCK rows, the three chip-select rows with their 10 kΩ pull-ups, and the camera I2C rows. A breadboard column strip joins five holes, so one ESP32 pin can reach two module pins without soldering. **5 V and every module ground stay on the soldered, heat-shrunk B5V / BGND splices** — never battery or 5 V current through the breadboard. See [WIRING.md](WIRING.md) and [SAFETY.md](SAFETY.md) before power.

![Breadboard hub map](img/breadboard_layout.png)

## Camera (Arducam Mini OV2640, 8-pin)

| # | From | → To | Signal | Wire | Length | Note |
|---|---|---|---|---|---|---|
| 1 | ESP32-S3 **GPIO15** | Breadboard col 7 top **a7** | CAM_CS | violet, 26 AWG | 100 mm | female-male jumper into the breadboard |
| 2 | Breadboard col 7 top **b7** | Camera **CS** | CAM_CS | violet, 26 AWG | 250 mm | male-female jumper |
| 3 | ESP32-S3 **GPIO17** | Camera **MOSI** | CAM_MOSI | blue, 26 AWG | 200 mm | female-female jumper (point to point) |
| 4 | ESP32-S3 **GPIO16** | Camera **MISO** | CAM_MISO | green, 26 AWG | 200 mm | female-female |
| 5 | ESP32-S3 **GPIO18** | Camera **SCK** | CAM_SCLK | yellow, 26 AWG | 200 mm | female-female |
| 6 | ESP32-S3 **GPIO4** | Breadboard col 3 bottom **f3** | CAM_SDA | brown, 26 AWG | 100 mm | female-male |
| 7 | Breadboard col 3 bottom **g3** | Camera **SDA** | CAM_SDA | brown, 26 AWG | 250 mm | male-female |
| 8 | ESP32-S3 **GPIO5** | Breadboard col 5 bottom **f5** | CAM_SCL | white, 26 AWG | 100 mm | female-male |
| 9 | Breadboard col 5 bottom **g5** | Camera **SCL** | CAM_SCL | white, 26 AWG | 250 mm | male-female |
| 10 | Breadboard col 1 bottom **g1** | Camera **VCC** | 3V3 | orange, 26 AWG | 250 mm | male-female; or 5 V from B5V.SPARE if your camera has its own regulator (WIRING.md) |
| 11 | GND splice **CAM** | Camera **GND** | GND | black, 24 AWG | 250 mm | soldered splice lead with a Dupont female end |

## Display + touch (ST7796S / XPT2046, 14-pin)

| # | From | → To | Signal | Wire | Length | Note |
|---|---|---|---|---|---|---|
| 12 | ESP32-S3 **GPIO10** | Breadboard col 3 top **a3** | TFT_CS | violet, 26 AWG | 100 mm | female-male |
| 13 | Breadboard col 3 top **b3** | Display **CS** | TFT_CS | violet, 26 AWG | 150 mm | male-female |
| 14 | ESP32-S3 **GPIO9** | Breadboard col 5 top **a5** | TOUCH_CS | grey, 26 AWG | 100 mm | female-male |
| 15 | Breadboard col 5 top **b5** | Display **T_CS** | TOUCH_CS | grey, 26 AWG | 150 mm | male-female |
| 16 | ESP32-S3 **GPIO11** | Breadboard col 9 top **a9** | MOSI | blue, 26 AWG | 100 mm | female-male; shared by display and touch |
| 17 | Breadboard col 9 top **b9** | Display **SDI(MOSI)** | MOSI | blue, 26 AWG | 150 mm | male-female |
| 18 | Breadboard col 9 top **c9** | Display **T_DIN** | MOSI | blue, 26 AWG | 150 mm | male-female |
| 19 | ESP32-S3 **GPIO12** | Breadboard col 11 top **a11** | SCK | yellow, 26 AWG | 100 mm | female-male; shared by display and touch |
| 20 | Breadboard col 11 top **b11** | Display **SCK** | SCK | yellow, 26 AWG | 150 mm | male-female |
| 21 | Breadboard col 11 top **c11** | Display **T_CLK** | SCK | yellow, 26 AWG | 150 mm | male-female |
| 22 | ESP32-S3 **GPIO7** | Display **RESET** | TFT_RST | white, 26 AWG | 200 mm | female-female |
| 23 | ESP32-S3 **GPIO8** | Display **DC/RS** | TFT_DC | pink, 26 AWG | 200 mm | female-female |
| 24 | ESP32-S3 **GPIO13** | Display **T_DO** | TOUCH_MISO | green, 26 AWG | 200 mm | female-female; the only device driving GPIO13 |
| 25 | ESP32-S3 **GPIO14** | Display **T_IRQ** | TOUCH_IRQ | light blue, 26 AWG | 200 mm | female-female |
| 26 | ESP32-S3 **GPIO6** | Display **LED** | TFT_BL | turquoise, 26 AWG | 200 mm | default after the Stage 0 backlight test: 100 kOhm pull-down; PNP fallback for a driverless display (WIRING.md) |
| 27 | 5V splice **TFT** | Display **VCC** | 5V | red, 24 AWG | 200 mm | verify your display accepts 5 V (else use 3V3) |
| 28 | GND splice **TFT** | Display **GND** | GND | black, 24 AWG | 200 mm |  |

## Breadboard hub (3V3 row, link, pull-up resistors, GND reference)

| # | From | → To | Signal | Wire | Length | Note |
|---|---|---|---|---|---|---|
| 29 | ESP32-S3 **3V3** | Breadboard col 1 top **a1** | 3V3 | orange, 26 AWG | 100 mm | female-male; ESP32 regulator output is the ONLY 3V3 source |
| 30 | Breadboard col 1 top **e1** | Breadboard col 1 bottom **f1** | 3V3 | orange, 26 AWG | 10 mm | short male-male link across the centre channel |
| 31 | R1 10k **1** | Breadboard col 1 top **d1** | 3V3 | resistor leg | — | resistor leg (bend to length |
| 32 | R1 10k **2** | Breadboard col 3 top **e3** | TFT_CS | resistor leg | — | resistor leg |
| 33 | R2 10k **1** | Breadboard col 1 top **c1** | 3V3 | resistor leg | — | resistor leg |
| 34 | R2 10k **2** | Breadboard col 5 top **e5** | TOUCH_CS | resistor leg | — | resistor leg |
| 35 | R3 10k **1** | Breadboard col 1 top **b1** | 3V3 | resistor leg | — | resistor leg |
| 36 | R3 10k **2** | Breadboard col 7 top **e7** | CAM_CS | resistor leg | — | resistor leg |
| 37 | R4 4k7 **1** | Breadboard col 1 bottom **i1** | 3V3 | resistor leg | — | OPTIONAL resistor leg (only if the camera has no I2C pull-ups) |
| 38 | R4 4k7 **2** | Breadboard col 3 bottom **j3** | CAM_SDA | resistor leg | — | OPTIONAL resistor leg |
| 39 | R5 4k7 **1** | Breadboard col 1 bottom **h1** | 3V3 | resistor leg | — | OPTIONAL resistor leg |
| 40 | R5 4k7 **2** | Breadboard col 5 bottom **j5** | CAM_SCL | resistor leg | — | OPTIONAL resistor leg |
| 41 | GND splice **BB** | Breadboard col 17 top **a17** | GND | black, 24 AWG | 150 mm | GND reference for your own low-current experiments only |

## ESP32-S3 supply taps

| # | From | → To | Signal | Wire | Length | Note |
|---|---|---|---|---|---|---|
| 42 | ESP32-S3 **5V** | 5V splice **ESP32** | 5V | red, 22 AWG | 80 mm |  |
| 43 | ESP32-S3 **GND** | GND splice **ESP32** | GND | black, 22 AWG | 80 mm |  |

## Power path (battery → charger → RUN → 5 V)

| # | From | → To | Signal | Wire | Length | Note |
|---|---|---|---|---|---|---|
| 44 | Battery (2 × 18650 pack) **+** | Charger **BAT+** | VBAT | red, factory | — | factory lead + 300 mm JST-PH extension (P6): down the handle along the bottom bar and up the arc to the charger |
| 45 | Battery (2 × 18650 pack) **-** | Charger **BAT-** | GND | black, factory | — | same JST-PH plug and extension as wire 44 |
| 46 | Charger **5V+** | RUN pigtail **5V** | 5V | red, 22 AWG | 200 mm | charger at the back of the arc up the arc to the RUN pigtail at the head floor |
| 47 | Charger **5V-** | RUN pigtail **GND** | GND | black, 22 AWG | 200 mm | runs beside wire 46 along the 5 V / GND trunk |
| 48 | RUN pigtail **5V** | 5V splice **RUN** | 5V | red, 22 AWG | 150 mm |  |
| 49 | RUN pigtail **GND** | GND splice **RUN** | GND | black, 22 AWG | 150 mm |  |
| 50 | Charger **EN** | Power button **A** | EN | white, 24 AWG | 180 mm | charger enable (not ESP32 EN): button NC contact so pushed in = ON; from the button down the back of the arc to the charger |
| 51 | Power button **B** | Charger **GND** | GND | black, 24 AWG | 180 mm | runs beside wire 50 down the arc |

## Audio (MAX98357A I2S amp + 28 mm speaker, ESP32 header J3)

| # | From | → To | Signal | Wire | Length | Note |
|---|---|---|---|---|---|---|
| 52 | ESP32-S3 J3 **GPIO40** | Amp **BCLK** | I2S_BCLK | yellow, 26 AWG | 300 mm | female-female jumper (point to point; crosses the seam: wire before closing) |
| 53 | ESP32-S3 J3 **GPIO41** | Amp **LRC** | I2S_LRC | green, 26 AWG | 300 mm | female-female |
| 54 | ESP32-S3 J3 **GPIO42** | Amp **DIN** | I2S_DIN | blue, 26 AWG | 300 mm | female-female |
| 55 | 5V splice **AMP** | Amp **Vin** | 5V | red, 24 AWG | 300 mm | soldered splice lead with a Dupont female end (never via the breadboard) |
| 56 | GND splice **AMP** | Amp **GND** | GND | black, 24 AWG | 300 mm | soldered splice lead with a Dupont female end |
| 57 | Amp **OUT+** | Speaker **+** | SPK+ | red, factory | — | speaker lead into the screw terminal |
| 58 | Amp **OUT-** | Speaker **-** | SPK- | black, factory | — | speaker lead into the screw terminal |

## Hold-to-scan button (momentary, ESP32 header J3)

| # | From | → To | Signal | Wire | Length | Note |
|---|---|---|---|---|---|---|
| 59 | ESP32-S3 J3 **GPIO1** | Scan button **A** | SCAN_BTN | white, 26 AWG | 300 mm | Dupont female onto J3; solder the other end to the button lug |
| 60 | Scan button **B** | ESP32-S3 J3 **GND** | GND | black, 26 AWG | 300 mm | button return to J3 pin 1 GND (a switch return |

## Header pin order

| Part | Pin 1 → last |
|---|---|
| ESP32-S3 — ESP32-S3-N16R8 dev board (DevKitC-1 layout), header J1 | 1:3V3 · 2:3V3 · 3:RST · 4:GPIO4 · 5:GPIO5 · 6:GPIO6 · 7:GPIO7 · 8:GPIO15 · 9:GPIO16 · 10:GPIO17 · 11:GPIO18 · 12:GPIO8 · 13:GPIO3 · 14:GPIO46 · 15:GPIO9 · 16:GPIO10 · 17:GPIO11 · 18:GPIO12 · 19:GPIO13 · 20:GPIO14 · 21:5V · 22:GND |
| ESP32-S3 J3 — ESP32-S3-N16R8 dev board (DevKitC-1 layout), header J3 | 1:GND · 2:TX · 3:RX · 4:GPIO1 · 5:GPIO2 · 6:GPIO42 · 7:GPIO41 · 8:GPIO40 · 9:GPIO39 · 10:GPIO38 · 11:GPIO37 · 12:GPIO36 · 13:GPIO35 · 14:GPIO0 · 15:GPIO45 · 16:GPIO48 · 17:GPIO47 · 18:GPIO21 · 19:GPIO20 · 20:GPIO19 · 21:GND_21 · 22:GND_22 |
| Display — Hosyond 4.0" ST7796S + XPT2046 (MSP4021-style) | 1:VCC · 2:GND · 3:CS · 4:RESET · 5:DC/RS · 6:SDI(MOSI) · 7:SCK · 8:LED · 9:SDO(MISO) · 10:T_CLK · 11:T_CS · 12:T_DIN · 13:T_DO · 14:T_IRQ |
| Camera — Arducam Mini / Mini Plus OV2640 2MP (SPI + I2C) | 1:CS · 2:MOSI · 3:MISO · 4:SCK · 5:GND · 6:VCC · 7:SDA · 8:SCL |
| Amp — Adafruit #3006 MAX98357A I2S class-D mono amp | 1:LRC · 2:BCLK · 3:DIN · 4:GAIN · 5:SD · 6:GND · 7:Vin · 8:OUT+ · 9:OUT- |
| Charger — Adafruit #6106 bq25185 charger + 5 V boost | 1:BAT+ · 2:BAT- · 3:5V+ · 4:5V- · 5:EN · 6:GND |

Unconnected on purpose: display **SDO(MISO)**; every ESP32 header J3 pin except GPIO1, GPIO40-42 and pin 1 GND; GPIO19/20 (USB), GPIO0/3/45/46 (boot straps), GPIO26–37 (flash + PSRAM).
