# Blueprint drawing set

Three A2 sheets drawn for reading on a phone as well as on paper: near-black lines and text on white, one blue for the power path and highlights, dark amber for values not yet measured (every text colour at least 4.5:1 contrast). They are **generated**, not drawn: `tools/make_blueprint.py` reads the same sources as the rest of the build, so a number on a sheet can never drift from the CAD.

| Sheet | Shows | Files |
|---|---|---|
| 1 General arrangement | plan, elevation from the left, view on the nose, interior with the left shell removed; overall and key dimensions | [SVG](img/blueprint/blueprint_1_general_arrangement.svg) · [PNG](img/blueprint/blueprint_1_general_arrangement.png) |
| 2 Exploded view and schedule | exploded isometric with item balloons, parts list, fit-critical module sizes with their status | [SVG](img/blueprint/blueprint_2_exploded.svg) · [PNG](img/blueprint/blueprint_2_exploded.png) |
| 3 Electrical schematic | power path (battery → charger → RUN pigtail → B5V / BGND splices), every signal net in header pin order, breadboard strips, pull-ups, power rules | [SVG](img/blueprint/blueprint_3_electrical.svg) · [PNG](img/blueprint/blueprint_3_electrical.png) |

![Sheet 1: general arrangement](img/blueprint/blueprint_1_general_arrangement.png)

## Where the numbers come from

| Source | Used for |
|---|---|
| `cad/arc22_params.py` (+ `measurements/my_units.toml`) | every dimension and module size |
| `cad/out/gltf/ARC22.glb` | outlines and crease edges (read only; never edited) |
| `hardware/connectors.yml` | header pin order of each module |
| `hardware/connections.csv` | nets, breadboard strips, pull-ups, optional wires, wire colour / gauge |

Before drawing, the script:

1. compares the glb with the parameters (body length, width and height, display, ESP32 width, battery thickness, breadboard) and **fails** if the mesh is stale;
2. runs the wiring rules from `tools/build_mfg.py` (no 5 V, battery current or module ground on the breadboard; pull-ups present; GPIO nets never touch a supply) and **fails** if any rule breaks.

## Status colours

- **White**: a reference value (a published drawing or a nominal), not yet measured on your parts.
- **Amber, UNCONFIRMED**: no reliable source. Today that is the ESP32-S3 board width (published 25.4–28 mm; a board of 26.1 mm or more will not fit) and the charger (#6106) size. Measure them first ([MEASUREMENTS.md](MEASUREMENTS.md)).
- Once a value is in `measurements/my_units.toml`, the sheets show it as MEASURED after the next rebuild.

The sheets are reference drawings. Nothing has been printed, fit-tested (gate G4), wired or powered (gate G6) yet. The printed body is plain: the text on the sheets is documentation only.

## Rebuild

```bash
python -m pip install -r cad/requirements.txt -r cad/requirements-blueprint.txt
bash scripts/rebuild_all.sh        # step 8 writes docs/img/blueprint/
# or only the drawings:
python tools/make_blueprint.py
```
