#!/usr/bin/env bash
# Regenerate every CAD output, check, fit sample and render — in the required order.
# Usage: bash scripts/rebuild_all.sh        (run from the repository root)
set -euo pipefail
cd "$(dirname "$0")/.."
python3 cad/build_arc22.py        # 1. shells, material regions, modules, routes  -> cad/build/
python3 cad/validate_arc22.py     # 2. recorded CAD checks                        -> docs/validation/
python3 cad/export_arc22.py       # 3. STEP / OBJ+MTL / STL / 3MF / reference CAD -> cad/out/, cad/reference_cad/
python3 cad/fit_samples_arc22.py  # 4. print-first fit samples                    -> cad/out/fit_samples/
if "${ARC_BLENDER_PYTHON:-python3}" -c "import bpy" 2>/dev/null; then   # 5. Cycles renders (optional, slow)  -> docs/img/, docs/media/
  python3 cad/render_arc22.py --no-turntable
else
  echo "skip renders: see cad/requirements-render.txt (set ARC_BLENDER_PYTHON) to enable them"
fi
python3 tools/build_web_data.py   # 6. ARC Field Scanner Studio data + web meshes            -> docs/app/models, docs/app/data
python3 tools/build_mfg.py         # 7. BOM, pin-by-pin tables, harness + wiring drawings -> docs/, hardware/harness/
if python3 -c "import shapely" 2>/dev/null; then  # 8. blueprint drawing set (dimensions + schematic) -> docs/img/blueprint/
  python3 tools/make_blueprint.py
else
  echo "skip blueprint: pip install -r cad/requirements-blueprint.txt to enable it"
fi
python3 tools/copy_app_drawings.py # 8b. schematic, sheets and renders into the Studio app -> docs/app/drawings/
python3 tools/power_sim.py         # 9. power simulation (estimates)                 -> docs/validation/power_sim.md
echo "All outputs regenerated. Read docs/validation/cad_checks.md before printing anything."
