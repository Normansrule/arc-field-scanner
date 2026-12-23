# Manufacturing package

Everything needed to make an ARC Field Scanner, from open files. Each release also ships it as one download: **`arc-field-scanner-manufacturing-<version>.zip`** on the Releases page.

![Assembly](../docs/img/arc22_cutaway_labeled.png)

## 1 · What to print
| File | What | Notes |
|---|---|---|
| [`cad/out/fit_samples/`](../cad/out/fit_samples) | 3 fit samples | print first, single colour, 100 % |
| [`cad/out/print/3mf/`](../cad/out/print/3mf) · [`stl/`](../cad/out/print/stl) | `ARC22_LEFT_2COLOR.3mf`, or `ARC22_LEFT_WHITE` + `_BLUE`; same for RIGHT | load each pair **as one object**, assign AMS slots 1–2: white, ocean blue |
| [`cad/out/print/`](../cad/out/print) | OBJ + MTL, optional 3MF | same geometry, coloured |
| [`cad/out/step/`](../cad/out/step) | STEP (assembly + each shell) | edit in any CAD tool (Onshape, FreeCAD, Fusion) |

Settings and slicer steps: [PRINTING.md](../docs/PRINTING.md).

## 2 · What to buy
[`bom.csv`](bom.csv) — open in any spreadsheet. Readable version: [BOM.md](../docs/BOM.md).

## 3 · How to wire it
| File | What |
|---|---|
| [`connections.csv`](connections.csv) | **the** wire list: every wire, from-pin, to-pin, signal, colour, gauge, cut length |
| [`connectors.yml`](connectors.yml) | pin order of every header, breadboard row, resistor and splice |
| [`harness/arc22_harness.svg`](harness/arc22_harness.svg) | full harness drawing (WireViz) — also `.png`, `.html` |
| [`harness/arc22_harness.bom.tsv`](harness/arc22_harness.bom.tsv) | harness parts list |
| [CONNECTIONS.md](../docs/CONNECTIONS.md) | pin-by-pin tables per module |
| [breadboard map](../docs/img/breadboard_layout.png) | which jumper and resistor goes in which breadboard hole |

![Wiring at a glance](../docs/img/wiring_overview.png)

`python tools/build_mfg.py` regenerates the drawings and tables and **fails** if a wire, a header pin or a pull-up disagrees with the firmware pin map (`firmware/main/pins.h`), or if 5 V or a module ground would run through the breadboard.

## 4 · How to build, test and flash
[BUILD_GUIDE.md](../docs/BUILD_GUIDE.md) (stages 0–7, PASS / FIX / STOP) · [SAFETY.md](../docs/SAFETY.md) · [FIRMWARE.md](../docs/FIRMWARE.md) · [REQUIREMENTS.md](../docs/REQUIREMENTS.md) · [VALIDATION.md](../docs/VALIDATION.md)

## Licences
Hardware design files: **CERN-OHL-P-2.0** ([LICENSE-HARDWARE](../LICENSE-HARDWARE)) · software: **MIT** ([LICENSE](../LICENSE)) · documentation and images: **CC BY 4.0** ([LICENSE-DOCS](../LICENSE-DOCS)). With these licences and the published sources, the project aims to meet the documentation requirements for an [OSHWA certification](https://certification.oshwa.org/) application, which only the project owner can file; that has not been checked by OSHWA.

> Nothing here is physically validated yet: 62 of 65 fit dimensions are reference values. Measure your parts (Stage 0) and print the fit samples before the shells.
