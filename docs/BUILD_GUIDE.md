# Build guide

> **Prefer to watch first?** [Build it step by step](build/) scrolls through the same stages while the 3D model assembles itself.

Every other document hangs off this one. Work through the stages **in order**. Each stage lists the parts, the steps, what to measure, and three outcomes:

- **PASS** — go to the next stage.
- **FIX** — change a named value in `measurements/my_units.toml` (or a design value), run `bash scripts/rebuild_all.sh`, repeat the stage.
- **STOP** — do not continue; something is wrong enough that continuing wastes plastic, parts or a battery.

> **Status of this design.** The Computer-Aided Design (CAD) model passes its own recorded checks, but **nothing physical has been verified**: not the fit, not the slicing, not the firmware on hardware. Read [VALIDATION.md](VALIDATION.md). This guide is how *you* do that verification. Never call a build perfect-fit, fully tested or waterproof.

**Why this design exists.** Earlier versions passed CAD checks with plain blocks for the boards, then did not fit the real boards *with their jumpers plugged in*. ARC Field Scanner models every board as its populated circuit board **plus** solder, pin projection, the plugged-in 2.54 mm Dupont housing, a straight wire exit, the first relaxed bend and strain relief ([CAD.md](CAD.md)). Boards seat snug on soft pads at bare corners; wires stay free to move.

**Mk IV "Loop" layout.** Display glass-up under the top deck · ESP32 standing on end and the breadboard hub on the left head wall · camera in the nose · battery (two 18650 cells in one pack) upright in the handle · charger in the back of the arc with its USB-C facing back, toward you · programming USB-C under the head, inside the hand loop · power button on the left side of the head.

![Inside the LEFT shell](img/arc22_cutaway_labeled.png)

---

## Stage 0 — Measure your exact parts

A family name is not a dimension: two "ESP32-S3-N16R8" boards or two "4.0 inch ST7796S" modules can differ by millimetres.

**Parts:** display, camera, ESP32-S3 board, mini breadboard, the actual Dupont jumpers you will use (plugged in), latching button, charger board, battery. **Tools:** digital calipers, phone camera, a ruler for photos.

**Steps**
1. Photograph each board from the front, back and each edge, with a ruler in frame. Save photos in `measurements/photos/` (keep them local if you prefer).
2. Copy `measurements/my_units.toml.example` to `measurements/my_units.toml`.
3. Measure every item in [MEASUREMENTS.md](MEASUREMENTS.md) and enter it under `[measured]`. The important ones:
   - display: printed circuit board (PCB) width/height/thickness, glass outline and its offset from the PCB, active-area offset, glass stack height, tallest back-side part, header edge and pin count, **bare PCB at each corner (front and back)**;
   - camera: PCB size, lens diameter and how far it projects, optical-centre offset, header position and direction (pins pointing back or down), **Mini vs Mini Plus** (printed on the board);
   - ESP32-S3: length/width, tallest top-side part, USB-C overhang and how many USB ports, header row position, **which corners are bare**;
   - breadboard: length, width, thickness **including** its adhesive tape, and how far a male jumper housing stands out of it;
   - Dupont: housing length on the pin, the straight length before the wire can bend, the first *relaxed* bend radius of a bundle;
   - USB-C programming cable: overmold width and thickness;
   - button: body depth incl. terminals and solder; charger: size, USB-C position, bare corners; battery: size.
