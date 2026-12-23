"""
Module fit play: how far each module can move inside the CLOSED shells before it touches plastic.

The interference checks in validate_arc22.py prove that nothing collides. They do not prove that
a module is held: a board could rattle 5 mm and still pass. This script measures the free travel of
each module's locating body in all six directions (binary search on the swept position, 0.02 mm
resolution, up to MAX_PLAY), against both shells closed together, and grades it against a fit
class per direction:

  edge   PCB edge against a stop, no foam. Snug band 0.15-0.50 mm per side as modelled (FDM inner
         walls print ~0.05-0.15 mm proud on a P1S; clone boards vary about +/-0.2 mm).
  foam   foam-lined jaw or pad. Graded on the gap left after foam, play - FOAM_T: from -0.25 mm
         (foam squeezed ~30 %) to +0.25 mm (foam just touching). Tighter would crush it; looser
         would rattle.
  clip   snap-clip hook over the board's back face: 0.05-0.35 mm (a hook that holds should be close).
  held   held by something that is not plastic (adhesive tape, panel nut, wires): reported only.

Writes docs/validation/fit_play.json and .md. Imported by validate_arc22.py for the recorded checks.
"""
from __future__ import annotations

import json
import pathlib
import sys
import time

import cadquery as cq

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import arc22_geometry as G  # noqa: E402  (legacy module name kept on purpose)
import arc22_params as P  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent
BUILD = ROOT / "build"
OUT = ROOT.parent / "docs" / "validation"
MAX_PLAY = 6.0
RES = 0.02
TOUCH = 0.02  # mm³ of overlap, above the overlap at rest, that counts as contact
STEP = 0.25  # coarse step: thinner than nothing printed (jaws and ribs are >= 1.2 mm), so a jaw is never jumped

EDGE_BAND = (0.15, 0.50)
FOAM_BAND = (-0.25, 0.25)
CLIP_BAND = (0.05, 0.35)

# module -> (locating parts, {direction: fit class}, how it is held, datasheet status)
SPEC: dict[str, tuple[list[str], dict[str, str], str]] = {
    "display": (["pcb", "glass", "back_parts"],
                {"-X": "edge", "+X": "edge", "-Y": "edge", "+Y": "edge", "-Z": "foam", "+Z": "foam"},
                "four corner slots from the top wall, foam on both jaws"),
    "camera": (["pcb", "holder", "lens", "back_parts"],
               {"-X": "foam", "+X": "foam", "-Y": "edge", "+Y": "edge", "-Z": "edge", "+Z": "edge"},
               "four corner slots behind the lens dish, foam on the jaws"),
    "esp32": (["pcb", "top_parts", "top_parts_mid", "usb"],
              {"-X": "edge", "+X": "edge", "-Y": "foam", "+Y": "clip", "-Z": "edge", "+Z": "edge"},
              "foam pads at the antenna end, four snap clips, end stops"),
    "breadboard": (["board"],
                   {"-X": "edge", "+X": "edge", "-Y": "held", "+Y": "held", "-Z": "edge", "+Z": "edge"},
                   "adhesive back on a flat pad, ledge, end stops and two top tabs"),
    "battery": (["pack"],
                {"-X": "foam", "+X": "foam", "-Y": "foam", "+Y": "foam", "-Z": "foam", "+Z": "foam"},
                "three foam-lined ribs and a floor ledge in the handle"),
    "charger": (["pcb", "parts_top", "parts_bottom", "usb_c"],
                {"-X": "edge", "+X": "edge", "-Y": "edge", "+Y": "edge", "-Z": "foam", "+Z": "edge"},
                "two foam-lined edge slots at the front end, USB-C through the back of the arc; "
                "two fingers from the back skin stop it lifting"),
    "button": (["body", "cap"],
               {"-X": "edge", "+X": "edge", "-Y": "held", "+Y": "held", "-Z": "edge", "+Z": "edge"},
               "panel nut clamps it to the head wall; hole sets the radial play"),
    "scan_button": (["body", "cap", "bezel"],
                    {"-X": "edge", "+X": "edge", "-Y": "held", "+Y": "held", "-Z": "edge", "+Z": "edge"},
                    "panel nut clamps it to the handle wall; bezel in a flat seat; hole sets the radial play"),
    "speaker": (["cone"],
                {"-X": "edge", "+X": "edge", "-Y": "held", "+Y": "held", "-Z": "edge", "+Z": "edge"},
                "ring on the right head wall; adhesive foam gasket against the grille"),
    "amp": (["pcb"],
            {"-X": "edge", "+X": "edge", "-Y": "held", "+Y": "held", "-Z": "edge", "+Z": "edge"},
            "four corner brackets; 2 mm double-sided foam pad on the right head wall"),
}
DIRS = {"-X": (-1, 0, 0), "+X": (1, 0, 0), "-Y": (0, -1, 0), "+Y": (0, 1, 0), "-Z": (0, 0, -1), "+Z": (0, 0, 1)}


