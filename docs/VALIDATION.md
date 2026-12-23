# Validation — what is checked, and what is not

Two kinds of evidence, never mixed:

- **RECORDED** — produced by scripts from the CAD model and exported files. Reproducible, but only as good as the numbers in `cad/arc22_params.py`, and **62 of the 65 measured values are still nominal (VERIFY)**.
- **PHYSICAL** — done with real parts on a real printer. **Every physical item below is currently UNVERIFIED.**

## RECORDED checks

| Area | Result | Details |
|---|---|---|
| CAD self-consistency (`cad/validate_arc22.py`) | 160 / 160 pass at nominal values | [cad_checks.md](validation/cad_checks.md): envelope, bed fit (seam face down), side fillets, minimum skin thickness, hard parts and wire fields vs shells (both USB-C plug corridors cross the wall only through their ports), module-to-module room, insertion paths, closing swept volume, routes, hand opening, screws, at most four filaments, colour regions, and **module fit play**: how far each module can move in the closed shells, in six directions, graded snug-not-tight ([fit_play.md](validation/fit_play.md)), and a **tolerance simulation** of print and board spread ([tolerance_mc.md](validation/tolerance_mc.md)) |
| Exported meshes (`cad/export_arc22.py`) | pass | [mesh_checks.md](validation/mesh_checks.md): all four STL regions (two shells × white and blue) watertight, body by body, consistent winding, volume within 0.2 % of the B-rep |
| Power simulation (`tools/power_sim.py`) | estimates only | [power_sim.md](validation/power_sim.md): switch-on load against the boost's ~200 mA start-up limit (backlight wired to power: ~190 mA typical, over the limit in ~26 % of draws; backlight on GPIO with soft start: ~105 mA, 0 %), peak in use ~510 mA of 1 A, battery life ~10 h field use (~13 h on DIM). Every current is an estimate until measured at Stage 4 |
| Fit-sample generation | pass | each sample is one solid; the wall gauge frame stays out of the reserved ESP32 and breadboard wire volume (0 mm³) |
| Firmware static checks (`tools/verify_project.py`) | pass | pin map unique and on safe GPIO, matches [WIRING.md](WIRING.md); sdkconfig; version pins; git components at pinned commits; no credentials in git |
| Manufacturing data (`tools/build_mfg.py`) | pass | 51 wires/legs, 24 connectors and breadboard rows: every firmware GPIO in `pins.h` reaches its module pin through the breadboard, all three CS rows have 10 kΩ pull-ups to the 3V3 row, no GPIO or 3V3 net touches 5 V/battery, 5 V and module grounds never touch the breadboard, one wire per header pin and per breadboard hole. Header pin orders themselves are from reference pinouts and are UNVERIFIED on your boards |
| Pinned dependency existence | confirmed 2026-09-30 | ESP-IDF v5.4.2, arduino-esp32 3.2.1, esp-dl v3.3.6 (contains coco_detect 0.4.0 and YOLO11N_320_S8_V1), LovyanGFX 1.2.28, ArduCAM commit 066a7ea — all resolved on GitHub |
| ARC Field Scanner Studio web app | pass (headless Chromium, 2026-11-16, after the rename) | loads at 1440 × 900 with no console errors or failed requests. Earlier (2026-10-27): Mk IV model loads in the Model view at 1440 × 900 with no console errors; envelope and screw count read from the build data. (The full five-view check at 1440 × 900 and 390 × 844, and the `my_units.toml` download, were last run on 2026-10-04 against Mk II) |
| Interactive demo (`docs/demo/`) | pass (headless Chromium, 2026-11-17) | loads at 1440 × 900 and 390 × 844 with no console errors or failed requests, no horizontal scroll; axe-core 4.10.2 WCAG 2 A/AA rules report 0 violations; SCAN works from the keyboard; with reduced motion the scan jumps to its result and nothing auto-rotates. It is a simulation: timing, confidences and article text are illustrative, not device results |
| Website + glTF viewer | pass (headless Chromium, 2026-11-17, after the rename; axe-core WCAG 2 A/AA: 0 violations on the landing page at 1440 and 390 wide, viewer and Studio) | landing page at 1440 × 900 and 390 × 844, and `viewer/`, load with no console errors; `arc22.glb` loads, the shells open with the slider and the electronics show. The docs-page Jekyll layout was **not** built locally (no Jekyll available here); GitHub Pages builds it on push |
| ARC Field Scanner Studio desktop app | packages on Linux (`electron-builder --linux --dir`, 2026-11-16); last launched 2026-10-02 as ARC-22 Studio | Electron 44.5.1 window loads the app over `arc22://` with no console errors; `.AppImage` and `.deb` package. Windows/macOS installers are built by the `release` workflow and have not been launched |
| Firmware compilation | **NOT DONE** | the source has not been cross-compiled. Run the `firmware` GitHub Actions workflow (or build locally) and keep the log. Source present ≠ compiled |

