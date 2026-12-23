#!/usr/bin/env python3
"""
fit_samples_arc22.py — step 4 of the rebuild order.

Print these FIRST, at 100 % scale, before committing a long two-colour print.
They are test pieces, never installed in the scanner.

  01_SCREEN_DECK        top of the head: touch window + the four display corner slots
  02_CAMERA_NOSE        the nose: lens aperture + dish + nose plate + camera corner slots
  03_WALL_ESP32_BREADBOARD_GAUGE
                        left-wall plate with the ESP32 (standing on end) pads/clips/stops and the
                        breadboard pad/ledge/tabs, plus an open 46 mm frame outlining
                        the reserved plugged-wire volume

Samples 01 and 02 are cut straight out of the real shells, so they carry exactly
the geometry that will be printed. Sample 03 checks the WIRED boards: plug in
every jumper you will use and confirm the bundles bend inside the frame.
Output: cad/out/fit_samples/*.stl and *.step (flat on the bed, +Z up).
"""
from __future__ import annotations

import pathlib
import sys

import cadquery as cq
import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import arc22_geometry as G  # noqa: E402
import arc22_params as P  # noqa: E402
from export_arc22 import mesh, write_stl  # noqa: E402

BUILD = HERE / "build"
OUT = HERE / "out" / "fit_samples"


def load(name):
    return cq.Shape.importBrep(str(BUILD / f"{name}.brep"))


def to_bed(shape, rot_axis=None, angle=0.0):
    s = shape
    if rot_axis is not None:
        s = s.rotate(cq.Vector(0, 0, 0), cq.Vector(*rot_axis), angle)
    b = s.BoundingBox()
    return s.translate(cq.Vector(-b.xmin, -b.ymin, -b.zmin))


def save(shape, name):
    OUT.mkdir(parents=True, exist_ok=True)
    cq.exporters.export(cq.Workplane().add(shape), str(OUT / f"{name}.step"))
    v, f = mesh(shape, 0.03, 0.15)
    write_stl(OUT / f"{name}.stl", v, f)
    b = shape.BoundingBox()
    print(f"  {name}: {b.xlen:.1f} × {b.ylen:.1f} × {b.zlen:.1f} mm, {len(shape.Solids())} solid(s)")


def main() -> int:
    p = P.load()
    both = load("LEFT").fuse(load("RIGHT"))
    g = p.FOAM_T + p.SLOT_EXTRA / 2

    # 01 — screen deck: the top of the head down to just below the lower display jaws
    z_cut = p.DISP_PCB_BOT_Z - g - p.JAW_T - 1.0
    x0, x1 = p.DISP_X0 - 8.0, p.DISP_X1 + 8.0
    s1 = both.intersect(G.box(x0, x1, -G.BIG, G.BIG, z_cut, G.BIG))
    s1 = to_bed(s1, (1, 0, 0), 180)  # deck face down, slots up
    b = s1.BoundingBox()
    save(s1, f"01_SCREEN_DECK_{b.xlen:.0f}x{b.ylen:.0f}")

    # 02 — camera nose: around the lens axis, cut behind the back jaws
    x_cut = p.CAM_PCB_BACK_X - g - p.JAW_T - 2.0
    s2 = both.intersect(G.box(x_cut, G.BIG, -G.BIG, G.BIG, p.CAM_AXIS_Z - 26, p.CAM_AXIS_Z + 26))
    s2 = to_bed(s2, (0, 1, 0), -90)  # flat cut face down, nose up
    b = s2.BoundingBox()
    save(s2, f"02_CAMERA_NOSE_{b.xlen:.0f}x{b.ylen:.0f}")

    # 03 — ESP32 + breadboard wired wall gauge: plate + supports + 46 mm open frame
    wall_in = -p.INNER_SIDE_Y
    x0 = min(p.ESP_X0, p.BB_X0) - 6.0
    x1 = max(p.ESP_X1, p.BB_X1) + 6.0
    z0 = p.ESP_Z0 - 4.0
    z1 = max(p.ESP_Z1, p.BB_Z1) + 3.0  # stays below the display corner slots
    plate = G.box(x0, x1, wall_in - p.WALL, wall_in, z0, z1)
    sup = load("_features").intersect(G.box(x0, x1, wall_in - 0.5, 0, z0, z1))
    top = wall_in + 46.0
    posts = [G.box(x, x + sx * 4, wall_in - 0.1, top, z, z + sz * 4)
             for x, sx in ((x0, 1), (x1, -1)) for z, sz in ((z0, 1), (z1, -1))]
    rails = [G.box(x0, x1, top - 2.4, top, z0, z0 + 2.4), G.box(x0, x1, top - 2.4, top, z1 - 2.4, z1),
             G.box(x0, x0 + 2.4, top - 2.4, top, z0, z1), G.box(x1 - 2.4, x1, top - 2.4, top, z0, z1)]
    gauge = G.fuse([plate, sup] + posts + rails)
    # the frame must stay out of the reserved wire fields, the USB corridor and the jumpers
    keep_out = G.fuse([load(f"mod_esp32__field__{k}") for k in
                       ("wires_near_lo", "wires_near_hi", "wires_bend", "prog_usb")]
                      + [load("mod_breadboard__field__jumper_bend"), load("mod_breadboard__hard__jumpers")])
    clash = G.inter_vol(gauge, keep_out)
    print(f"  gauge frame ∩ reserved ESP32/breadboard space: {clash:.2f} mm³ (must be 0)")
    try:
        label = (cq.Workplane("XZ", origin=(0, wall_in - p.WALL, 0)).center(x0 + 20, z0 + 6)
                 .text("ARC22 03", 5, -0.6, kind="bold").val())
        gauge = gauge.cut(label)
    except Exception:
        pass
    gauge = to_bed(gauge, (1, 0, 0), 90)  # plate (-Y) down
    b = gauge.BoundingBox()
    save(gauge, f"03_WALL_ESP32_BREADBOARD_{b.xlen:.0f}x{b.ylen:.0f}x46_GAUGE")
    _ = np
    return 0 if clash <= 0.5 else 1


if __name__ == "__main__":
    raise SystemExit(main())
