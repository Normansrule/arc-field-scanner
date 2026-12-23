<div align="center">

<img src="docs/app/icons/icon-192.png" width="72" height="72" alt="">

# ARC Field Scanner

**A handheld scanner you print, wire and point at things.**<br>
An ESP32-S3 names what the camera sees **on the device**, then shows a Wikipedia intro for the one you tap.

[**Live site**](https://normansrule.github.io/arc-field-scanner/) · [**Try a scan in 3D**](https://normansrule.github.io/arc-field-scanner/demo/) · [**3D model**](https://normansrule.github.io/arc-field-scanner/viewer/) · [**Build guide**](docs/BUILD_GUIDE.md) · [**Releases**](../../releases)

![Hardware: CERN-OHL-P-2.0](https://img.shields.io/badge/hardware-CERN--OHL--P--2.0-0b3d91) ![Software: MIT](https://img.shields.io/badge/software-MIT-2b2f33) ![Docs: CC BY 4.0](https://img.shields.io/badge/docs-CC%20BY%204.0-3fd0ff) ![Status: unverified prototype](https://img.shields.io/badge/status-unverified%20prototype-e39b2d) [![CI](https://github.com/Normansrule/arc-field-scanner/actions/workflows/ci.yml/badge.svg)](https://github.com/Normansrule/arc-field-scanner/actions/workflows/ci.yml)

<img src="docs/img/web/arc22_underwater.jpg" alt="Render of the ARC Field Scanner over a sandy sea floor, its cyan beam painting scan lines across a rock" width="100%">

</div>

> Formerly **ARC-22**. ARC is not an acronym: it names the arc of the scanner's closed loop. Inspired by *Subnautica*; an original design, not affiliated. The underwater picture is a render: it has no Ingress Protection (IP) rating and is not for use underwater.

## The whole design in 3D

| Assembled | Exploded: left shell, every module, right shell |
|:---:|:---:|
| <img src="docs/img/web/arc22_hero.jpg" alt="The assembled ARC Field Scanner: white loop, blue head panel and handle, scan button on the handle" width="100%"> | <img src="docs/img/web/arc22_exploded.jpg" alt="Exploded view: the left shell, the display, ESP32, breadboard, camera, battery, charger, both buttons, speaker and amplifier, and the right shell" width="100%"> |

Spin it yourself in the [**3D viewer**](https://normansrule.github.io/arc-field-scanner/viewer/), watch it [**assemble step by step**](https://normansrule.github.io/arc-field-scanner/build/), or open the CAD files: `cad/out/step/ARC22_ASSEMBLY.step` (every part in place), the two-colour 3MF print files, and `cad/out/gltf/ARC22.glb`. Drawn sheets: [general arrangement](docs/img/blueprint/blueprint_1_general_arrangement.png) · [exploded with parts list](docs/img/blueprint/blueprint_2_exploded.png) · [electrical schematic](docs/img/blueprint/blueprint_3_electrical.png) ([BLUEPRINT.md](docs/BLUEPRINT.md)).

## See it move

| Turntable | The demo: hold SCAN |
|:---:|:---:|
| <img src="docs/img/arc22_turntable.gif" alt="The ARC Field Scanner turning on a studio floor" width="100%"> | <a href="https://normansrule.github.io/arc-field-scanner/demo/"><img src="docs/img/demo_scan.gif" alt="Demo: the scanner's screen captures a cup, detects it, draws a box labelled cup and shows a short article" width="100%"></a> |
| the exported CAD model, rendered in Cycles | a browser simulation with shortened timing; [open it](https://normansrule.github.io/arc-field-scanner/demo/) |

| Right side | Rear | Inside |
|:---:|:---:|:---:|
| <img src="docs/img/web/arc22_right.jpg" alt="Right side: plain panels and screw wells" width="100%"> | <img src="docs/img/web/arc22_rear.jpg" alt="Rear: the segmented blue band on the arc" width="100%"> | <img src="docs/img/web/arc22_exploded.jpg" alt="Exploded: LEFT shell, modules, RIGHT shell" width="100%"> |

**Mk IV "Loop".** A closed, rounded loop: a glowing arc at the back, a pebble-shaped head with the touchscreen on top and the camera in its nose, an upright handle straight under the nose, and a bar that closes the loop. Nothing juts out in front of the hand, so it reads as an instrument, not a pistol. Original design: no in-game model, logo or text is copied, and the body itself is plain, with no lettering or logos.

### How a scan works

```
 HOLD the side button ──► scan sound + one 320×240 photo ──► detection on the ESP32-S3 (Wi-Fi off) ──► chime, boxes + names
 RELEASE ──► scanning stops (keeps the last result) ──► tap one ──► Wikipedia intro (or QR)
```
It scans **only while the button is held**, like a push-to-talk key under your thumb, with a hum, rising sonar pings and a chime ([AUDIO.md](docs/AUDIO.md)). Several seconds per scan, not live video. It recognises the 80 everyday Common Objects in Context (COCO) types, not species, minerals or brands.

## Everything you need

| Step | Files | Read |
|---|---|---|
| **Print** | [`cad/out/print/3mf/`](cad/out/print/3mf) two shells, white and blue · [aligned STLs](cad/out/print/stl) · [fit samples](cad/out/fit_samples) · [STEP](cad/out/step) · [glTF](cad/out/gltf) | [PRINTING](docs/PRINTING.md) |
| **Buy** | [`hardware/bom.csv`](hardware/bom.csv), the bill of materials (BOM) | [BOM](docs/BOM.md) |
| **Wire** | [`hardware/connections.csv`](hardware/connections.csv) · [breadboard map](docs/img/breadboard_layout.png) · [harness drawing](hardware/harness/arc22_harness.svg) | [CONNECTIONS](docs/CONNECTIONS.md) · [SAFETY](docs/SAFETY.md) |
| **Flash** | [`firmware/`](firmware), Espressif IoT Development Framework (ESP-IDF) 5.4.2 | [FIRMWARE](docs/FIRMWARE.md) |
| **Build** | 8 stages (0–7), each PASS / FIX / STOP | [BUILD GUIDE](docs/BUILD_GUIDE.md) |
| **Check** | requirements with IDs and how each is verified against the computer-aided design (CAD) model | [REQUIREMENTS](docs/REQUIREMENTS.md) · [VALIDATION](docs/VALIDATION.md) |
| **Drawings** | blueprint set: general arrangement with dimensions, exploded view and schedule, electrical schematic (generated from the CAD and the wire list) | [BLUEPRINT](docs/BLUEPRINT.md) |

All of it in one download: **`arc-field-scanner-manufacturing-<version>.zip`** on the [Releases](../../releases) page. Index: [`hardware/README.md`](hardware/README.md).

## What's inside

![Inside the LEFT shell, every module labelled](docs/img/arc22_cutaway_labeled.png)

| Part | Where it sits | Qty |
|---|---|---|
| Printed LEFT + RIGHT shells (matte polylactic acid (PLA): white and ocean blue) | — | 1 each |
| 4.0" 480×320 Serial Peripheral Interface (SPI) touchscreen, ST7796S + XPT2046 | under the top deck, glass up | 1 |
| Arducam Mini 2MP (Plus) OV2640, SPI + Inter-Integrated Circuit (I2C) | in the nose, behind a recessed lens dish | 1 |
| ESP32-S3-N16R8 dev board (16 MB flash, 8 MB pseudo-static RAM (PSRAM)) | left head wall, standing on end; USB-C under the head | 1 |
| SYB-170 mini breadboard (the wiring hub) | left head wall, next to the ESP32 | 1 |
| **Battery:** protected 3.7 V 4400 mAh pack of **two 18650 cells** (Adafruit #354) | upright in the handle, in foam-lined ribs | 1 |
| bq25185 charger + 5 V boost (Adafruit #6106) | back of the arc; USB-C charging faces you, on the back | 1 |
| 12 mm latching power button | left side of the head | 1 |
| **12 mm momentary scan button** (hold to scan) | left side of the handle top, under the right thumb | 1 |
| **I2S amplifier** MAX98357A (Adafruit #3006) + **28 mm 8 Ω speaker** (Adafruit #1890) | right head wall, speaker behind a small grille | 1 each |
| M2 × 12 self-tapping screws | nine bosses, shell to shell only | 9 (+1 spare) |
| Dupont jumpers (F-F, M-F, M-M), 22 American Wire Gauge (AWG) wire, 3 × 10 kΩ, foam pads, heat-shrink | | [full BOM](docs/BOM.md) |

## Two colours, one filament changer

| Automatic Material System (AMS) slot | Colour | Where | Share |
|---|---|---|---|
| 1 | white `#F2F4F5` | the body | 66 % |
| 2 | deep ocean blue `#0B3D91` | handle sleeve, raised side panels, the arc's inner face and band, side lines, lens halo and dish, screen rim and bezel, seam band, handle line | 34 % |

Each shell is **one object made of two aligned parts, white and blue**, printed seam-face down on a Bambu Lab P1S with an AMS. Supports stay inside the open shell. [PRINTING.md](docs/PRINTING.md)

![Both shells on the bed, seam face down](docs/img/web/arc22_plates.jpg)

## Before you build

Read the [pre-production audit](docs/AUDIT.md) first: it lists what the model checks, what is only estimated, and what you must measure on your own parts before printing the shells.

## Circuit schematic

[![Electrical schematic: battery, charger and 5 V boost, power button, ESP32-S3 header J1 to the breadboard hub, display and camera; header J3 to the hold-to-scan button and the I2S amplifier and speaker](docs/img/blueprint/blueprint_3_electrical.png)](docs/img/blueprint/blueprint_3_electrical.svg)

Generated by `tools/make_blueprint.py` from `hardware/connectors.yml` and `hardware/connections.csv`, so it always matches the wiring tables; the script stops if a power rule breaks (no 5 V on a GPIO, no battery current or module ground through the breadboard, the raw cell never on the ESP32). Click it for the full-size vector version. Every wire with colour, gauge and length: [CONNECTIONS.md](docs/CONNECTIONS.md). Nothing has been wired or powered from it yet.

## Wiring

![Wiring at a glance](docs/img/wiring_overview.png)

Each general-purpose input/output (GPIO) pin and where it goes:

| GPIO | Goes to | GPIO | Goes to |
|---|---|---|---|
| GPIO4 | camera SDA (breadboard) | GPIO11 | display SDI + touch T_DIN (breadboard row) |
| GPIO5 | camera SCL (breadboard) | GPIO12 | display SCK + touch T_CLK (breadboard row) |
| GPIO6 | display LED *(optional)* | GPIO13 | touch T_DO |
| GPIO7 | display RESET | GPIO14 | touch T_IRQ |
| GPIO8 | display DC/RS | GPIO15 | camera CS + 10 kΩ ↑ 3V3 |
| GPIO9 | touch T_CS + 10 kΩ ↑ 3V3 | GPIO16 | camera MISO |
| GPIO10 | display CS + 10 kΩ ↑ 3V3 | GPIO17 / 18 | camera MOSI / SCK |
| GPIO1 | hold-to-scan button to GND (internal pull-up) | GPIO40 / 41 / 42 | I2S amp BCLK / LRC / DIN (header J3) |

**3.3 V logic only.** Power: battery → charger (in the back of the arc, USB-C facing you) → removable RUN pigtail → 5 V. The button switches the charger's EN. Every wire with colour, gauge and length: [CONNECTIONS.md](docs/CONNECTIONS.md).

### Breadboard hub: rewire without soldering

| The hub on the left head wall | Hole by hole |
|---|---|
| ![ESP32 and breadboard inside the open head](docs/img/web/arc22_breadboard.jpg) | ![Breadboard map](docs/img/breadboard_layout.png) |

The breadboard holds the low-current nets: the 3V3 row, the shared SPI rows, the three chip selects with their 10 kΩ pull-ups, and the camera I2C. Lift the right shell off and you can re-route signals, add a sensor or swap a resistor. **5 V, module grounds and battery current never go through the breadboard;** they stay on soldered splices. One GND reference strip (column 17) is there for your own low-current experiments.

## Why it fits: wires are part of the model

Earlier designs fit bare boards, not boards with jumpers plugged in. ARC Field Scanner reserves space for every plugged connector, wire bend and strain relief, including the jumpers standing out of the breadboard and both USB-C plugs. It also checks each part's insertion path, the right shell **closing** onto the fully wired left half, and a 2 mm design wall everywhere. [CAD.md](docs/CAD.md)

## Build in 8 stages (0–7)
0. **Measure** your exact parts with calipers → `measurements/my_units.toml`
1. **Print fit samples**: screen deck, camera nose, wired ESP32 + breadboard wall gauge
2. **Check** the CAD: insertion paths and closing sweep, 0 failures
3. **Print the shells**, dry-fit empty, then fully wired; close by hand before screws
4. **Commission** on the bench: power → display/touch → camera image
5. **Enable on-device detection**: scan, select, learn
6. **Closed-case run**: 30 min, thermals, no resets
7. **Record** what passed and failed in [VALIDATION.md](docs/VALIDATION.md)

## ARC Field Scanner Studio — web and desktop app

![ARC Field Scanner Studio](docs/img/studio_model.png)

The 3D model, the drawings (circuit schematic, general arrangement, exploded sheet and the renders, all offline), a measurement editor that writes `my_units.toml`, wiring, build progress and CAD checks. Use it on the project website (`/app/`), install it from the browser, or download the desktop app from [Releases](../../releases): **Windows** (installer `.exe` and portable), **Linux** (`.AppImage`, `.deb`) and **macOS** (`.dmg`, unsigned, so right-click → Open the first time). The `release` workflow builds all three from one tag; only the Linux build has been launched so far. [More](docs/APP.md).

## Status

| Checked by scripts | Not yet done |
|---|---|
| 160 / 160 recorded CAD checks (including how snug each module sits, and a tolerance simulation of real prints and boards), watertight print meshes | 62 of 65 fit dimensions are reference values, not measured |
| wire list ↔ firmware pin map ↔ pull-ups ↔ no 5 V on the breadboard, in continuous integration (CI) | nothing printed, wired or powered yet |
| all dependency versions pinned | firmware not yet compiled (run the `firmware` workflow) |

Not waterproof: no Ingress Protection (IP) rating, and not for use underwater (the underwater picture is a render). Recognises the 80 everyday Common Objects in Context (COCO) types (not species, minerals or brands) and takes several seconds per scan.

## Make changes

```bash
git clone git@github.com:Normansrule/arc-field-scanner.git ~/projects/arc-field-scanner   # or https://github.com/Normansrule/arc-field-scanner.git
bash scripts/rebuild_all.sh   # CAD → checks → print files → app data → BOM + wiring (renders are optional)
```
Setup, everyday loop, firmware: [DEVELOP.md](docs/DEVELOP.md) · Publishing to GitHub from a fresh Ubuntu terminal: [PUBLISH.md](docs/PUBLISH.md)

| Folder | Contents |
|---|---|
| `cad/` | CadQuery source (every dimension in `arc22_params.py`), the Cycles renderer, and all generated 3D files in `cad/out/` |
| `hardware/` | BOM, connections, connectors (incl. breadboard rows), harness drawing |
| `firmware/` | ESP-IDF project: commissioning mode, local COCO detector, Wikipedia / QR |
| `docs/` | build guide and website; `docs/viewer/` is the glTF viewer, `docs/app/` is ARC Field Scanner Studio |
| `app/` | desktop wrapper (Electron) · `tools/` generators and checks · `.github/` CI and releases |

## Licences
Hardware **CERN-OHL-P-2.0** ([LICENSE-HARDWARE](LICENSE-HARDWARE)) · software **MIT** ([LICENSE](LICENSE)) · docs and images **CC BY 4.0** ([LICENSE-DOCS](LICENSE-DOCS)). Third-party parts keep their own licences ([CREDITS](docs/CREDITS.md)). Inspired by the scanner in *Subnautica*; an original fan design, not affiliated with Unknown Worlds.
