#!/usr/bin/env python3
"""copy_app_drawings.py — copy the generated drawings and renders into the Studio app (docs/app/drawings/).

The app (web, and the Windows/Linux/macOS desktop builds made from docs/app) must work offline, so it
carries its own copies. Sources are generated: tools/make_blueprint.py (sheets) and cad/render_arc22.py
(renders). Never edit the copies; rerun scripts/rebuild_all.sh. Writes drawings/index.json for the app.
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import shutil

ROOT = pathlib.Path(__file__).resolve().parent.parent
IMG = ROOT / "docs" / "img"
OUT = ROOT / "docs" / "app" / "drawings"

ITEMS = [  # (source, file name in the app, title, what it shows)
    ("blueprint/blueprint_3_electrical.svg", "schematic.svg", "Circuit schematic",
     "Battery, charger and 5 V boost, power button, ESP32-S3 header J1 to the breadboard hub, display and camera; "
     "header J3 to the hold-to-scan button and the I2S amplifier and speaker. Generated from the wiring tables."),
    ("web/arc22_hero.jpg", "render_assembled.jpg", "The whole scanner, assembled",
     "Cycles render of the exported CAD model in its two print colours."),
    ("web/arc22_exploded.jpg", "render_exploded.jpg", "Exploded",
     "Left shell, every module, right shell."),
    ("web/arc22_cutaway_labeled.jpg", "render_cutaway.jpg", "Inside, labelled",
     "The left shell opened, every module and the planned cable routes."),
    ("blueprint/blueprint_1_general_arrangement.svg", "sheet_general_arrangement.svg", "General arrangement",
     "Plan, elevation, nose view and interior, with dimensions."),
    ("blueprint/blueprint_2_exploded.svg", "sheet_exploded.svg", "Exploded sheet and parts list",
     "Exploded isometric, numbered parts list and module schedule."),
]


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    index, missing = [], []
    for src, name, title, note in ITEMS:
        s = IMG / src
        if not s.exists():
            missing.append(src)
            continue
        shutil.copyfile(s, OUT / name)
        index.append({"file": name, "title": title, "note": note,
                      "sha256": hashlib.sha256(s.read_bytes()).hexdigest()[:16]})
    (OUT / "index.json").write_text(json.dumps(index, indent=1))
    print(f"app drawings: {len(index)} copied to docs/app/drawings" + (f", missing {missing}" if missing else ""))
    return 1 if missing else 0


if __name__ == "__main__":
    raise SystemExit(main())