def _load(name: str) -> cq.Shape:
    return cq.Shape.importBrep(str(BUILD / f"{name}.brep"))


def _ov(body: cq.Shape, plastic: cq.Shape, v, d: float) -> float:
    return G.inter_vol(body.translate(cq.Vector(v[0] * d, v[1] * d, v[2] * d)), plastic)


def play(body: cq.Shape, plastic: cq.Shape, v) -> float | None:
    """Free travel along v before contact (None = more than MAX_PLAY). Faces that merely touch at
    rest (tessellation noise) are the baseline; contact is new overlap above it."""
    rest = _ov(body, plastic, v, 0.0)
    _touch = lambda b, pl, vv, d: _ov(b, pl, vv, d) > rest + TOUCH  # noqa: E731
    lo, hi, d = 0.0, None, STEP
    while d <= MAX_PLAY + 1e-9:
        if _touch(body, plastic, v, d):
            hi = d
            break
        lo, d = d, d + STEP
    if hi is None:
        return None
    while hi - lo > RES:
        mid = (lo + hi) / 2
        if _touch(body, plastic, v, mid):
            hi = mid
        else:
            lo = mid
    return round(lo, 2)


def grade(cls: str, d: float | None, foam: float) -> tuple[str, float | None]:
    """(verdict, graded value). verdict: SNUG, TIGHT, LOOSE, FREE (nothing within MAX_PLAY), INFO."""
    if cls == "held":
        return "INFO", d
    if d is None:
        return "FREE", None
    if cls == "foam":
        g = round(d - foam, 2)
        lo, hi = FOAM_BAND
    else:
        g = d
        lo, hi = CLIP_BAND if cls == "clip" else EDGE_BAND
    return ("TIGHT" if g < lo else "LOOSE" if g > hi else "SNUG"), g


def measure(p=None) -> dict:
    p = p or P.load()
    both = _load("LEFT").fuse(_load("RIGHT"))
    out = {}
    for mod, (parts, dirs, held) in SPEC.items():
        body = G.fuse([_load(f"mod_{mod}__hard__{k}") for k in parts])
        bb = body.BoundingBox()
        m = MAX_PLAY + 2
        crop = both.intersect(G.box(bb.xmin - m, bb.xmax + m, bb.ymin - m, bb.ymax + m, bb.zmin - m, bb.zmax + m))
        rows = {}
        for dn, cls in dirs.items():
            d = play(body, crop, DIRS[dn])
            verdict, g = grade(cls, d, p.FOAM_T)
            rows[dn] = dict(fit=cls, play=d, graded=g, verdict=verdict)
        axes = {}
        for ax in "XYZ":
            a, b = rows[f"-{ax}"]["play"], rows[f"+{ax}"]["play"]
            axes[ax] = None if a is None or b is None else round(a + b, 2)
        out[mod] = dict(held=held, dirs=rows, axis_total=axes)
    return out


def write(res: dict, p) -> None:
    OUT.mkdir(exist_ok=True)
    (OUT / "fit_play.json").write_text(json.dumps(dict(foam_t=p.FOAM_T, edge_band=EDGE_BAND,
                                                       foam_band=FOAM_BAND, modules=res), indent=2))
    md = ["# Module fit play (auto-generated by `cad/fit_play.py`)", "",
          "Free travel of each module inside the **closed** shells before it touches plastic, measured "
          f"on the CAD in six directions ({RES} mm steps). Modelled foam is {p.FOAM_T} mm. "
          f"Snug band: edge stops {EDGE_BAND[0]}-{EDGE_BAND[1]} mm per side; foam jaws "
          f"{FOAM_BAND[0]:+} to {FOAM_BAND[1]:+} mm left after the foam (negative = foam squeezed).",
          "", "This is a CAD measurement on nominal dimensions. Values still marked VERIFY in "
          "`cad/arc22_params.py` move these numbers; the G4 fit samples and your calipers decide.", "",
          "| Module | Held by | Dir | Fit | Play to plastic | After foam | Verdict |", "|---|---|---|---|---|---|---|"]
    for mod, r in res.items():
        first = True
        for dn, row in r["dirs"].items():
            pl = "> %.0f mm" % MAX_PLAY if row["play"] is None else f"{row['play']:.2f} mm"
            af = f"{row['graded']:+.2f} mm" if row["fit"] == "foam" and row["graded"] is not None else ""
            md.append(f"| {mod if first else ''} | {r['held'] if first else ''} | {dn} | {row['fit']} | {pl} | {af} | {row['verdict']} |")
            first = False
    (OUT / "fit_play.md").write_text("\n".join(md) + "\n")


if __name__ == "__main__":
    t0 = time.time()
    p = P.load()
    res = measure(p)
    write(res, p)
    for mod, r in res.items():
        print(mod, {k: (v["play"], v["verdict"]) for k, v in r["dirs"].items()}, r["axis_total"])
    print(f"{time.time() - t0:.0f} s")
