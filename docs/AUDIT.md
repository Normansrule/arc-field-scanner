# Pre-production audit

A last review of the mechanical design and the electronics before the first real parts are bought and the first shells are printed (2026-12-23). Each point says how far it is known:

- **Checked in the model** — the CAD checks, mesh checks, wiring rules or the tolerance simulation test it on every rebuild. It is only as true as the part sizes fed in.
- **Estimate** — a calculation or simulation with assumed values. Your meter decides.
- **Measure first** — depends on the exact part you receive. Do it at Stage 0 of the [build guide](BUILD_GUIDE.md) before you print the shells.

Nothing here has been printed, wired or powered yet. The firmware has not been compiled yet either: the first build runs in GitHub Actions when the branch is pushed.

## Changed in this audit

| # | Area | Finding | Fix |
|---|---|---|---|
| A1 | Switch-on power | The boost on the charger can stall if switched on into more than about 200 mA. With the backlight wired straight on, about 1 start in 4 is estimated to exceed that. The old default wiring also left the LED pin with no clear connection. | The backlight is now **always** switched by GPIO6 and stays dark until the firmware fades it up (estimate: about 105 mA at switch-on, 0 % of starts over the limit). A Stage 0 bench test says which way to wire it: straight to GPIO6 with a 100 kΩ pull-down if the display has its own driver, or through a **BC327 PNP** high-side switch if it does not (new `ARC_BACKLIGHT_INVERT` Kconfig option). A GPIO is never asked to drive the LEDs directly. |
| A2 | Power button | Wired across its normally-open contact, the latching button meant *pushed in = off*, the opposite of what anyone expects. | Wire the **common + normally-closed** contacts: pushed in = on. BOM asks for an SPDT/DPDT latching button. Sheets, wiring page and safety page updated. |
| A3 | Battery plug | JST-PH battery leads are not wired the same way by every maker; a reversed plug on the charger is the most likely way to damage it on day one. | Polarity check added to Stage 0 and to the wiring and safety pages. |
| A4 | Charging | The charger has a fixed 6 hour timer, and its linear charge chip can give off up to about 2 W while charging a flat 4400 mAh pack inside a closed PLA handle. | Charge switched **off** (about 5 h from empty at 1 A, estimate). Keep the 1 A rate (500 mA cannot finish inside the timer). Watch the first charge open and the second closed; the back of the arc should stay below about 45 °C, otherwise print in PETG. |
| A5 | Screws | Alek asked for 2 mm screws only. | Already so: **nine M2 × 12 self-tapping pan-head screws** (any drive), the only screw size in the build, no inserts. BOM, build guide and driver spec now say so, with a magnetic driver for the deep wells and a note on re-using the thread. |
| A6 | 5 V rail | A large bulk capacitor is a tempting "fix" for resets, but it adds to the start-up surge the boost must start into. | Stated on the wiring page: no extra bulk capacitor. |
| A7 | Charging port | Alek asked for the USB-C on the back. | Charger moved into the back of the arc, USB-C facing the user; battery reaches it through a 300 mm JST-PH extension along the bottom bar; two fingers hold the port end down. All CAD and fit checks pass. |

## Mechanical

| Point | Status | Notes |
|---|---|---|
| Every board, plugged connector, wire bend and strain relief fits the cavity with no collisions | Checked in the model | 221 CAD checks + mesh checks pass on every rebuild |
| Halves close by hand with no module pressure | Checked in the model | swept-volume check; confirm at Stage 3 |
| Screws clamp shell to shell only, never a module; every pilot hole stays blind | Checked in the model | closest boss is 8.9 mm from a module; 6 mm thread engagement per screw (3 × the diameter) |
| Fit under print variation | Estimate | tolerance simulation: every axis 96-100 % snug; the battery pack has the widest spread (0.2-0.3 % may not go in) |
| ESP32 board width, charger board size, battery pack size | **Measure first** | clone boards vary. Enter your numbers in the Studio app's Measure view (or `measurements/my_units.toml`) and rebuild before printing; 74 of 77 part sizes are still reference values |
| Fit samples before full shells | Process | print the three fit samples (Stage 1) before committing about 375 cm³ of filament |
| Wall strength around bosses | Print setting | 4 walls (PRINTING.md) make the 2 mm wall and the boss walls solid perimeters |
| Not gun-like, plain body | Design rule | scan button on the side of the head, no trigger shape, no lettering or marks on the body |

## Electronics

| Point | Status | Notes |
|---|---|---|
| Pin map avoids the ESP32-S3's strapping pins (0, 3, 45, 46), USB pins (19, 20) and the octal PSRAM pins (35-37) of the N16R8 module | Checked by hand | camera 4, 5, 15-18; display 6-14; scan button 1; sound 40-42 |
| No 5 V or battery current through the breadboard; every GPIO sees 3.3 V logic only | Checked in the model | wiring rules in `tools/build_mfg.py` and the schematic script refuse to draw a sheet that breaks them |
| Peak load in use (Wi-Fi burst, bright screen, camera streaming, sound) | Estimate | about 540 mA typical, 630 mA worst drawn, under the 1 A boost rating |
| Battery life | Estimate | about 10 h of field use (8.8-11.1 h), 13 h with the screen dimmed |
| Start-up current under the boost's ~200 mA limit | Estimate, then **measure** | Stage 4a: ten switch-ons on a USB meter |
| Speaker level | Design limit | firmware caps the level at −12 dBFS (about 0.1 W into the 0.25 W speaker) |
| Display VCC on 5 V; camera VCC on 3.3 V or 5 V | **Measure first** | find the regulator on your boards ([WIRING.md](WIRING.md)) |
| J3 pin order for the scan button and I2S wires | **Measure first** | read the silkscreen on your board |
| Charge time and charger temperature | **Measure** | Stage 6 |
| Firmware builds and runs | Not yet | compiles for the first time in CI on the pushed branch; then Stages 4-5 on the bench |

## Order of work before printing the real shells

1. Buy the parts in [BOM.md](BOM.md) (include the BC327 set and an SPDT latching button; both are cheap).
2. Stage 0: measure, do the backlight test, the battery polarity check and find the button's NC contact.
3. Enter the measurements, rebuild, confirm 0 failed checks.
4. Print the fit samples, then the shells.
5. Bench-commission with the case open (Stage 4) before closing anything.
