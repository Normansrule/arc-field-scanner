# CAD — how the model is built and checked

The enclosure is code: **CadQuery** (a Python library on top of the OpenCascade kernel) builds both shells from named parameters. Nothing is drawn by hand, so every output can be regenerated after you change a measurement.

![ARC Field Scanner Mk IV, studio hero](img/web/arc22_hero.jpg)

## Rebuild order
```bash
python -m pip install -r cad/requirements.txt
bash scripts/rebuild_all.sh
```
which runs, in order:

| Step | Script | Produces |
|---|---|---|
| 1 | `cad/build_arc22.py` | LEFT/RIGHT shells, the colour regions (white and blue), modules, wire fields, routes → `cad/build/*.brep` (cache) |
| 2 | `cad/validate_arc22.py` | recorded checks → [docs/validation/cad_checks.md](validation/cad_checks.md) |
| 3 | `cad/export_arc22.py` | STEP, OBJ+MTL, aligned STL regions, two-colour 3MF, glTF, reference CAD, [mesh checks](validation/mesh_checks.md) |
| 4 | `cad/fit_samples_arc22.py` | the three print-first fit samples |
| 5 | `cad/render_arc22.py` | the images in `docs/img/` and the turntable in `docs/media/` (Cycles, through Blender's `bpy` module; optional, slow on a laptop CPU) |

All dimensions live in `cad/arc22_params.py`; geometry in `cad/arc22_geometry.py`. The renderer needs `pip install -r cad/requirements-render.txt` (Blender 4.2 as a Python module, Python 3.11).

## Coordinate systems — never mix them
- **Assembly coordinates** (STEP, BREP, every check): X back-to-front (+X toward the camera nose; the back of the arc is at X = −10), Y width (seam at Y = 0, LEFT is Y < 0), Z up (the bottom of the loop sits at Z = 4). Bounds 238 × 102 × 238 mm.
- **Print coordinates** (STL/OBJ/3MF): one transform **per shell** (`cad/out/print/PRINT_TRANSFORMS.json`), applied identically to that shell's colour regions: seam face down, outside up. To change a colour region, edit `accent_tools()` in assembly coordinates and rebuild; never edit a printable mesh.
- **glTF** (`cad/out/gltf/ARC22.glb`, the web viewer): metres, +Y up; assembly (x, y, z) becomes (x, z, −y).

## The shape (Mk IV "Loop")
Four rounded members, each a 2-D profile extruded across the width with rounded side edges, fused into one skin. The cavity is the same four members offset inward by the **2 mm design wall**, so the wall is 2 mm everywhere (the sampled check reads a 1.92 mm minimum on curved faces, within its tolerance). Raised details (armour plates, side panels, the screen rim) are added to the **outside only**: they make the wall thicker, never thinner.

| Member | What it is |
|---|---|
| **Arc** | the back of the loop: an outer circle minus an offset inner circle. Its back face carries a **segmented blue band**; each side has raised armour plates with blue seams and a **blue line** along the outer edge; the inner face (where your knuckles are) is ocean blue |
| **Head** | a rounded pebble on top: the 4" touchscreen lies glass-up under a blue **rim** with a thin **bezel**; raised, plain ocean-blue side panels (no lettering, logos or decals anywhere on the body); status dots on the rear of the deck; the camera looks out of a recessed **lens dish** with a cyan halo in the rounded nose |
| **Handle** | upright, straight under the nose, ocean-blue sleeve with a line down the front; the battery stands inside it |
| **Bottom bar** | closes the loop; carries the battery extension from the handle to the back of the arc |

Because the handle sits under the nose and the bar closes the loop, nothing juts forward of the hand: the silhouette is a closed, rounded D, not a pistol.

Only functional openings exist: touch window, lens aperture, power button, charging USB-C (back of the arc, facing the user), programming USB-C (under the head, inside the hand loop), nine screw wells, and the hand opening. The hand opening never reaches the electronics cavity.

## Inside: what sits where

![Inside the LEFT shell](img/arc22_cutaway_labeled.png)

| Module | Place | Held by |
|---|---|---|
| Display + touch | under the top deck, glass up, header at the rear end | four corner slots hanging from the top wall, foam on both jaws, nothing on the glass |
| ESP32-S3 | left head wall, **standing on end**, component side to the wall, USB-C pointing down through the head floor | pads on the bare antenna-end corners, four lay-in snap clips, end stops, a USB-end tab |
| Breadboard hub | left head wall, next to the ESP32, holes facing the seam | flat pad for its adhesive back, ledge, end stops, two top tabs |
| Camera | the nose, behind the lens dish, looking forward; header on the bottom edge, plugs pointing back | four corner slots tethered to a **nose plate** that keeps a full 2 mm wall behind the dish; the lens floats 1 mm clear in its aperture |
| Battery (2 × 18650 pack) | upright in the handle | three foam-lined ribs with a straight-sided cut-out (so the RIGHT half lifts straight off), matching foam-lined stops on the RIGHT half (front of the pack, clear of the power trunk), a floor ledge that leaves the factory lead exit free, and a top ledge so the pack cannot slide up the handle |
| Charger + 5 V boost | the back of the arc below screw S2, flat, USB-C facing back (toward the user) | two foam-lined edge slots at the end opposite the USB-C, tethered to the arc skin, and two fingers from the back skin over the USB-C end; the port opening is sized for the plug overmold |
| Button (power, latching) | left side of the head, by the arc | its own panel nut |
| Scan button (momentary) | left side of the handle top, under the right thumb; nothing on the front of the handle | its own panel nut; bezel in a 0.6 mm flat seat; goes in from outside |
| Speaker 28 mm | RIGHT head wall, face-down behind a grille of Ø1.6 mm holes in the blue side panel | printed ring (0.3 mm radial play) and a 0.8 mm adhesive foam gasket |
| I2S amp (MAX98357A) | RIGHT head wall, next to the speaker, header row up, jumpers toward the seam | four printed corner brackets and a 2 mm foam pad |

Nine **M2 × 12** self-tapping screws clamp **shell to shell only**; the recorded check confirms every boss is clear of every module. Each screw sits at the bottom of a Ø4.6 mm well in the RIGHT shell (32–47 mm deep), passes through a locating stub on the RIGHT boss into a socket in the LEFT boss, and bites about 6 mm into a blind pilot hole.

![The breadboard hub next to the ESP32](img/web/arc22_breadboard.jpg)

## Fit model (the point of the ARC Field Scanner)
Each module (`arc22_geometry.py`) has three kinds of geometry:

| Kind | Contains | Rule |
|---|---|---|
| **hard** | populated PCB, glass, lens/holder, tallest parts on each face, header + pin projection, **plugged-in Dupont housings**, male jumpers standing out of the breadboard, USB connectors, the battery pack | no plastic may intersect it, at rest **or while being inserted** |
| **field** | straight wire exit + first relaxed bend + strain relief behind every header, the breadboard jumper bend zone, open backs, both USB-C plug corridors (each may cross the wall only through its own port), glass and lens air gaps, battery lead exit | no plastic may intersect it |
| **bare** | corners/edges you verified have no parts | the only places a support may touch |

### Seam
The **RIGHT** shell carries a 1.6 mm lip on the inner part of the wall plus a 1.6 mm locating stub on each screw boss; the **LEFT** shell has the matching groove and sockets with 0.2 mm clearance. They locate the halves, hide the seam line, and let both shells print seam-face down: the LEFT stands on its flat seam face, the RIGHT on its lip and stubs.

## Colour regions (two filaments: white and blue)
Each shell is cut into **WHITE** and **BLUE** (deep ocean blue) regions by tool solids: the blue tool is the panels plus every line and trim detail, white is the rest. The design value `COLOURS` (default 2) switches back to four regions, adding **CYAN** lines and **GRAPHITE** trim, in that priority: cyan over graphite, graphite over blue. Surface details (the panel outline, the arc side lines, the seam band) live in a 1 mm skin that follows the outside, so no flat cut slices through a curved fillet. Measured share of the printed volume: white 66 %, blue 34 %.

## Recorded checks (`validate_arc22.py`)
Envelope and bed fit · one valid solid per shell · every side fillet made at full radius · **minimum skin thickness** (sampled every 0.5 mm) · every hard part and field vs both shells · module-to-module room · **insertion path** of each module swept in 1 mm steps · **closing swept volume** of the RIGHT shell descending onto the fully wired LEFT half (plugs, fields and routes included) · cable routes inside the cavity · hand opening sealed · screw bosses clear of modules, pilot holes blind · at most four filaments · the four regions rebuild each shell exactly.

These are self-consistency checks with nominal numbers. They do not replace Stages 0–3 of the [build guide](BUILD_GUIDE.md).

## Reference CAD (`cad/reference_cad/`, not printable, not vendor models)
`ARC22_REFERENCE_MODULES.step` (simplified PCBs, glass, lens, headers, plugs, breadboard, battery, charger, button), `ARC22_CLEARANCE_FIELDS.step`, `ARC22_WIRE_ROUTES.step`, `ARC22_TOPOLOGY.step` + `topology.json` (which module connects to which, and with what signals).

## Fit samples
`01_SCREEN_DECK` and `02_CAMERA_NOSE` are cut straight from the real shells. `03_WALL_ESP32_BREADBOARD_…_GAUGE` is the left-wall plate with the ESP32 pads/clips and the breadboard pad/ledge/tabs, plus an open 46 mm frame outlining the reserved plugged-wire volume. See Stage 1.

![Fit samples](img/web/arc22_samples.jpg)

![Exploded: LEFT shell, modules, RIGHT shell](img/web/arc22_exploded.jpg)