What a recorded PASS means: *with the nominal numbers, nothing printed occupies space reserved for a part, a plugged connector, a wire bend or a cable route, at rest, during insertion, or while the right shell closes.* It does not mean your parts have those numbers.

## PHYSICAL checks — all UNVERIFIED

| # | Check | Stage | Status |
|---|---|---|---|
| P0 | Header pin order of YOUR ESP32, display and camera matches `hardware/connectors.yml` | 0 | UNVERIFIED |
| P1 | Measured values entered for display, camera, ESP32, breadboard, plugs, button, charger, battery | 0 | UNVERIFIED |
| P2 | Fit samples 01–03 print at 100 % and fit snug, wired (ESP32 + breadboard), without contact on glass/lens/components | 1 | UNVERIFIED |
| P3 | Bambu Studio import: correct colour assignment of the WHITE/BLUE regions (and nothing else), toolpaths inspected, supports removable from inside | 3 | UNVERIFIED |
| P4 | Shells print with removable supports; clips and slots intact | 3 | UNVERIFIED |
| P5 | Empty halves close by hand; lip/groove seats all round | 3 | UNVERIFIED |
| P6 | Fully wired halves close with gentle hand pressure before any screw | 3 | UNVERIFIED |
| P7 | M2 × 12 screws hold in the printed bosses without stripping; no module pressure | 3 | UNVERIFIED |
| P7b | Breadboard holds its jumpers with the case closed; no jumper pops out when the scanner is shaken gently | 3 | UNVERIFIED |
| P8 | Ergonomics: handle comfortable, the loop clears a hand (and a glove), nothing blocks the lens or screen | 3 | UNVERIFIED |
| P9 | Charger: start-up with the real load, peak current, restart, temperature, full charge within the 6 h timer | 4 | UNVERIFIED |
| P10 | Display colours/orientation, touch calibration to all corners | 4 | UNVERIFIED |
| P11 | Camera SPI + I2C, image upright and focused (optics) | 4 | UNVERIFIED |
| P12 | Firmware builds with the pinned versions (real build log) | 4 | UNVERIFIED |
| P13 | Local detection runs on-device; boxes align; measured end-to-end latency | 5 | UNVERIFIED |
| P14 | Selection, Wikipedia fetch with Wi-Fi off during detection; cache and QR fallbacks | 5 | UNVERIFIED |
| P15 | 30-minute closed-case run: no resets, thermals acceptable | 6 | UNVERIFIED |
| P16 | Endurance: charge/discharge cycles closed, repeated open/close of the shells | 6 | UNVERIFIED |

## How to update this file
When you complete a physical check, change its status to `VERIFIED <date> — <your part numbers / notes>` or `FAILED <date> — <what happened>`. Keep failures; they are the most useful lines in this file.

Never describe the build as perfect-fit, fully tested or waterproof. It has no Ingress Protection (IP) rating.
