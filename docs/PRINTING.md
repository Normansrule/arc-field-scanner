# Two-colour printing — Bambu Lab P1S + AMS

ARC Field Scanner prints as **exactly two pieces**: the LEFT shell and the RIGHT shell. Each one is printed **in one job** from two aligned colour regions, white and blue, not glued-on parts, so a printer with an Automatic Material System (AMS) does it without swapping spools.

![Both shells on the bed, seam face down](img/web/arc22_plates.jpg)

| AMS slot | Region | Colour | What it is | Share of the print |
|---|---|---|---|---|
| 1 | WHITE | #F2F4F5 matte white | the body | 66 % |
| 2 | BLUE | #0B3D91 deep ocean blue | handle sleeve, raised side panels, the arc's inner face, the arc band and side lines, lens halo and dish, screen rim and bezel, seam band, handle line | 34 % |

The line and trim details that used to be cyan and graphite are blue now, so the whole scanner needs two spools. To go back to four colours, set `COLOURS = 4` in `measurements/my_units.toml` under `[design]` and rebuild. A single-colour printer prints everything in one colour from the same files. The printer is a Bambu Lab **P1S** (256 mm bed); the A1 mini's bed is too small.

## Files (in `cad/out/print/`)

| Use | Files | Notes |
|---|---|---|
| **Quickest: 3MF** | `3mf/ARC22_LEFT_2COLOR.3mf`, `3mf/ARC22_RIGHT_2COLOR.3mf` | core-spec 3MF: one object made of two coloured parts, white and blue, and no other colours. **Not a validated Bambu Studio project**: expect to map the two colours to AMS slots yourself |
| **Safest: aligned STLs** | `stl/ARC22_LEFT_WHITE.stl` + `_BLUE`, and the same for RIGHT | four **colour regions** of two pieces, not four parts |
| OBJ with colours | `ARC22_LEFT.obj` + `ARC22_LEFT.mtl` (and RIGHT) | keep each OBJ next to its MTL |
| Editable | `cad/out/step/` | STEP stays in assembly coordinates |

All meshes of one shell share **one** transform (`PRINT_TRANSFORMS.json`): seam face down, outside up, centred on a 256 mm bed. Footprint 238 × 238 mm; heights 51.0 mm (LEFT) and 52.6 mm (RIGHT, including its seam lip). The recorded mesh checks are in [validation/mesh_checks.md](validation/mesh_checks.md).

## Import
**3MF:** open it in Bambu Studio. If it asks about loading geometry only, say yes. In the object list, give each part its filament: WHITE → 1, BLUE → 2.

**STLs (if the 3MF misbehaves):**
1. New project → import `ARC22_LEFT_WHITE.stl` and `_BLUE.stl` **at once**. When asked *"Load these files as a single object with multiple parts?"* answer **Yes**.
2. The parts must sit exactly inside each other. **Never move, drop, scale, rotate or re-arrange a colour part on its own**; transform the whole object only.
3. Assign filament 1 or 2 part by part, as in the table.
4. Repeat for RIGHT on a second plate.
5. Save the project from **your installed Bambu Studio** and print from that saved project.

Record what you saw (colours imported, warnings) in [VALIDATION.md](VALIDATION.md).

## Orientation: seam face down
Both shells print **open side down**, so the outside is the top of the print: the blue panels and lines are top surfaces and side walls, never support-scarred.
- The **LEFT** shell stands on its flat seam face (wall rim, screw bosses, ribs).
- The **RIGHT** shell stands on its seam **lip** and the nine **boss stubs**; the rest of its rim starts 1.6 mm up, a 0.9 mm ledge that prints without support.
- The inside ceiling (the inner face of each side wall) needs support. Use **tree supports, build-plate only** where possible; they stand inside the open shell and pull out through the seam.

## Starting settings (untested — tune them)
| Setting | Start at |
|---|---|
| Material | matte PLA for both colours (same temperatures, clean colour boundaries); PETG also works if you prefer it, both in PETG |
| Layer height | 0.16–0.20 mm |
| Walls | 4 (the 2 mm wall is then solid perimeters) |
| Top / bottom shells | 5 / 5 |
| Infill | 15–20 % gyroid (only the bosses and thick panels get any) |
| Plate | textured PEI |
| Brim | 5 mm on the RIGHT shell (it stands on a narrow lip) |
| Supports | tree, build-plate only first; enforce under the screen window's top edge if the preview shows it sagging |
| Prime tower | on; put it **inside the hand loop** on the plate, where there is room |
| Flushing | Bambu's suggested volumes per colour pair; flush into infill / supports to save filament |

Colour changes happen on every layer that holds more than one colour, so the job is long and the purge is real: budget a full spool of white and about two thirds of a spool of blue.

## Checks after slicing
Look at the toolpaths layer by layer before you print:
- colour boundaries in the right place: blue band segments on the arc, plain blue panels, the blue rim and bezel round the window, blue lines on the white body;
- no support **inside** a corner slot, a clip, the breadboard ledge or a USB-C port that you cannot reach to remove;
- the boss stubs on the RIGHT and the seam face on the LEFT touch the plate on the first layer.

## Bed fit
256 × 256 × 256 mm build volume. The recorded check allows an 8 mm margin all round (238 ≤ 240). If your slicer refuses, rotate the object on the plate **as one object**; never split or scale it.

## After printing
Remove supports, clear every slot, clip and port with a flush cutter, check the lip and stubs close by hand on the **empty** halves ([build guide](BUILD_GUIDE.md), Stage 3), then fit foam.