4. **Backlight test:** with the display loose on the bench, measure the current from 3V3 into its LED/BL pin ([WIRING.md](WIRING.md#backlight-control-default-build)). Under about 5 mA = the display has its own driver; more than about 30 mA = use the BC327 fallback. Note which.
5. **Battery plug polarity:** with the meter, check that the pack's red lead lands on the charger's **+** pin. Do not plug it in until it does.
6. **Power button:** find the common and normally-closed lugs with the continuity beep (beeps with the button out).
7. Run `bash scripts/rebuild_all.sh`. The build prints every value still marked VERIFY.

**PASS** all values that affect fit are measured and the rebuild reports 0 failed checks.
**FIX** a check fails → read the failing row in [docs/validation/cad_checks.md](validation/cad_checks.md), relocate the part or change a design value; never scale the scanner.
**STOP** your camera is an ESP32-CAM, a bare OV2640 ribbon or an Arducam Mega; your display is not ST7796S + XPT2046; your battery is not a protected 1S pack (two 18650 cells in parallel, about 69 × 37 × 18 mm) — this design does not apply.

---

## Stage 1 — Print the three fit samples (100 %)

**Parts:** `cad/out/fit_samples/`: `01_SCREEN_DECK`, `02_CAMERA_NOSE`, `03_WALL_ESP32_BREADBOARD_…_GAUGE`. One colour, the same material as the shells, settings from [PRINTING.md](PRINTING.md). They are test pieces, never installed.

![The three fit samples](img/web/arc22_samples.jpg)

**Steps**
1. Print all three at 100 % scale (check the slicer did not rescale).
2. **01 screen deck** (prints deck-down): lay the display in glass-down: the PCB corners slide into the four corner slots with foam on both jaws. Look through the window: the active area is centred and no edge of the glass touches plastic.
3. **02 camera nose:** slide the camera into the corner slots; the lens sits centred in the aperture with an even gap all round and does not rub when you wiggle the board.
4. **03 wall gauge:** stand the ESP32 on end, USB-C down, and press it onto the pads until the four clips snap (gently). Stick the breadboard on its pad, sliding it under the two top tabs. **Now plug in every jumper you will use**, including the ones into the breadboard, bend the bundles the way they will run, and check they stay inside the frame without forcing.
5. Check the wired fit **separately** from the thin frames: a frame that flexes can hide a clash.

**Measure** gaps with feeler gauges or paper strips: glass-to-wall, lens-to-aperture, plug-to-frame.

**PASS** every board seats snug, cannot rattle or fall out, nothing touches glass or lens, all plugs and bends fit.
**FIX** loose or tight → adjust the measured value (not a fudge factor), rebuild, reprint the sample.
**STOP** hard contact on a component, glass interference, frame flex needed to close, blocked connector, lens rubbing.

---

## Stage 2 — Clearance, insertion and closing checks (CAD)

**Steps**
1. `python cad/validate_arc22.py` (already part of the rebuild).
2. Read [docs/validation/cad_checks.md](validation/cad_checks.md). It checks every hard part and every reserved wire field against both shells, module-to-module room, the **insertion path** of each module, and the **closing swept volume** of the right shell descending onto the fully wired left half — not just final positions.
3. Open the [3D viewer](viewer/), slide **Open**, and compare with the [labelled cutaway](img/arc22_cutaway_labeled.png).

**PASS** 0 failed. **FIX** any FAIL. **STOP** if you would have to remove a wire field or a strain-relief allowance to make it pass — that is the exact mistake ARC Field Scanner exists to prevent.

---

## Stage 3 — Print the shells, dry-fit empty, then fully wired

**Parts:** LEFT and RIGHT shells (white and blue, [PRINTING.md](PRINTING.md)), 9 × M2 × 12 self-tapping screws, foam pads.

**Steps**
1. Print LEFT and RIGHT. Inspect for stringing inside slots and clips; clear support from every slot.
2. **Empty dry-fit:** put the halves together by hand. The lip and the nine boss stubs on the RIGHT seam must enter the LEFT groove and sockets all the way round with no force. No screws yet.
3. Stick 0.5–1 mm non-conductive foam on every pad and slot jaw.
4. **Install into the LEFT shell (it lies on its side, seam up):** display (glass up into its corner slots under the deck), ESP32 (standing on end, USB-C down over the programming port; press until the clips click), breadboard (adhesive back on its pad, under the top tabs), camera (into the nose slots, lens into the aperture), battery pack (stand it in the handle ribs, leads down), charger (into its edge slots in the back of the arc, USB-C behind the back port, under the two fingers; plug the battery extension in first), button (through the left side of the head, nut inside). See [WIRING.md](WIRING.md).
5. Plug every Dupont lead and populate the breadboard from the [breadboard map](img/breadboard_layout.png). Dress bundles into the reserved routes ([cutaway](img/arc22_cutaway_labeled.png): the orange tubes), restrain with soft removable ties or tape; never pinch a bundle under a rib.

   ![Breadboard hub](img/web/arc22_breadboard.jpg)
6. **Fully wired dry-fit:** lower the RIGHT shell straight down. It must close with **gentle hand pressure before any screw**.
7. Only then fit the nine M2 × 12 screws from the RIGHT side (the only screw size in the build; slim magnetic driver, ≥ 60 mm shaft, ≤ 4 mm diameter; the wells are up to 47 mm deep, so seat each screw on the bit before lowering it in). On a re-assembly, turn each screw backwards until it clicks into its old thread before tightening, so it doesn't cut a new one. Snug, not tight: they clamp shell to shell, never a module.

**PASS** closes by hand, no creak/press on any board, nothing rattles when shaken gently.
**FIX** a bundle needs re-dressing → re-route; a jumper on the breadboard stands too tall → use a lower-profile jumper or move it to a free hole of the same row; a slot is tight → foam thickness or measured value.
**STOP** it only closes with force, or a screw is needed to pull the halves together.

---

## Stage 4 — Bench commission (power, display/touch, camera) — `COMMISSION_CAPTURE_ONLY`

Do this on the bench with the case **open**. Read [SAFETY.md](SAFETY.md) first.

**4a Power** (no ESP32 connected yet — RUN pigtail unplugged)
1. Battery → charger battery JST. Charge from the **charger's** USB-C. Check charge LED behaviour.
2. Meter the charger 5 V output with the button pushed in (output on) and out (output off).
3. Plug the RUN pigtail; with the system load connected, measure startup behaviour, peak current during Wi-Fi + detection later, and board temperature.
4. **Switch-on current.** Put a USB power meter (or a multimeter on the 5 V line) between the charger output and the RUN pigtail and switch on ten times. Note the highest reading in the first second. The power simulation ([power_sim.md](validation/power_sim.md)) estimates about 190 mA when the backlight is wired straight to power, and about 1 start in 4 above the boost's ~200 mA limit. The default build switches the backlight from GPIO6 (Stage 0 backlight test), so it stays dark through boot and fades up over about 0.2 s; the simulation puts switch-on at about 105 mA that way, against about 190 mA with the light wired straight on. If yours reads above about 180 mA, or the scanner sometimes fails to start, check the backlight wiring and Kconfig first.

**4b Display + touch** — flash the commissioning firmware ([FIRMWARE.md](FIRMWARE.md)). Programming sequence: **turn off → unplug charging USB → unplug RUN → connect computer USB to the programming port under the head**.
- Page 1: colour bars in the stated order, arrow points forward, toward the camera nose (away from you when you hold the handle; the display header end is nearest you). Calibrate touch (tap the arrow tips).
- Page 2: draw — the dot follows your stylus everywhere, including corners.

**4c Camera, scan button and sound** — page 3 shows SPI OK, I2C OK, OV2640 ID, and a live still loop: image upright, the right way round, in focus at arm's length (turn the S-mount lens to focus, then lock it). Hold the side scan button: the screen shows SCAN BUTTON: PRESSED and you hear the scan hum; release for the chime ([AUDIO.md](AUDIO.md)).

**PASS** all three; supply stays in range with no brown-out resets.
**FIX** no sound → amp 5 V/GND splice leads, the three I2S jumpers on J3 (GPIO40/41/42), speaker leads in the terminal; label never changes → GPIO1 and the button's GND on J3. **FIX** rotation/colour → `ARC_LCD_ROTATION`, `invert`, `rgb_order`; image upside down → `ARC_CAM_FLIP_180`; SPI/I2C fail → wiring, a jumper in the wrong breadboard row, pull-ups, camera VCC ([WIRING.md](WIRING.md)). The breadboard makes these fixes a re-plug, not a re-solder.
**STOP** anything gets hot, the charger output collapses at start-up (its boost converter can stall above ~200 mA when switched on into a load), the cell swells or smells.

---

## Stage 5 — Enable local inference

1. `idf.py menuconfig` → *ARC Field Scanner* → untick *Commissioning mode* (or set `CONFIG_ARC_COMMISSION_CAPTURE_ONLY=n`), rebuild, flash (full flash includes the model partition).
2. Aim at a cup, bottle, keyboard or chair (they are among the 80 COCO categories). **Press and hold the side button** until the chime (let go early and it stops). The radio is off; a still is captured and detection runs **on the ESP32-S3**. Expect several seconds — Espressif lists about 6.2 s for this model alone on an ESP32-S3; your full time is unmeasured until you measure it.
3. Boxes and names appear. Tap a box (or a list row) to select it, then **LEARN** for the Wikipedia intro. Without Wi-Fi it shows a QR code; **GOOGLE** shows a search QR.

**Measure** decode and detection time (shown on screen and in the serial log), PSRAM free before/after.
**PASS** boxes line up with objects, selection works, article or QR appears, no reset; releasing the button always stops the scan sound and never starts another scan.
**Measure** also the time from press to chime (the progress bar learns it) and whether the sound is loud enough at arm's length (raise `ARC_AUDIO_VOLUME_PCT` up to 100, never the cap).
**FIX** boxes offset → orientation settings; nothing found → light, distance, `ARC_SCORE_THRESHOLD_PCT`.
**STOP** resets during detection (power), or detection needs the network (it must not).

---

## Stage 6 — Monitored closed-case run

1. Close the case (stage 3 rules). Run 20 scan + lookup cycles over ~30 min while charging is **not** connected.
2. Every 5 minutes note case temperature near the ESP32 and charger (finger test + an infrared thermometer if you have one).
3. Then one full charge cycle with the case closed, scanner switched off, monitored: the back of the arc around the charging port should stay below about 45 °C on the outside ([SAFETY.md](SAFETY.md#charging)).

**PASS** no resets, no hot spots, charge completes (the charger has a fixed 6 hour safety timer — a large cell can hit it).
**STOP** any resets, smell, heat you cannot keep a finger on, or swelling.

---

## Stage 7 — Update the files and tell the truth

1. Commit your `measurements/my_units.toml` (optional), photos, and the regenerated outputs.
2. Update [VALIDATION.md](VALIDATION.md): move each PHYSICAL item you actually tested from *unverified* to *verified on <date> with <part numbers>*, and record what failed.
3. Keep the words "perfect fit", "fully tested" and "waterproof" out of your notes. Enclosed is not waterproof; ARC Field Scanner has no Ingress Protection (IP) rating.
