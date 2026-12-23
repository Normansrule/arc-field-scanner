#!/usr/bin/env python3
"""
render_arc22.py — step 5 of the rebuild order (optional: needs Blender's `bpy` module).

Turns cad/build into the documentation images and the turntable, with Cycles:

  docs/img/arc22_hero.jpg          studio hero 3/4: cool key, cyan rim, shallow depth of field   (4K)
  docs/img/arc22_underwater.jpg    underwater hero: blue fog, god rays, marine snow, scan beam    (4K)
  docs/img/arc22_screen.jpg        the deck with the screen lit, showing the scan UI              (4K)
  docs/img/arc22_side.jpg          side profile (the closed loop)                                 (4K)
  docs/img/arc22_right.jpg         right side: plain panels, screw wells
  docs/img/arc22_rear.jpg          rear three-quarter: the glowing arc band
  docs/img/arc22_exploded.jpg      LEFT shell | modules | RIGHT shell, screws on their axes       (4K)
  docs/img/arc22_cutaway.jpg       inside the LEFT shell: every module + cable routes             (4K)
  docs/img/arc22_cutaway_labeled.png  the cutaway with callouts
  docs/img/arc22_breadboard.jpg    close-up of the wiring hub and ESP32 on the left wall
  docs/img/arc22_plates.jpg        both shells on the P1S bed, seam face down
  docs/img/arc22_samples.jpg       the three print-first fit samples
  docs/media/arc22_turntable.mp4   1080p turntable loop;  docs/img/arc22_turntable.gif (small preview)
  docs/img/web/*.jpg               1600 px copies for the README and the site

Usage:  python cad/render_arc22.py                 everything (long: hours on a laptop CPU)
        python cad/render_arc22.py --quick          small, fast previews of every still
        python cad/render_arc22.py --only hero,side --no-turntable
Renders are regenerated from cad/build; they are never the source of truth.
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import shutil
import subprocess
import sys

import cadquery as cq
from PIL import Image, ImageDraw, ImageFont

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import arc22_geometry as G  # noqa: E402
import arc22_params as P  # noqa: E402
from export_arc22 import mesh, write_stl  # noqa: E402
from scan_ui import frame as scan_frame  # noqa: E402

BUILD = HERE / "build"
RDIR = HERE / "out" / "render"
IMG = ROOT / "docs" / "img"
MEDIA = ROOT / "docs" / "media"
STILLS = {  # job: (width, height, samples) at full quality; OpenImageDenoise cleans up the rest
    "hero": (3840, 2160, 48), "underwater": (3840, 2160, 64), "screen": (3840, 2160, 32),
    "side": (3840, 2160, 32), "exploded": (3840, 2160, 32), "cutaway": (3840, 2160, 32),
    "right": (2400, 1600, 32), "rear": (2400, 1600, 32), "breadboard": (2400, 1600, 32),
    "plates": (2400, 1600, 24), "samples": (2400, 1600, 24),
}
TURN = dict(frames=96, w=1920, h=1080, samples=12, fps=24)
MOD_GROUPS = {  # render mesh -> (module, hard parts)
    "display": ("display", ("pcb", "back_parts", "header", "plugs")),
    "display_glass": ("display", ("glass",)),
    "camera": ("camera", ("pcb", "holder", "back_parts", "header", "plugs")),
    "camera_lens": ("camera", ("lens",)),
    "esp32": ("esp32", None), "breadboard": ("breadboard", ("board",)),
    "battery": ("battery", None), "charger": ("charger", None), "button": ("button", None),
    "scan_button": ("scan_button", None), "speaker": ("speaker", None), "amp": ("amp", None),
}


def load(name):
    return cq.Shape.importBrep(str(BUILD / f"{name}.brep"))


def prepare(p) -> dict:
    """render meshes (assembly coordinates, mm) + scene.json"""
    RDIR.mkdir(parents=True, exist_ok=True)
    for old in RDIR.glob("*.stl"):
        old.unlink()
    man = json.loads((BUILD / "manifest.json").read_text())
    for side in ("LEFT", "RIGHT"):
        for col in man["regions"]:
            v, f = mesh(load(f"{side}_{col}"), 0.04, 0.15)
            write_stl(RDIR / f"{side}_{col}.stl", v, f)
    mods = G.modules(p)
    for name, (mod, parts) in MOD_GROUPS.items():
        m = mods[mod]
        shapes = [s for k, s in m.hard.items() if parts is None or k in parts]
        v, f = mesh(G.fuse(shapes), 0.05, 0.2)
        write_stl(RDIR / f"mod_{name}.stl", v, f)
    # plugged male jumpers on the breadboard: individual Dupont housings, coloured like real wires
    import random
    rnd = random.Random(7)
    cols = ("red", "black", "yellow", "green", "blue", "white", "orange", "purple")
    by_col = {c: [] for c in cols}
    y0 = p.BB_FACE_Y
    for row_z in (p.BB_Z0 + 6.5, p.BB_Z0 + 9.04, p.BB_Z1 - 9.04, p.BB_Z1 - 6.5):
        for i in range(17):
            if rnd.random() < 0.45:
                x = p.BB_X0 + 3.2 + i * 2.54
                by_col[rnd.choice(cols)].append(G.box(x - 1.2, x + 1.2, y0, y0 + p.JUMPER_MALE_L, row_z - 1.2, row_z + 1.2))
    for c, lst in by_col.items():
        if lst:
            v, f = mesh(G.fuse(lst), 0.05, 0.3)
            write_stl(RDIR / f"mod_jumper_{c}.stl", v, f)
    for k in man["routes"]:
        v, f = mesh(load(f"route_{k}"), 0.1, 0.3)
        write_stl(RDIR / f"route_{k}.stl", v, f)
    scan_frame(0.64, str(RDIR / "scan_ui.png"))
    wx, wy, wl, ww = G.window_rect(p)
    tr = json.loads((HERE / "out" / "print" / "PRINT_TRANSFORMS.json").read_text())["transforms"]
    scene = dict(
        window=dict(x=wx, y=wy, l=wl, w=ww, z=p.DISP_GLASS_TOP_Z),
        lens=[p.APEX_X - p.LENS_RECESS, p.CAM_OPT_OFF_Y, p.CAM_AXIS_Z],
        screws=[dict(name=n, x=x, z=z) for n, x, z in p.screws],
        explode={"LEFT": -70.0, "modules": 0.0, "RIGHT": 95.0},
        print_transforms=tr,
        turntable_frames=TURN["frames"],
        callouts={
            "display": (132, -12, 231), "camera": (210, 0, 190), "lens": (226, 0, p.CAM_AXIS_Z),
            "esp32": (p.ESP_XC, p.ESP_BACK_FACE_Y, 205), "breadboard": (150, p.BB_FACE_Y, 196),
            "button": (p.BTN_X, -p.INNER_SIDE_Y + 10, p.BTN_Z), "espusb": (p.ESP_XC, -40, 150),
            "scan_button": (p.SBTN_X, -p.GRIP_W / 2, p.SBTN_Z), "speaker": (p.SPK_X, p.INNER_SIDE_Y, p.SPK_Z),
            "amp": ((p.AMP_X0 + p.AMP_X1) / 2, p.INNER_SIDE_Y - 4, (p.AMP_Z0 + p.AMP_Z1) / 2),
            "battery": (p.BAT_CX, 0, p.BAT_CZ), "charger": (p.CHG_X0 + 8, 0, p.CHG_Z0 + 6),
            "usbc": (p.CHG_X0 - 6, -6, p.CHG_Z0 + 3.25), "trunk": (22, 15, 135), "boss": (206, 0, 160),
            "lip": (60, 0, 236),
        },
    )
    (RDIR / "scene.json").write_text(json.dumps(scene, indent=1))
    return scene


def blender(job, prefix, w, h, samples, extra=()):
    cmd = [os.environ.get("ARC_BLENDER_PYTHON", sys.executable), str(HERE / "render_blender.py"), job, str(prefix), str(w), str(h), str(samples), *map(str, extra)]
    print("  $", " ".join(cmd[1:]), flush=True)
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stdout[-2000:], r.stderr[-3000:])
        raise SystemExit(f"blender job {job} failed")


LABELS = {  # callout text; the side is chosen from where the point lands
    "display": "4\" touchscreen, glass up", "camera": "OV2640 camera", "lens": "lens in the nose dish",
    "esp32": "ESP32-S3, standing on end", "breadboard": "breadboard wiring hub", "button": "power button", "scan_button": "hold-to-scan button", "speaker": "speaker behind grille",
    "amp": "I2S audio amplifier",
    "espusb": "USB-C programming port", "battery": "battery: 2 × 18650 (4400 mAh)",
    "charger": "charger + 5 V boost", "usbc": "USB-C charging port", "trunk": "5 V / GND trunk",
    "boss": "M2 screw post (9)", "lip": "seam groove (lip on RIGHT)",
}


def font(sz, bold=True):
    base = "/usr/share/fonts/truetype/dejavu/"
    return ImageFont.truetype(base + ("DejaVuSansCondensed-Bold.ttf" if bold else "DejaVuSansCondensed.ttf"), sz)


def label_cutaway(src, pts_json, out):
    img = Image.open(src).convert("RGB")
    W, H = img.size
    pts = json.loads(pathlib.Path(pts_json).read_text())
    d = ImageDraw.Draw(img)
    fs = max(18, W // 85)
    f = font(fs)
    ink, cy = (23, 48, 61), (63, 208, 255)
    xs = sorted(v[0] for v in pts.values())
    cx = xs[len(xs) // 2]  # split the labels around the device, not the frame
    left = sorted([(k, v) for k, v in pts.items() if v[0] < cx], key=lambda kv: kv[1][1])
    right = sorted([(k, v) for k, v in pts.items() if v[0] >= cx], key=lambda kv: kv[1][1])
    for group, lx in ((left, W * 0.035), (right, W * 0.965)):
        n = len(group)
        for i, (k, (x, y)) in enumerate(group):
            ly = H * (0.12 + 0.76 * (i + 0.5) / max(n, 1))
            txt = LABELS.get(k, k)
            tw = d.textlength(txt, font=f) + fs
            bx0 = lx if lx < cx else lx - tw
            ex = bx0 + tw if lx < cx else bx0
            d.line([(x, y), (ex, ly)], fill=ink, width=max(2, fs // 10))
            r = fs // 3
            d.ellipse([x - r, y - r, x + r, y + r], fill=cy, outline=ink, width=max(2, fs // 12))
            d.rounded_rectangle([bx0, ly - fs * 0.85, bx0 + tw, ly + fs * 0.85], fs // 3, fill=(255, 255, 255),
                                outline=ink, width=2)
            d.text((bx0 + fs / 2, ly), txt, font=f, fill=ink, anchor="lm")
    img.save(out)


def publish(png, name, keep_4k=True):
    """docs copies: full size JPEG + a 1600 px web JPEG"""
    im = Image.open(png).convert("RGB")
    IMG.mkdir(parents=True, exist_ok=True)
    (IMG / "web").mkdir(exist_ok=True)
    if keep_4k:
        im.save(IMG / f"{name}.jpg", quality=90, optimize=True, progressive=True)
    w = 1600
    im.resize((w, round(im.height * w / im.width)), Image.LANCZOS).save(IMG / "web" / f"{name}.jpg", quality=86,
                                                                        optimize=True, progressive=True)


def turntable(quick):
    tdir = RDIR / "turntable"
    tdir.mkdir(exist_ok=True)
    n = TURN["frames"] if not quick else 24
    w, h, s = (TURN["w"], TURN["h"], TURN["samples"]) if not quick else (640, 360, 8)
    todo = [i for i in range(n) if not (tdir / f"t_{i:04d}.png").exists()]
    step = 10
    for a in range(0, len(todo), step):  # resumable in chunks
        chunk = todo[a:a + step]
        blender("turntable", tdir / "t", w, h, s, (chunk[0], chunk[-1] + 1))
    MEDIA.mkdir(parents=True, exist_ok=True)
    ff = shutil.which("ffmpeg")
    if not ff:
        print("  ffmpeg not found: frames left in", tdir)
        return
    subprocess.run([ff, "-y", "-loglevel", "error", "-framerate", str(TURN["fps"]), "-i", str(tdir / "t_%04d.png"),
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", "-movflags", "+faststart",
                    str(MEDIA / "arc22_turntable.mp4")], check=True)
    subprocess.run([ff, "-y", "-loglevel", "error", "-framerate", str(TURN["fps"]), "-i", str(tdir / "t_%04d.png"),
                    "-vf", "fps=12,scale=560:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=96[p];[b][p]paletteuse",
                    str(IMG / "arc22_turntable.gif")], check=True)
    print("  turntable ->", MEDIA / "arc22_turntable.mp4")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true", help="small fast previews")
    ap.add_argument("--only", default="", help="comma list of jobs")
    ap.add_argument("--no-turntable", action="store_true")
    ap.add_argument("--no-prepare", action="store_true", help="reuse cad/out/render meshes")
    a = ap.parse_args()
    p = P.load()
    if not a.no_prepare:
        print("• render meshes")
        prepare(p)
    jobs = [j for j in STILLS if not a.only or j in a.only.split(",")]
    for job in jobs:
        w, h, s = STILLS[job]
        if a.quick:
            w, h, s = w // 4, h // 4, max(8, s // 6)
        print(f"• {job} {w}×{h} @ {s} samples")
        prefix = RDIR / "r"
        blender(job, prefix, w, h, s)
        publish(RDIR / f"r_{job}.png", f"arc22_{job}", keep_4k=not a.quick)
        if job == "cutaway":
            label_cutaway(RDIR / "r_cutaway.png", RDIR / "r_cutaway.json", IMG / "arc22_cutaway_labeled.png")
            publish(IMG / "arc22_cutaway_labeled.png", "arc22_cutaway_labeled", keep_4k=False)
    if not a.no_turntable and (not a.only or "turntable" in a.only.split(",")):
        print("• turntable")
        turntable(a.quick)
    print("done →", IMG)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
