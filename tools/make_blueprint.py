#!/usr/bin/env python3
"""
make_blueprint.py — blueprint-style drawing set of the ARC Field Scanner Mk IV "Loop".

Every number on these sheets comes from the sources, never typed by hand:

  cad/arc22_params.py        dimensions (MEASURED + DESIGN, with my_units.toml overrides)
  cad/out/gltf/ARC22.glb     outlines and edges of the shells and modules (read only, never edited)
  hardware/connectors.yml    header pin order of every module
  hardware/connections.csv   every wire (nets, breadboard strips, pull-ups, optional wires)

Before drawing, it checks that the glb matches the parameters (stale meshes fail the run) and runs the
same wiring rules as tools/build_mfg.py (no 5 V, battery current or module ground on the breadboard).

Writes docs/img/blueprint/:
  blueprint_1_general_arrangement.svg/.png   plan, elevation, nose view, interior arrangement
  blueprint_2_exploded.svg/.png              exploded isometric, parts list, module schedule
  blueprint_3_electrical.svg/.png            power path + signal schematic

Run:  python tools/make_blueprint.py          (pip install -r cad/requirements-blueprint.txt)
"""
from __future__ import annotations

import datetime
import hashlib
import math
import pathlib
import sys
from html import escape

import numpy as np
import shapely
import trimesh
from shapely.geometry import MultiPolygon, Polygon

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "cad"))
sys.path.insert(0, str(ROOT / "tools"))
import arc22_params  # noqa: E402  (legacy module name, kept until a separate re-validated rename)
import build_mfg  # noqa: E402

GLB = ROOT / "cad" / "out" / "gltf" / "ARC22.glb"
OUT = ROOT / "docs" / "img" / "blueprint"

# --- look -------------------------------------------------------------------------------------------
# Paper colours, chosen to read on a phone as well as on paper: near-black ink on white, one vivid
# blue for the power path and highlights, a dark amber for unconfirmed values. Every text colour has
# at least 4.5:1 contrast on the paper (WCAG AA). Documentation colours only: prints stay two-colour.
BG = "#FFFFFF"        # paper
INK = "#16191D"       # linework and text (17:1 on white)
CYAN = "#0A58CA"      # power path, highlights (6.2:1 on white); name kept from the old blue sheets
AMBER = "#A34A00"     # UNCONFIRMED values (6.0:1 on white)
MIN_TEXT_OP = 0.78    # faint secondary text stays readable (about 7:1 on white)
FONT = "'DejaVu Sans Mono','Consolas','Menlo',monospace"
W, H = 594.0, 420.0   # A2 landscape, sheet units = mm
MARGIN = 10.0

# Sizes nobody has published or that sources disagree on: shown in amber until measured.
UNCONFIRMED = {
    "ESP_W": "published 25.4–28; a board ≥ 26.1 will not fit — measure first",
    "CHG_L": "no published drawing for Adafruit #6106",
    "CHG_W": "no published drawing for Adafruit #6106",
    "CHG_H": "no published drawing for Adafruit #6106",
}


# =====================================================================================================
# SVG helpers
# =====================================================================================================
class Sheet:
    def __init__(self, title: str, number: int, total: int):
        self.title, self.number, self.total = title, number, total
        self.body: list[str] = []
        self.defs: list[str] = []

    def add(self, s: str) -> None:
        self.body.append(s)

    def line(self, x1, y1, x2, y2, w=0.25, c=INK, dash=None, op=1.0):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        o = f' stroke-opacity="{op}"' if op < 1 else ""
        self.add(f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" stroke="{c}" '
                 f'stroke-width="{w}"{d}{o} stroke-linecap="round"/>')

    def poly(self, pts, w=0.25, c=INK, fill="none", dash=None, closed=False, op=1.0):
        if len(pts) < 2:
            return
        p = " ".join(f"{x:.2f},{y:.2f}" for x, y in pts)
        tag = "polygon" if closed else "polyline"
        d = f' stroke-dasharray="{dash}"' if dash else ""
        o = f' stroke-opacity="{op}"' if op < 1 else ""
        self.add(f'<{tag} points="{p}" fill="{fill}" stroke="{c}" stroke-width="{w}"{d}{o} '
                 f'stroke-linejoin="round" stroke-linecap="round"/>')

    def path(self, d, w=0.25, c=INK, fill="none", dash=None, extra=""):
        da = f' stroke-dasharray="{dash}"' if dash else ""
        self.add(f'<path d="{d}" fill="{fill}" stroke="{c}" stroke-width="{w}"{da} '
                 f'stroke-linejoin="round" stroke-linecap="round" {extra}/>')

    def rect(self, x, y, w_, h_, w=0.25, c=INK, fill="none", dash=None, rx=0):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.add(f'<rect x="{x:.2f}" y="{y:.2f}" width="{w_:.2f}" height="{h_:.2f}" rx="{rx}" fill="{fill}" '
                 f'stroke="{c}" stroke-width="{w}"{d}/>')

    def circle(self, x, y, r, w=0.25, c=INK, fill="none", dash=None):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.add(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r:.2f}" fill="{fill}" stroke="{c}" stroke-width="{w}"{d}/>')

    def text(self, x, y, s, size=2.5, c=INK, anchor="start", weight="normal", rot=0, spacing=0.0, op=1.0):
        r = f' transform="rotate({rot:.1f} {x:.2f} {y:.2f})"' if rot else ""
        ls = f' letter-spacing="{spacing}"' if spacing else ""
        op = max(op, MIN_TEXT_OP) if op < 1 else op
        size = round(size * 1.08, 2) if size < 2.0 else size  # small print up a step for phone reading
        o = f' fill-opacity="{op}"' if op < 1 else ""
        self.add(f'<text x="{x:.2f}" y="{y:.2f}" font-size="{size}" fill="{c}" text-anchor="{anchor}" '
                 f'font-weight="{weight}"{ls}{o}{r}>{escape(str(s))}</text>')

    def shape(self, geom, ox, oy, s, w=0.3, c=INK, fill="none", dash=None, op=1.0):
        """Draw a shapely (Multi)Polygon given in model units (u, v) at sheet origin ox, oy, scale s."""
        polys = geom.geoms if isinstance(geom, MultiPolygon) else [geom]
        for pg in polys:
            if pg.is_empty:
                continue
            d = ""
            for ring in [pg.exterior, *pg.interiors]:
                xy = np.asarray(ring.coords)
                d += "M" + " L".join(f"{ox + s * u:.2f},{oy - s * v:.2f}" for u, v in xy) + "Z "
            da = f' stroke-dasharray="{dash}"' if dash else ""
            o = f' stroke-opacity="{op}"' if op < 1 else ""
            self.add(f'<path d="{d}" fill="{fill}" fill-rule="evenodd" stroke="{c}" stroke-width="{w}"{da}{o} '
                     f'stroke-linejoin="round"/>')

    def segments(self, segs, ox, oy, s, w=0.15, c=INK, dash=None, op=1.0):
        if len(segs) == 0:
            return
        d = " ".join(f"M{ox + s * a[0]:.2f},{oy - s * a[1]:.2f} L{ox + s * b[0]:.2f},{oy - s * b[1]:.2f}"
                     for a, b in segs)
        da = f' stroke-dasharray="{dash}"' if dash else ""
        o = f' stroke-opacity="{op}"' if op < 1 else ""
        self.add(f'<path d="{d}" fill="none" stroke="{c}" stroke-width="{w}"{da}{o} stroke-linecap="round"/>')

    # --- drafting conventions --------------------------------------------------------------------------
    def arrow(self, x, y, dx, dy, c=INK, L=2.2, Wd=0.75):
        n = math.hypot(dx, dy) or 1.0
        ux, uy = dx / n, dy / n
        bx, by = x - ux * L, y - uy * L
        px, py = -uy * Wd / 2, ux * Wd / 2
        self.add(f'<polygon points="{x:.2f},{y:.2f} {bx + px:.2f},{by + py:.2f} {bx - px:.2f},{by - py:.2f}" '
                 f'fill="{c}"/>')

    def hdim(self, x1, y1, x2, y2, yl, label, c=INK, size=2.4):
        """Horizontal dimension between sheet points (x1,y1) and (x2,y2), dimension line at y = yl."""
        for x, y in ((x1, y1), (x2, y2)):
            sgn = 1 if yl > y else -1
            self.line(x, y + sgn * 1.0, x, yl + sgn * 1.5, 0.13, c)
        self.line(x1, yl, x2, yl, 0.15, c)
        self.arrow(x1, yl, x1 - x2, 0, c)
        self.arrow(x2, yl, x2 - x1, 0, c)
        self.text((x1 + x2) / 2, yl - 0.9, label, size, c, "middle")

    def vdim(self, x1, y1, x2, y2, xl, label, c=INK, size=2.4):
        for x, y in ((x1, y1), (x2, y2)):
            sgn = 1 if xl > x else -1
            self.line(x + sgn * 1.0, y, xl + sgn * 1.5, y, 0.13, c)
        self.line(xl, y1, xl, y2, 0.15, c)
        self.arrow(xl, y1, 0, y1 - y2, c)
        self.arrow(xl, y2, 0, y2 - y1, c)
        self.text(xl - 0.9, (y1 + y2) / 2, label, size, c, "middle", rot=-90)

    def leader(self, x1, y1, x2, y2, label, c=INK, size=2.3, anchor=None):
        self.circle(x1, y1, 0.45, 0, c, fill=c)
        self.line(x1, y1, x2, y2, 0.15, c)
        right = x2 >= x1 if anchor is None else anchor == "start"
        x3 = x2 + (6 if right else -6)
        self.line(x2, y2, x3, y2, 0.15, c)
        self.text(x3 + (0.8 if right else -0.8), y2 + 0.8, label, size, c, "start" if right else "end")

    def balloon(self, x, y, n, tx, ty, c=INK):
        self.line(x, y, tx, ty, 0.15, c)
        self.circle(tx, ty, 0.5, 0, c, fill=c)
        self.circle(x, y, 3.6, 0.3, c, fill=BG)
        self.text(x, y + 1.1, str(n), 3.0, c, "middle", "bold")

    def view_title(self, x, y, letter, name, scale):
        self.text(x, y, f"{letter}", 5.0, INK, "middle", "bold")
        self.line(x - 4, y + 1.6, x + 4, y + 1.6, 0.3)
        self.text(x, y + 5.4, name.upper(), 2.4, INK, "middle", spacing=0.4)
        self.text(x, y + 8.6, f"SCALE {scale}", 2.0, INK, "middle", op=0.7)

    # --- sheet furniture -------------------------------------------------------------------------------
    def furniture(self, meta: dict) -> None:
        # grid (fine 5 mm, major 25 mm) inside the frame
        g = []
        x = MARGIN
        while x <= W - MARGIN + 1e-6:
            major = abs((x - MARGIN) % 25) < 1e-6
            g.append(f'<line x1="{x:.1f}" y1="{MARGIN}" x2="{x:.1f}" y2="{H - MARGIN}" '
                     f'stroke="{INK}" stroke-opacity="{0.09 if major else 0.035}" stroke-width="0.15"/>')
            x += 5
        y = MARGIN
        while y <= H - MARGIN + 1e-6:
            major = abs((y - MARGIN) % 25) < 1e-6
            g.append(f'<line x1="{MARGIN}" y1="{y:.1f}" x2="{W - MARGIN}" y2="{y:.1f}" '
                     f'stroke="{INK}" stroke-opacity="{0.09 if major else 0.035}" stroke-width="0.15"/>')
            y += 5
        self.body.insert(0, "\n".join(g))
        # frame + zone markers
        self.rect(MARGIN, MARGIN, W - 2 * MARGIN, H - 2 * MARGIN, 0.6)
        self.rect(MARGIN - 4, MARGIN - 4, W - 2 * MARGIN + 8, H - 2 * MARGIN + 8, 0.2)
        cols, rows = 8, 6
        for i in range(cols):
            cx = MARGIN + (i + 0.5) * (W - 2 * MARGIN) / cols
            for yy in (MARGIN - 1.2, H - MARGIN + 3.3):
                self.text(cx, yy, str(i + 1), 2.2, INK, "middle", op=0.7)
            if i:
                bx = MARGIN + i * (W - 2 * MARGIN) / cols
                self.line(bx, MARGIN - 4, bx, MARGIN, 0.2)
                self.line(bx, H - MARGIN, bx, H - MARGIN + 4, 0.2)
        for j in range(rows):
            cy = MARGIN + (j + 0.5) * (H - 2 * MARGIN) / rows + 0.8
            for xx in (MARGIN - 2, W - MARGIN + 2):
                self.text(xx, cy, "ABCDEF"[j], 2.2, INK, "middle", op=0.7)
            if j:
                by = MARGIN + j * (H - 2 * MARGIN) / rows
                self.line(MARGIN - 4, by, MARGIN, by, 0.2)
                self.line(W - MARGIN, by, W - MARGIN + 4, by, 0.2)
        # title block (bottom right)
        tw, th = 196.0, 46.0
        x0, y0 = W - MARGIN - tw, H - MARGIN - th
        self.rect(x0, y0, tw, th, 0.5, fill=BG)
        self.line(x0, y0 + 14, x0 + tw, y0 + 14, 0.3)
        self.line(x0, y0 + 30, x0 + tw, y0 + 30, 0.3)
        self.line(x0 + 118, y0 + 14, x0 + 118, y0 + th, 0.3)
        self.line(x0 + 157, y0 + 14, x0 + 157, y0 + th, 0.3)
        self.text(x0 + 4, y0 + 7.0, "ARC FIELD SCANNER", 5.2, INK, weight="bold", spacing=0.8)
        self.text(x0 + 4, y0 + 11.6, 'MK IV "LOOP" · OPEN HARDWARE · HANDHELD OBJECT-RECOGNITION SCANNER', 2.2,
                  INK, op=0.8)
        self.text(x0 + tw - 4, y0 + 9.4, f"SHEET {self.number} / {self.total}", 3.2, INK, "end", "bold")
        self.text(x0 + 4, y0 + 20, "DRAWING", 1.8, INK, op=0.6)
        self.text(x0 + 4, y0 + 26.2, self.title.upper(), 3.6, INK, weight="bold", spacing=0.3)
        self.text(x0 + 122, y0 + 20, "SCALE", 1.8, INK, op=0.6)
        self.text(x0 + 122, y0 + 26.2, meta["scale"], 3.2, INK)
        self.text(x0 + 161, y0 + 20, "UNITS / PROJ.", 1.8, INK, op=0.6)
        self.text(x0 + 161, y0 + 26.2, meta.get("units", "mm · 3rd ∠"), 2.8, INK)
        self.text(x0 + 4, y0 + 35, "SOURCE", 1.8, INK, op=0.6)
        self.text(x0 + 4, y0 + 39.6, meta["source"], 2.0, INK)
        self.text(x0 + 4, y0 + 43.4, "generated by tools/make_blueprint.py — do not edit by hand", 1.8, INK, op=0.7)
        self.text(x0 + 122, y0 + 35, "DATE", 1.8, INK, op=0.6)
        self.text(x0 + 122, y0 + 41, meta["date"], 2.8, INK)
        self.text(x0 + 161, y0 + 35, "STATUS", 1.8, INK, op=0.6)
        self.text(x0 + 161, y0 + 41, "REFERENCE", 2.8, AMBER, weight="bold")
        self.text(x0 + 161, y0 + 44.4, "not fit-verified (G4)", 1.7, AMBER)

    def svg(self) -> str:
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}mm" height="{H}mm" '
                f'font-family="{FONT}">\n<title>ARC Field Scanner — {escape(self.title)}</title>\n'
                f'<rect width="{W}" height="{H}" fill="{BG}"/>\n' + "\n".join(self.body) + "\n</svg>\n")


# =====================================================================================================
# geometry: load the glb in assembly coordinates and project it
# =====================================================================================================
class View:
    def __init__(self, toward, up):
        t = np.asarray(toward, float)
        t /= np.linalg.norm(t)
        u = np.asarray(up, float)
        u = u - t * (u @ t)
        u /= np.linalg.norm(u)
        self.t, self.up, self.right = t, u, np.cross(u, t)

    def p2(self, pts):
        pts = np.asarray(pts, float)
        return np.stack([pts @ self.right, pts @ self.up], axis=-1)


SIDE = View((0, -1, 0), (0, 0, 1))    # from the LEFT (-Y): nose (+X) to the right
PLAN = View((0, 0, 1), (0, 1, 0))     # from above
NOSE = View((1, 0, 0), (0, 0, 1))     # from the camera nose (+X)
ISO = View((0.85, -1.0, 0.75), (0, 0, 1))


def load_parts() -> dict[str, trimesh.Trimesh]:
    scene = trimesh.load(GLB)
    parts = {}
    for node in scene.graph.nodes_geometry:
        T, g = scene.graph[node]
        m = scene.geometry[g].copy()
        m.apply_transform(T)
        v = m.vertices * 1000.0                 # glTF: metres, +Y up  ->  assembly: mm, +Z up
        m.vertices = np.c_[v[:, 0], -v[:, 2], v[:, 1]]
        parts[g] = m
    return parts


def silhouette(mesh: trimesh.Trimesh, view: View):
    tri = view.p2(mesh.triangles)                       # (n, 3, 2)
    e1, e2 = tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]
    a = 0.5 * np.abs(e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0])
    tri = tri[a > 1e-5]
    rings = np.concatenate([tri, tri[:, :1]], axis=1)
    polys = shapely.polygons(rings)
    sil = shapely.union_all(polys, grid_size=0.01)
    return sil.buffer(0.02).buffer(-0.02).simplify(0.03)


class ZBuffer:
    """Depth image of a set of meshes seen from `view` (larger depth = nearer the viewer).
    A small numpy rasteriser: it decides which crease edges are hidden, without ray casting."""

    def __init__(self, meshes, view: View, res=0.25):
        tri3 = np.concatenate([m.triangles for m in meshes])
        uv = view.p2(tri3)
        d = tri3 @ view.t
        self.view, self.res = view, res
        self.u0, self.v0 = uv[..., 0].min() - 1, uv[..., 1].min() - 1
        nx = int((uv[..., 0].max() + 1 - self.u0) / res) + 2
        ny = int((uv[..., 1].max() + 1 - self.v0) / res) + 2
        Z = np.full(ny * nx, -np.inf)
        px = (uv[..., 0] - self.u0) / res
        py = (uv[..., 1] - self.v0) / res
        x0, x1 = np.floor(px.min(1)).astype(int), np.ceil(px.max(1)).astype(int)
        y0, y1 = np.floor(py.min(1)).astype(int), np.ceil(py.max(1)).astype(int)
        size = np.maximum(x1 - x0, y1 - y0) + 1
        done = np.zeros(len(px), bool)
        for K in (2, 4, 8, 16, 32, 64, 128, 256, 512, 1024, 4096):
            idx = np.where(~done & (size <= K))[0]
            done[idx] = True
            if len(idx) == 0:
                continue
            ox, oy = np.meshgrid(np.arange(K), np.arange(K))
            ox, oy = ox.ravel(), oy.ravel()
            step = max(1, 3_000_000 // (K * K))
            for c in range(0, len(idx), step):
                t = idx[c:c + step]
                cx = x0[t, None] + ox[None] + 0.5
                cy = y0[t, None] + oy[None] + 0.5
                ax, ay = px[t, 0, None], py[t, 0, None]
                bx, by = px[t, 1, None], py[t, 1, None]
                qx, qy = px[t, 2, None], py[t, 2, None]
                den = (by - qy) * (ax - qx) + (qx - bx) * (ay - qy)
                den = np.where(np.abs(den) < 1e-12, np.nan, den)
                w0 = ((by - qy) * (cx - qx) + (qx - bx) * (cy - qy)) / den
                w1 = ((qy - ay) * (cx - qx) + (ax - qx) * (cy - qy)) / den
                w2 = 1 - w0 - w1
                inside = (w0 >= -1e-6) & (w1 >= -1e-6) & (w2 >= -1e-6)
                dep = w0 * d[t, 0, None] + w1 * d[t, 1, None] + w2 * d[t, 2, None]
                ix, iy = cx.astype(int), cy.astype(int)
                ok = inside & (ix < nx) & (iy < ny)
                np.maximum.at(Z, iy[ok] * nx + ix[ok], dep[ok])
        Z = Z.reshape(ny, nx)
        # conservative: the nearest-surface test uses the FARTHEST of the 3 x 3 neighbourhood
        pad = np.pad(Z, 1, constant_values=-np.inf)
        stack = [pad[1 + j:ny + 1 + j, 1 + i:nx + 1 + i] for j in (-1, 0, 1) for i in (-1, 0, 1)]
        self.Z = np.min(stack, axis=0)
        self.nx, self.ny = nx, ny

    def hidden(self, pts3, tol=0.6):
        uv = self.view.p2(pts3)
        ix = np.clip(((uv[:, 0] - self.u0) / self.res).astype(int), 0, self.nx - 1)
        iy = np.clip(((uv[:, 1] - self.v0) / self.res).astype(int), 0, self.ny - 1)
        return self.Z[iy, ix] > pts3 @ self.view.t + tol


def feature_edges(mesh: trimesh.Trimesh, view: View, zbuf, angle=35.0):
    """Visible and hidden crease edges of `mesh`, projected."""
    sel = mesh.face_adjacency_angles > math.radians(angle)
    if not sel.any():
        return np.zeros((0, 2, 2)), np.zeros((0, 2, 2))
    fa = mesh.face_adjacency[sel]
    ed = mesh.face_adjacency_edges[sel]
    n = mesh.face_normals
    facing = (n[fa[:, 0]] @ view.t > 1e-3) | (n[fa[:, 1]] @ view.t > 1e-3)
    seg = mesh.vertices[ed[facing]]                            # (k, 2, 3)
    if zbuf is None or len(seg) == 0:
        return view.p2(seg), np.zeros((0, 2, 2))
    ts = (0.2, 0.5, 0.8)
    pts = np.concatenate([seg[:, 0] * (1 - t) + seg[:, 1] * t for t in ts])
    hid = zbuf.hidden(pts).reshape(len(ts), -1)
    visible = hid.sum(axis=0) <= 1
    return view.p2(seg[visible]), view.p2(seg[~visible])


def ray_for(meshes, view: View) -> ZBuffer:
    return ZBuffer(list(meshes), view)


# =====================================================================================================
# checks: the drawing may never disagree with the parameters
# =====================================================================================================
def check_glb(p, parts) -> list[str]:
    errs = []

    def span(name, axis):
        b = parts[name].bounds
        return b[0][axis], b[1][axis]

    shell = trimesh.util.concatenate([parts[k] for k in parts if k.startswith(("LEFT", "RIGHT"))])
    (x0, y0, z0), (x1, y1, z1) = shell.bounds
    expect = [
        ("body length X", x1 - x0, p.BODY_X),
        ("body width Y", y1 - y0, p.BODY_Y),
        ("body height Z", z1 - z0, p.BODY_Z),
        ("display PCB length", np.subtract(*span("MOD_display", 0)[::-1]), p.DISP_PCB_H),
        ("ESP32 width", np.subtract(*span("MOD_esp32", 0)[::-1]), p.ESP_W),
        ("battery thickness", np.subtract(*span("MOD_battery", 1)[::-1]), p.BAT_T),
        ("breadboard length", np.subtract(*span("MOD_breadboard", 0)[::-1]), p.BB_L),
    ]
    for what, got, want in expect:
        if abs(got - want) > 0.6:
            errs.append(f"{what}: ARC22.glb has {got:.2f} mm, parameters say {want:.2f} mm "
                        f"(stale mesh: run bash scripts/rebuild_all.sh)")
    return errs


def fmt(v: float) -> str:
    return f"{v:.2f}".rstrip("0").rstrip(".")


def status(p, key: str) -> tuple[str, str]:
    """('MEASURED'|'UNCONFIRMED'|'REFERENCE', colour)."""
    if key not in p.unverified:
        src = arc22_params.MEASURED[key][1]
        return ("MEASURED", INK) if src.startswith("MEASURED") else ("CHOSEN", INK)
    if key in UNCONFIRMED:
        return "UNCONFIRMED", AMBER
    return "REFERENCE", INK


def notes_box(sh: Sheet, x, y, w, lines, title="NOTES"):
    sh.text(x, y, title, 3.0, INK, weight="bold", spacing=0.6)
    sh.line(x, y + 1.4, x + w, y + 1.4, 0.3)
    yy = y + 6
    for i, (txt, col) in enumerate(lines, 1):
        words, cur, out = txt.split(), "", []
        for wd in words:
            if len(cur) + len(wd) + 1 > int(w / 1.32):
                out.append(cur)
                cur = wd
            else:
                cur = f"{cur} {wd}".strip()
        out.append(cur)
        sh.text(x, yy, f"{i}.", 2.2, col)
        for k, ln in enumerate(out):
            sh.text(x + 4.5, yy, ln, 2.2, col)
            yy += 3.3
        yy += 1.2
    return yy


# =====================================================================================================
# sheet 1: general arrangement
# =====================================================================================================
SHELLS = ("LEFT_WHITE", "LEFT_BLUE", "RIGHT_WHITE", "RIGHT_BLUE")
MODS = ("MOD_display", "MOD_camera", "MOD_esp32", "MOD_breadboard", "MOD_battery", "MOD_charger", "MOD_button",
        "MOD_scan_button", "MOD_speaker", "MOD_amp")
MOD_NAME = {"MOD_display": '4.0" ST7796S + XPT2046 DISPLAY', "MOD_camera": "ARDUCAM MINI OV2640",
            "MOD_esp32": "ESP32-S3-N16R8 DEV BOARD", "MOD_breadboard": "SYB-170 MINI BREADBOARD",
            "MOD_battery": "2 × 18650 PACK (1S 4400 mAh)", "MOD_charger": "CHARGER + 5 V BOOST (#6106)",
            "MOD_button": "12 mm LATCHING BUTTON (POWER)", "MOD_scan_button": "12 mm MOMENTARY BUTTON (HOLD TO SCAN)",
            "MOD_speaker": "SPEAKER 28 mm 8 Ω (#1890)", "MOD_amp": "I2S AMP MAX98357A (#3006)"}


def draw_body_view(sh, parts, view, ox, oy, s, ray, show_hidden_mods=True, shells=SHELLS):
    body = shapely.union_all([silhouette(parts[k], view) for k in shells])
    sh.shape(body, ox, oy, s, 0.0, fill=BG)
    for k in shells:
        vis, _ = feature_edges(parts[k], view, ray)
        sh.segments(vis, ox, oy, s, 0.14, INK, op=0.85)
    sh.shape(body, ox, oy, s, 0.5, INK)
    if show_hidden_mods:
        for k in MODS:
            sh.shape(silhouette(parts[k], view), ox, oy, s, 0.18, CYAN, dash="1.2 0.8", op=0.9)
    return body


def sheet_general(p, parts, meta) -> Sheet:
    sh = Sheet("General arrangement", 1, 3)
    s = 0.5  # 1:2
    
    # ---- A: elevation from the left -------------------------------------------------------------------
    ox, oy = 60.0, 300.0                       # sheet position of model (X=0, Z=0)
    draw_body_view(sh, parts, SIDE, ox, oy, s, ray_for([parts[k] for k in SHELLS + MODS], SIDE))
    X = lambda x: ox + s * x  # noqa: E731
    Z = lambda z: oy - s * z  # noqa: E731
    xmin, xmax = p.CO_X - p.RO, p.HEAD_X1
    ztop = p.HEAD_Z1 + p.DECK_RIM_RAISE
    sh.hdim(X(xmin), Z(p.BAR_Z0), X(xmax), Z(p.BAR_Z0), Z(p.BAR_Z0) + 14, f"{fmt(p.BODY_X)}")
    sh.hdim(X(p.HEAD_X0), Z(ztop), X(p.HEAD_X1), Z(ztop), Z(ztop) - 8, f"HEAD {fmt(p.HEAD_X1 - p.HEAD_X0)}")
    sh.hdim(X(p.GRIP_X0), Z(p.BAR_Z0), X(p.GRIP_X1), Z(p.BAR_Z0), Z(p.BAR_Z0) + 7,
            f"GRIP {fmt(p.GRIP_DEPTH)}")
    sh.vdim(X(xmax), Z(p.BAR_Z0), X(xmax), Z(ztop), X(xmax) + 22, f"{fmt(p.BODY_Z)}")
    sh.vdim(X(xmax), Z(p.BAR_Z0), X(xmax), Z(p.LENS_Z), X(xmax) + 12, f"LENS CL {fmt(p.LENS_Z - p.BAR_Z0)}")
    sh.vdim(X(xmin), Z(p.HEAD_Z0), X(xmin), Z(p.HEAD_Z1), X(xmin) - 8, f"{fmt(p.HEAD_Z1 - p.HEAD_Z0)}")
    sh.vdim(X(xmin), Z(p.BAR_Z0), X(xmin), Z(p.BAR_Z1), X(xmin) - 8, f"{fmt(p.BAR_Z1 - p.BAR_Z0)}")
    # centre line of the lens + grip axis
    sh.line(X(p.HEAD_X1) - 30 * s, Z(p.LENS_Z), X(p.HEAD_X1) + 8, Z(p.LENS_Z), 0.15, INK, "6 1.2 1 1.2", 0.8)
    sh.line(X(p.GRIP_BOT_X), Z(p.GRIP_BOT_Z) + 4, X(p.GRIP_TOP_X), Z(p.GRIP_TOP_Z) - 4, 0.15, INK,
            "6 1.2 1 1.2", 0.8)
    sh.leader(X(p.BTN_X), Z(p.BTN_Z), X(p.BTN_X) - 22, Z(p.BTN_Z) - 32,
              f"POWER BUTTON ⌀{fmt(p.BTN_HOLE_D)} CUT-OUT", anchor="end")
    sh.leader(X(p.SBTN_X), Z(p.SBTN_Z), X(p.SBTN_X) - 14, Z(p.SBTN_Z) + 22,
              f"HOLD-TO-SCAN ⌀{fmt(p.SBTN_HOLE_D)} (THUMB SIDE)", anchor="end")
    sh.view_title(X(110), Z(p.BAR_Z0) + 26, "A", "elevation from left", "1:2")

    # ---- B: plan (above A, third angle) ---------------------------------------------------------------
    py0 = 100.0                                # sheet y of Y = 0
    Yp = lambda y: py0 - s * y  # noqa: E731
    draw_body_view(sh, parts, PLAN, ox, py0, s, ray_for([parts[k] for k in SHELLS + MODS], PLAN))
    half = p.BODY_Y / 2
    sh.vdim(X(xmax), Yp(-half), X(xmax), Yp(half), X(xmax) + 12, f"{fmt(p.BODY_Y)}")
    sh.vdim(X(xmin), Yp(-p.ARC_W / 2), X(xmin), Yp(p.ARC_W / 2), X(xmin) - 16, f"ARC {fmt(p.ARC_W)}")
    gx = X(p.GRIP_BOT_X)
    sh.text(gx, Yp(-half) + 7.5, f"GRIP W {fmt(p.GRIP_W)} · BAR W {fmt(p.BAR_W)} (below)", 2.0, INK,
            "middle", op=0.85)
    win_w, win_h = p.DISP_GLASS_W - 2 * p.WINDOW_MARGIN, p.DISP_GLASS_H - 2 * p.WINDOW_MARGIN
    sh.leader(X(p.DISP_CX), Yp(win_w / 2 - 6), X(p.DISP_CX) - 20, Yp(half) - 9,
              f"TOUCH WINDOW ≈ {fmt(round(win_h, 1))} × {fmt(round(win_w, 1))} (GLASS − {fmt(p.WINDOW_MARGIN)})",
              anchor="end")
    sh.line(X(xmin) - 4, py0, X(xmax) + 6, py0, 0.15, INK, "6 1.2 1 1.2", 0.8)
    sh.text(X(xmax) + 7, py0 - 1.0, "SEAM", 1.9, INK, op=0.8)
    sh.text(X(xmax) + 7, py0 + 2.0, "Y = 0", 1.9, INK, op=0.8)
    sh.view_title(X(110) + 70, Yp(-half) + 4, "B", "plan", "1:2")

    # ---- C: nose view (right of A) --------------------------------------------------------------------
    nx = 228.0                                 # sheet x of Y = 0
    Yn = lambda y: nx + s * y  # noqa: E731
    draw_body_view(sh, parts, NOSE, nx, oy, s, ray_for([parts[k] for k in SHELLS + MODS], NOSE))
    sh.hdim(Yn(-half), Z(p.BAR_Z0), Yn(half), Z(p.BAR_Z0), Z(p.BAR_Z0) + 8, f"{fmt(p.BODY_Y)}")
    sh.leader(Yn(0), Z(p.LENS_Z) - s * p.NOSE_DISH_R, Yn(half) + 6, Z(p.LENS_Z) - 30,
              f"NOSE DISH ⌀{fmt(2 * p.NOSE_DISH_R)} × {fmt(p.NOSE_DISH_D)} DEEP")
    sh.leader(Yn(0) + s * p.CAM_LENS_D / 2 * 0.7, Z(p.LENS_Z) + s * p.CAM_LENS_D / 2 * 0.7, Yn(half) + 6,
              Z(p.LENS_Z) + 8, f"LENS ⌀{fmt(p.CAM_LENS_D)}, {fmt(p.LENS_RECESS)} RECESSED")
    sh.line(Yn(0), Z(p.BAR_Z0) - 2, Yn(0), Z(ztop) + 2, 0.15, INK, "6 1.2 1 1.2", 0.8)
    sh.view_title(nx, Z(p.BAR_Z0) + 26, "C", "view on nose", "1:2")

    # ---- D: interior arrangement, left shell removed -------------------------------------------------
    dx, dy = 318.0, 300.0
    Xd = lambda x: dx + s * x  # noqa: E731
    ray_in = ray_for([parts[k] for k in ("RIGHT_WHITE", "RIGHT_BLUE") + MODS], SIDE)
    draw_body_view(sh, parts, SIDE, dx, dy, s, ray_in, False, ("RIGHT_WHITE", "RIGHT_BLUE"))
    for k in MODS:
        sil = silhouette(parts[k], SIDE)
        sh.shape(sil, dx, dy, s, 0.0, fill=BG)
        vis, _ = feature_edges(parts[k], SIDE, ray_in, 30)
        sh.segments(vis, dx, dy, s, 0.14, CYAN)
        sh.shape(sil, dx, dy, s, 0.35, CYAN)
    Zd = lambda z: dy - s * z  # noqa: E731
    # module callouts (key size only; full schedule on sheet 2)
    st_esp, col_esp = status(p, "ESP_W")
    st_chg, col_chg = status(p, "CHG_L")
    calls = [
        ("MOD_display", p.DISP_CX, p.DISP_PCB_TOP_Z, 0, 34,
         f"DISPLAY PCB {fmt(p.DISP_PCB_H)} × {fmt(p.DISP_PCB_W)}", INK),
        ("MOD_camera", p.CAM_PCB_BACK_X, p.CAM_PCB_CZ, 40, 12, f"CAMERA {fmt(p.CAM_PCB_H)} × {fmt(p.CAM_PCB_W)}", INK),
        ("MOD_esp32", p.ESP_XC, p.ESP_CZ, -150, 12,
         f"ESP32-S3 {fmt(p.ESP_L)} × {fmt(p.ESP_W)} W {st_esp}", col_esp),
        ("MOD_breadboard", p.BB_X0 + p.BB_L / 2, p.BB_Z0 + 4, -150, -4,
         f"BREADBOARD {fmt(p.BB_L)} × {fmt(p.BB_W)}", INK),
        ("MOD_button", p.BTN_X, p.BTN_Z, -150, 22, f"BUTTON ⌀{fmt(p.BTN_HOLE_D)}", INK),
        ("MOD_speaker", p.SPK_X, p.SPK_Z + p.SPK_D / 2, 40, 30,
         f"SPEAKER ⌀{fmt(p.SPK_D)} BEHIND ⌀{fmt(p.GRILLE_HOLE_D)} GRILLE", INK),
        ("MOD_amp", p.AMP_X0 + p.AMP_L / 2, p.AMP_Z0 + 3, -150, -14, f"I2S AMP {fmt(p.AMP_L)} × {fmt(p.AMP_W)}", INK),
        ("MOD_scan_button", p.SBTN_X, p.SBTN_Z, 40, 8, f"SCAN BUTTON ⌀{fmt(p.SBTN_HOLE_D)} (LEFT SIDE)", INK),
        ("MOD_battery", p.BAT_CX, p.BAT_CZ, 40, 0,
         f"BATTERY PACK {fmt(p.BAT_L)} × {fmt(p.BAT_W)} × {fmt(p.BAT_T)} T", INK),
        ("MOD_charger", p.CHG_X0 + p.CHG_L / 2, p.CHG_Z0 + 4, 40, -12,
         f"CHARGER {fmt(p.CHG_L)} × {fmt(p.CHG_W)} × {fmt(p.CHG_H)} {st_chg}", col_chg),
    ]
    for _, x, z, ddx, ddz, label, col in calls:
        tx = Xd(p.HEAD_X1) + 10 if ddx > 0 else Xd(p.CO_X - p.RO) - 8
        sh.leader(Xd(x), Zd(z), tx, Zd(z) - ddz, label, col, 2.1, "start" if ddx > 0 else "end")
    sh.view_title(Xd(110), Zd(p.BAR_Z0) + 26, "D", "interior, left shell removed", "1:2")

    # ---- notes ---------------------------------------------------------------------------------------
    n_unv, n_all = len(p.unverified), len(arc22_params.MEASURED)
    lines = [
        ("All dimensions in mm, from cad/arc22_params.py; outlines from cad/out/gltf/ARC22.glb. "
         "Change the CAD source and rebuild — never edit meshes or this drawing.", INK),
        (f"{n_unv} of {n_all} part dimensions are reference values, not yet measured on real parts "
         "(gate G4 replaces them).", INK),
        ("AMBER = UNCONFIRMED: ESP32 board width (published 25.4–28; ≥ 26.1 will not fit) and the "
         "charger size (no published drawing). Measure before printing.", AMBER),
        (f"Battery pack modelled {fmt(p.BAT_T)} thick; the foam takes 18.0–19.0.", INK),
        ("Printed body is plain: no lettering, logos, emblems or serials. Text on this sheet is "
         "documentation only.", INK),
        ("No ingress protection (IP) rating; not waterproof. Not fit-tested until gate G4.", INK),
        ("Scanning runs only while the momentary side button is held. It sits on the thumb side of the "
         "handle top; nothing is on the front of the handle, so it never reads as a trigger.", INK),
        ("BLUE dashed (A, B, C) = hidden modules inside the closed shells.", CYAN),
    ]
    notes_box(sh, 418, 30, 156, lines)
    sh.furniture(meta)
    return sh


# =====================================================================================================
# sheet 2: exploded isometric + schedule
# =====================================================================================================
EXPLODE = {"LEFT_WHITE": (0, -230, 0), "LEFT_BLUE": (0, -230, 0), "RIGHT_WHITE": (0, 120, 0),
           "RIGHT_BLUE": (0, 120, 0), "MOD_display": (0, 0, 60), "MOD_camera": (45, 0, 0),
           "MOD_esp32": (0, -85, 0), "MOD_breadboard": (0, -85, 0), "MOD_button": (0, -140, 0),
           "MOD_battery": (0, 0, 0), "MOD_charger": (30, 0, -30), "MOD_scan_button": (0, -150, 0),
           "MOD_speaker": (0, 70, 0), "MOD_amp": (0, 70, 0)}
ITEMS = [  # (balloon, part keys, name, qty, material / note)
    (1, ("LEFT_WHITE", "LEFT_BLUE"), "LEFT SHELL", 1, "PLA/PETG · white #F2F4F5 + ocean blue #0B3D91"),
    (2, ("RIGHT_WHITE", "RIGHT_BLUE"), "RIGHT SHELL", 1, "PLA/PETG · white #F2F4F5 + ocean blue #0B3D91"),
    (3, ("MOD_display",), MOD_NAME["MOD_display"], 1, "glass up under the deck"),
    (4, ("MOD_camera",), MOD_NAME["MOD_camera"], 1, "in the nose, looking +X"),
    (5, ("MOD_esp32",), MOD_NAME["MOD_esp32"], 1, "on end, left wall, USB-C down"),
    (6, ("MOD_breadboard",), MOD_NAME["MOD_breadboard"], 1, "low-current hub, left wall"),
    (7, ("MOD_battery",), MOD_NAME["MOD_battery"], 1, "upright in the handle, foam"),
    (8, ("MOD_charger",), MOD_NAME["MOD_charger"], 1, "back of the arc, USB-C facing back"),
    (9, ("MOD_button",), MOD_NAME["MOD_button"], 1, "left side of head"),
    (10, ("MOD_scan_button",), MOD_NAME["MOD_scan_button"], 1, "left side of the handle top (thumb)"),
    (11, ("MOD_speaker",), MOD_NAME["MOD_speaker"], 1, "right head wall, behind the grille"),
    (12, ("MOD_amp",), MOD_NAME["MOD_amp"], 1, "right head wall, foam pad"),
]


def sheet_exploded(p, parts, meta) -> Sheet:
    sh = Sheet("Exploded view and schedule", 2, 3)
    moved = {}
    for k, m in parts.items():
        mm = m.copy()
        mm.apply_translation(EXPLODE.get(k, (0, 0, 0)))
        moved[k] = mm
    ray = ray_for(moved.values(), ISO)
    sils = {k: silhouette(moved[k], ISO) for k in moved}
    allb = shapely.union_all(list(sils.values())).bounds
    area = (20.0, 22.0, 330.0, 300.0)            # x0, y0, x1, y1 on sheet
    s = min((area[2] - area[0]) / (allb[2] - allb[0]), (area[3] - area[1]) / (allb[3] - allb[1]))
    s = max(v for v in (1 / 4, 1 / 3, 1 / 2.5, 1 / 2) if v <= s)
    ox = (area[0] + area[2]) / 2 - s * (allb[0] + allb[2]) / 2
    oy = (area[1] + area[3]) / 2 + s * (allb[1] + allb[3]) / 2
    # painter's order: far parts first
    depth = {k: float(moved[k].centroid @ ISO.t) for k in moved}
    for k in sorted(moved, key=lambda k: depth[k]):
        mod = k.startswith("MOD")
        col = CYAN if mod else INK
        sh.shape(sils[k], ox, oy, s, 0.0, fill=BG)
        vis, _ = feature_edges(moved[k], ISO, ray, 30 if mod else 35)
        sh.segments(vis, ox, oy, s, 0.13, col, op=0.9)
        sh.shape(sils[k], ox, oy, s, 0.4, col)
    # explode direction lines (thin chain lines along the explode axis)
    for k in ("LEFT_WHITE", "RIGHT_WHITE"):
        c = moved[k].centroid
        a = ISO.p2([c, c - np.asarray(EXPLODE[k], float) * 0.55])
        sh.line(ox + s * a[0][0], oy - s * a[0][1], ox + s * a[1][0], oy - s * a[1][1], 0.15, INK,
                "6 1.2 1 1.2", 0.6)
    # balloons placed outward from the drawing centre
    cx, cy = (allb[0] + allb[2]) / 2, (allb[1] + allb[3]) / 2
    placed = []
    for n, keys, *_ in ITEMS:
        sil = shapely.union_all([sils[k] for k in keys])
        pt = sil.representative_point() if n > 2 else sil.exterior.interpolate(0.3, normalized=True) \
            if isinstance(sil, Polygon) else sil.representative_point()
        u, v = pt.x, pt.y
        d = np.array([u - cx, v - cy])
        d = d / (np.linalg.norm(d) or 1)
        bu, bv = u + d[0] * 38 + (14 if d[0] >= 0 else -14), v + d[1] * 30
        bx, by = ox + s * bu, oy - s * bv
        bx = min(max(bx, area[0] + 6), area[2] - 6)
        by = min(max(by, area[1] + 6), area[3] - 6)
        for qx, qy in placed:
            if math.hypot(bx - qx, by - qy) < 9:
                by += 9
        placed.append((bx, by))
        sh.balloon(bx, by, n, ox + s * u, oy - s * v)
    sh.text(175, 312, "E", 5.0, INK, "middle", "bold")
    sh.line(171, 313.6, 179, 313.6, 0.3)
    sh.text(175, 317.4, "EXPLODED ISOMETRIC (SHELLS APART ALONG Y)", 2.4, INK, "middle", spacing=0.4)
    sh.text(175, 320.6, f"SCALE 1:{fmt(1 / s)} · NOT FOR MEASUREMENT", 2.0, INK, "middle", op=0.7)

    # ---- parts list -------------------------------------------------------------------------------------
    x0, y0 = 345.0, 28.0
    cols = [(0, "ITEM"), (12, "PART"), (82, "QTY"), (92, "MATERIAL / POSITION")]
    sh.text(x0, y0 - 4, "PARTS LIST", 3.0, INK, weight="bold", spacing=0.6)
    for dxc, name in cols:
        sh.text(x0 + dxc, y0 + 2, name, 2.0, INK, op=0.7)
    sh.line(x0, y0 + 3.5, x0 + 229, y0 + 3.5, 0.3)
    yy = y0 + 8.5
    for n, _, name, q, note in ITEMS:
        sh.text(x0 + 2, yy, str(n), 2.3)
        sh.text(x0 + 12, yy, name, 2.1)
        sh.text(x0 + 84, yy, str(q), 2.3)
        sh.text(x0 + 92, yy, note, 2.0, op=0.9)
        sh.line(x0, yy + 1.8, x0 + 229, yy + 1.8, 0.1, op=0.5)
        yy += 5.6
    sh.text(x0, yy + 2, f"+ 9 × M2 × {fmt(p.SCREW_LEN)} self-tapping (no inserts) · jumpers, splices, pull-ups: "
            "see sheet 3 and hardware/bom.csv", 1.9, INK, op=0.85)

    # ---- module schedule (every value straight from MEASURED) ------------------------------------------
    y1 = yy + 14
    sh.text(x0, y1 - 4, "MODULE SCHEDULE — FIT-CRITICAL SIZES", 3.0, INK, weight="bold", spacing=0.6)
    for dxc, name in [(0, "PARAMETER"), (58, "VALUE"), (78, "STATUS"), (106, "SOURCE / NOTE")]:
        sh.text(x0 + dxc, y1 + 2, name, 2.0, INK, op=0.7)
    sh.line(x0, y1 + 3.5, x0 + 229, y1 + 3.5, 0.3)
    keys = ["DISP_PCB_H", "DISP_PCB_W", "DISP_GLASS_H", "DISP_GLASS_W", "DISP_GLASS_STACK",
            "CAM_PCB_H", "CAM_PCB_W", "CAM_LENS_D", "ESP_L", "ESP_W", "ESP_T", "BB_L", "BB_W", "BB_T",
            "BAT_L", "BAT_W", "BAT_T", "CHG_L", "CHG_W", "CHG_H", "BTN_HOLE_D", "BTN_DEPTH", "SBTN_HOLE_D", "SBTN_DEPTH",
            "SPK_D", "SPK_T", "AMP_L", "AMP_W", "FOAM_T"]
    yy = y1 + 8
    for k in keys:
        st, col = status(p, k)
        src = arc22_params.MEASURED[k][1] if st != "MEASURED" else "measurements/my_units.toml"
        src = src.replace("choose", "design choice:")
        src = src.replace("VERIFY FIRST: ", "").replace("VERIFY: ", "").replace("VERIFY", "nominal")
        if k in UNCONFIRMED and st == "UNCONFIRMED":
            src = UNCONFIRMED[k]
        if len(src) > 70:
            src = src[:68] + "…"
        sh.text(x0, yy, k, 2.0, col)
        sh.text(x0 + 58, yy, fmt(getattr(p, k)), 2.1, col)
        sh.text(x0 + 78, yy, st, 2.0, col, weight="bold" if st == "UNCONFIRMED" else "normal")
        sh.text(x0 + 106, yy, src, 1.8, col, op=0.9)
        yy += 4.3
    sh.text(x0, yy + 2, "REFERENCE = published drawing or nominal, not yet measured · UNCONFIRMED = no reliable "
            "source; measure first · CHOSEN = your pick", 1.8, INK, op=0.8)
    notes_box(sh, 20, 330, 175, [
        ("Shells split on the seam plane Y = 0; the lip is on the RIGHT shell, the groove in the LEFT.", INK),
        ("Two filaments: white #F2F4F5 body, deep ocean blue #0B3D91 panels and glow lines (on-skin regions).",
         INK),
        ("Plain body: nothing is embossed, printed or applied to the shells.", INK),
    ])
    sh.furniture(meta | {"scale": f"1:{fmt(1 / s)}"})
    return sh


# =====================================================================================================
# sheet 3: electrical schematic
# =====================================================================================================
def sheet_electrical(p, meta) -> Sheet:
    conns, wires, _bom, pins = build_mfg.load()
    errs = build_mfg.check(conns, wires, pins)
    if errs:
        raise SystemExit("wiring rules failed (tools/build_mfg.py check):\n  " + "\n  ".join(errs))
    reach = build_mfg.nets(conns, wires)
    rail3 = reach(("ESP32", "3V3"))
    sh = Sheet("Electrical schematic", 3, 3)
    by_end = {}
    for w in wires:
        by_end.setdefault((w["from"], w["from_pin"]), []).append(w)
        by_end.setdefault((w["to"], w["to_pin"]), []).append(w)

    def wire(a, b):
        for w in wires:
            ends = {(w["from"], w["from_pin"]), (w["to"], w["to_pin"])}
            if ends == {a, b}:
                return w
        raise SystemExit(f"connections.csv: expected a wire {a} -> {b} (the schematic draws it)")

    def wlabel(w):
        g = w["awg"]
        g = f"{g} AWG" if g.isdigit() else g
        return f"#{w['wire']} {w['colour']} {g}"

    PIN = 7.0

    def block(x, y, w, title, sub, labels_left, labels_right, col=INK, pin_no=None):
        n = max(len(labels_left), len(labels_right))
        h = n * PIN + 8
        sh.rect(x, y, w, h, 0.45, col, fill=BG)
        sh.text(x + w / 2, y - 4.4, title, 2.7, col, "middle", "bold", spacing=0.3)
        sh.text(x + w / 2, y - 1.4, sub, 1.8, col, "middle", op=0.8)
        pos = {}
        for side, labels in (("L", labels_left), ("R", labels_right)):
            for i, lab in enumerate(labels):
                yy = y + 6 + i * PIN
                xx = x if side == "L" else x + w
                sh.line(xx, yy, xx + (-4 if side == "L" else 4), yy, 0.3, col)
                sh.text(xx + (1.4 if side == "L" else -1.4), yy + 0.8, lab, 2.0, col,
                        "start" if side == "L" else "end")
                if pin_no and lab in pin_no:
                    sh.text(xx + (-4.5 if side == "L" else 4.5), yy - 0.8, str(pin_no[lab]), 1.5, col,
                            "end" if side == "L" else "start", op=0.6)
                pos[lab] = (xx + (-4 if side == "L" else 4), yy)
        return pos, h

    def gnd_symbol(x, y, label="BGND"):
        sh.line(x, y, x, y + 2.5, 0.3)
        for i, ww in enumerate((3.2, 2.0, 0.8)):
            sh.line(x - ww / 2, y + 2.5 + i * 0.9, x + ww / 2, y + 2.5 + i * 0.9, 0.3)
        sh.text(x + 2.4, y + 4.6, label, 1.6, INK, op=0.75)

    def flag(x, y, label, col=CYAN, left=False):
        dx = -1 if left else 1
        w_ = 2.0 + 1.35 * len(label)
        pts = [(x, y), (x + dx * 2, y - 2), (x + dx * w_, y - 2), (x + dx * w_, y + 2), (x + dx * 2, y + 2)]
        sh.poly(pts, 0.3, col, fill=BG, closed=True)
        sh.text(x + dx * (2.0 + (w_ - 2) / 2), y + 0.75, label, 1.9, col, "middle")

    def resistor_v(x, y_bot, h=8.0, col=INK, dash=None):
        n, z = 6, (h - 3) / 6
        pts = [(x, y_bot), (x, y_bot - 1.5)]
        for i in range(n):
            pts.append((x + (1.0 if i % 2 == 0 else -1.0), y_bot - 1.5 - z * (i + 0.5)))
        pts += [(x, y_bot - h + 1.5), (x, y_bot - h)]
        sh.poly(pts, 0.25, col, dash=dash)

    # ---------------- power path (left) ----------------
    PW = 0.6
    bat, bh = block(26, 60, 28, "BATTERY", "1S 3.7 V 4400 mAh, protected", [], ["+", "-"], CYAN)
    chg, ch = block(78, 56, 34, "CHARGER + BOOST", "Adafruit #6106 (size UNCONFIRMED)",
                    ["BAT+", "BAT-"], ["5V+", "5V-", "EN", "GND"], CYAN)
    sh.text(95, 56 + ch + 4, "charge via THIS USB-C", 1.8, CYAN, "middle")
    for a, b in (("+", "BAT+"), ("-", "BAT-")):
        w = wire(("BAT", a), ("CHG", b))
        (x1, y1), (x2, y2) = bat[a], chg[b]
        sh.poly([(x1, y1), ((x1 + x2) / 2, y1), ((x1 + x2) / 2, y2), (x2, y2)], PW, CYAN)
    sh.text(66, 54, "JST-PH + 300 mm ext.", 1.7, CYAN, "middle")
    # RUN pigtail: two-pin connector symbol
    rx, ry = 140.0, 62.0
    for i, lab in enumerate(("5V", "GND")):
        yy = ry + i * PIN
        sh.rect(rx - 2, yy - 1.6, 4, 3.2, 0.3, CYAN, fill=BG)
        sh.text(rx, yy + 0.7, lab[0], 1.6, CYAN, "middle")
    sh.text(rx, ry - 6.2, "RUN", 2.6, CYAN, "middle", "bold")
    sh.text(rx, ry - 3.4, "pigtail · unplug to program", 1.6, CYAN, "middle")
    for i, (a, b) in enumerate((("5V+", "5V"), ("5V-", "GND"))):
        w = wire(("CHG", a), ("RUN", b))
        (x1, y1) = chg[a]
        sh.poly([(x1, y1), (rx - 6, y1), (rx - 6, ry + i * PIN), (rx - 2, ry + i * PIN)], PW, CYAN)
        sh.text(x1 + 2, y1 - 1.0, wlabel(w), 1.6, CYAN)
    # splices: vertical bus bars
    sx5, sxg = 168.0, 180.0
    sh.rect(sx5 - 1.2, 40, 2.4, 24, 0.4, CYAN, fill=CYAN)
    sh.rect(sxg - 1.2, 62, 2.4, 250, 0.4, CYAN, fill=CYAN)
    sh.text(sx5, 37, "B5V", 2.4, CYAN, "middle", "bold")
    sh.text(sxg + 3, 60, "BGND", 2.4, CYAN, "start", "bold")
    sh.text(sx5 - 3, 96, "soldered + heat-shrunk splices", 1.7, CYAN, "end")
    sh.text(sx5 - 3, 99, "22 AWG · never on the breadboard", 1.7, CYAN, "end")
    w = wire(("RUN", "5V"), ("B5V", "RUN"))
    sh.line(rx + 2, ry, sx5 - 1.2, ry, PW, CYAN)
    w2 = wire(("RUN", "GND"), ("BGND", "RUN"))
    sh.line(rx + 2, ry + PIN, sxg - 1.2, ry + PIN, PW, CYAN)
    sh.text(rx + 3, ry - 1, wlabel(w), 1.5, CYAN)
    sh.text(rx + 3, ry + PIN + 2.6, wlabel(w2), 1.5, CYAN)
    # button on charger EN
    w_en = wire(("CHG", "EN"), ("BTN", "A"))
    w_bg = wire(("BTN", "B"), ("CHG", "GND"))
    bx, by = 98.0, 150.0
    (ex, ey), (gx_, gy_) = chg["EN"], chg["GND"]
    sh.poly([(ex, ey), (ex + 8, ey), (ex + 8, by), (bx + 6, by)], 0.4, CYAN)
    sh.poly([(gx_, gy_), (gx_ + 12, gy_), (gx_ + 12, by + 8), (bx + 6, by + 8)], 0.4, CYAN)
    sh.line(bx + 6, by, bx + 2, by, 0.4, CYAN)
    sh.line(bx + 6, by + 8, bx + 2, by + 8, 0.4, CYAN)
    sh.circle(bx + 2, by, 0.7, 0.3, CYAN, fill=BG)
    sh.circle(bx + 2, by + 8, 0.7, 0.3, CYAN, fill=BG)
    sh.line(bx + 2, by + 7.3, bx - 2.5, by + 1.2, 0.4, CYAN)
    sh.text(bx - 4, by + 3, "BTN 12 mm latching", 1.9, CYAN, "end", "bold")
    sh.text(bx - 4, by + 6, "C + NC: IN = 5 V ON · OUT = OFF", 1.7, CYAN, "end")
    sh.text(bx - 4, by + 9, f"{wlabel(w_en)} / {wlabel(w_bg)}", 1.5, CYAN, "end")
    sh.text(ex + 9, ey + 3.5, "charger EN, NOT ESP32 EN", 1.6, AMBER)

    # ---------------- header J3: hold-to-scan button + I2S audio ----------------
    j3l = [str(x) for x in conns["ESP32J3"]["pinlabels"]]
    j3_no = {lab: i for i, lab in enumerate(j3l, 1)}
    jy = 192.0
    j3, j3h = block(40, jy, 30, "ESP32 HEADER J3", "same board · 3.3 V GPIO", ["GPIO1", "GND"],
                    ["GPIO40", "GPIO41", "GPIO42"], INK, j3_no)
    amp_, amph = block(106, jy, 34, "I2S AMP", "MAX98357A #3006 · 9 dB", ["BCLK", "LRC", "DIN"],
                       ["Vin", "GND", "OUT+", "OUT-"], INK)
    for g_, a_ in (("GPIO40", "BCLK"), ("GPIO41", "LRC"), ("GPIO42", "DIN")):
        w = wire(("ESP32J3", g_), ("AMP", a_))
        (x1, y1), (x2, y2) = j3[g_], amp_[a_]
        sh.line(x1, y1, x2, y2, 0.3, INK)
        sh.text(x1 + 2, y1 - 0.9, f"I2S {a_} {wlabel(w)}", 1.5, INK, op=0.85)
    w5a = wire(("B5V", "AMP"), ("AMP", "Vin"))
    wga = wire(("BGND", "AMP"), ("AMP", "GND"))
    flag(*amp_["Vin"], "5V B5V", CYAN)
    sh.line(amp_["GND"][0], amp_["GND"][1], sxg - 1.2, amp_["GND"][1], 0.4, CYAN)
    sh.text(amp_["GND"][0] + 2, amp_["GND"][1] + 2.6, f"{wlabel(w5a)} / {wlabel(wga)}", 1.4, CYAN)
    # speaker symbol on OUT+/OUT-
    (ox1, oy1), (ox2, oy2) = amp_["OUT+"], amp_["OUT-"]
    spx = ox1 + 8
    sh.line(ox1, oy1, spx, oy1, 0.3)
    sh.line(ox2, oy2, spx, oy2, 0.3)
    sh.rect(spx, oy1 - 1, 2.4, oy2 - oy1 + 2, 0.3, INK, fill=BG)
    sh.poly([(spx + 2.4, oy1 - 1), (spx + 6.4, oy1 - 4), (spx + 6.4, oy2 + 4), (spx + 2.4, oy2 + 1)], 0.3, INK,
            fill=BG, closed=True)
    sh.text(spx + 3, oy2 + 8, "SPEAKER 28 mm 8 Ω", 1.7, INK, "middle")
    sh.text(spx + 3, oy2 + 10.6, "≤ −12 dBFS in firmware", 1.6, AMBER, "middle")
    # momentary scan button between GPIO1 and GND (left of J3)
    (g1x, g1y), (gnx, gny) = j3["GPIO1"], j3["GND"]
    kx = g1x - 9
    sh.line(g1x, g1y, kx, g1y, 0.3)
    sh.line(gnx, gny, kx, gny, 0.3)
    sh.circle(kx, g1y + 1.4, 0.6, 0.3, INK, fill=BG)
    sh.circle(kx, gny - 1.4, 0.6, 0.3, INK, fill=BG)
    sh.line(kx - 2.2, g1y + 1.4, kx - 2.2, gny - 1.4, 0.4)
    sh.line(kx - 2.2, (g1y + gny) / 2, kx - 3.8, (g1y + gny) / 2, 0.3)
    wsb = wire(("ESP32J3", "GPIO1"), ("SBTN", "A"))
    sh.text(kx - 4, jy + j3h + 6, "SCAN BUTTON 12 mm MOMENTARY", 1.8, INK, "start", "bold")
    sh.text(kx - 4, jy + j3h + 9, "held = GPIO1 LOW = scanning · released = no scan", 1.6, INK)
    sh.text(kx - 4, jy + j3h + 11.8, f"internal pull-up · {wlabel(wsb)}", 1.5, INK, op=0.85)
    sh.text(106 + 17, jy + amph + 21, "amp SD + GAIN unconnected · idles when the I2S clock stops", 1.5, INK,
            "middle", op=0.85)

    # ---------------- ESP32 ----------------
    j1 = [str(x) for x in conns["ESP32"]["pinlabels"]]
    pin_no = {}
    for i, lab in enumerate(j1, 1):
        pin_no.setdefault(lab, i)
    right = [lab for lab in j1 if lab not in ("5V", "GND")]
    esp, eh = block(205, 48, 36, "ESP32-S3-N16R8", "dev board · header J1 · all GPIO 3.3 V",
                    ["5V", "GND"], right, INK, pin_no)
    # 5V + GND from the splices
    w5 = wire(("ESP32", "5V"), ("B5V", "ESP32"))
    wg = wire(("ESP32", "GND"), ("BGND", "ESP32"))
    (x5, y5), (xg, yg) = esp["5V"], esp["GND"]
    sh.poly([(sx5 + 1.2, 44), (192, 44), (192, y5), (x5, y5)], PW, CYAN)
    sh.line(sxg + 1.2, yg, x5, yg, PW, CYAN)
    sh.text(186, y5 - 1, wlabel(w5), 1.5, CYAN)
    sh.text(186, yg + 3, wlabel(wg), 1.5, CYAN)
    sh.text(223, 48 + eh + 4, "3V3 pin = only 3V3 source", 1.8, INK, "middle")
    sh.text(223, 48 + eh + 7, "never feed it from the cell", 1.8, AMBER, "middle")

    # ---------------- modules (header order from connectors.yml) ----------------
    tft_l = [str(x) for x in conns["TFT"]["pinlabels"]]
    cam_l = [str(x) for x in conns["CAM"]["pinlabels"]]
    tx0 = 432.0
    tft, th_ = block(tx0, 48, 40, "DISPLAY 4.0\"", "ST7796S + XPT2046 touch", tft_l, [], INK)
    cam, _ = block(tx0, 48 + th_ + 22, 40, "CAMERA", "Arducam Mini OV2640 · SPI + I2C", cam_l, [], INK)
    targets = {("TFT", k): v for k, v in tft.items()} | {("CAM", k): v for k, v in cam.items()}

    # ---------------- signal nets ----------------
    nets = []
    for lab in dict.fromkeys(right):          # J1 has two 3V3 pins: one net
        start = ("ESP32", lab)
        if not by_end.get(start):
            continue
        net = reach(start)
        ends = sorted((c, q) for c, q in net if c in ("TFT", "CAM"))
        strips = sorted({c for c, _ in net if build_mfg.is_bb(c)})
        res = sorted({c for c, _ in net if c.startswith("R") and c in conns})
        optional = all("OPTIONAL" in w["note"] for e in ends for w in by_end.get(e, [])) and ends
        signal = by_end[start][0]["signal"]
        nets.append(dict(src=lab, ends=ends, strips=strips, res=res, optional=bool(optional), signal=signal))
    xs = np.linspace(300, 405, len(nets))
    for i, n in enumerate(nets):
        sx, sy = esp[n["src"]]
        xc = float(xs[i])
        col = INK
        dash = "1.6 1.0" if n["optional"] else None
        ys = [targets[e][1] for e in n["ends"]]
        sh.line(sx, sy, xc, sy, 0.3, col, dash)
        if ys:
            y_lo, y_hi = min(ys + [sy]), max(ys + [sy])
            sh.line(xc, y_lo, xc, y_hi, 0.3, col, dash)
            for e in n["ends"]:
                ex_, ey_ = targets[e]
                sh.line(xc, ey_, ex_, ey_, 0.3, col, dash)
                if ey_ not in (y_lo, y_hi) or len(n["ends"]) > 1:
                    sh.circle(xc, ey_, 0.6, 0, col, fill=col)
        sh.text(xc + 1.0, sy - 0.9, n["signal"], 1.6, col, op=0.85)
        if n["strips"]:
            tag = "BB " + "/".join(s[2:] for s in n["strips"])
            tw = 2.0 + 1.1 * len(tag)
            sh.rect(258, sy - 1.8, tw, 3.6, 0.25, col, fill=BG, rx=0.6)
            sh.text(258 + tw / 2, sy + 0.7, tag, 1.6, col, "middle")
        for j, r in enumerate(n["res"]):
            optional_r = "OPTIONAL" in conns[r].get("type", "")
            mine = [q for q in ("1", "2") if (r, q) in reach(("ESP32", n["src"]))]
            to_rail = n["src"] != "3V3" and any((r, q) in rail3 for q in ("1", "2") if q not in mine)
            if not to_rail:
                continue
            rx_ = 285 + j * 6
            sh.circle(rx_, sy, 0.6, 0, col, fill=col)
            resistor_v(rx_, sy, 6.0, col, "1.2 0.8" if optional_r else None)
            sh.text(rx_ + 1.6, sy - 3.6, f"{r} {conns[r]['value']}", 1.5, col, op=0.9)
            sh.text(rx_, sy - 6.8, "3V3", 1.5, col, "middle", op=0.9)
    # unconnected ESP / module pins
    used_t = {e for n in nets for e in n["ends"]}
    for lab in right:
        if not by_end.get(("ESP32", lab)):
            x_, y_ = esp[lab]
            sh.line(x_ - 0.9, y_ - 0.9, x_ + 0.9, y_ + 0.9, 0.3)
            sh.line(x_ - 0.9, y_ + 0.9, x_ + 0.9, y_ - 0.9, 0.3)
    for key, (x_, y_) in targets.items():
        if key in used_t:
            continue
        ws = by_end.get(key, [])
        sources = {w["from"] if (w["to"], w["to_pin"]) == key else w["to"] for w in ws}
        if not ws:
            sh.line(x_ - 0.9, y_ - 0.9, x_ + 0.9, y_ + 0.9, 0.3)
            sh.line(x_ - 0.9, y_ + 0.9, x_ + 0.9, y_ - 0.9, 0.3)
            sh.text(x_ - 2, y_ + 0.7, "NC", 1.6, INK, "end", op=0.8)
        elif "BGND" in sources:
            sh.line(x_, y_, x_ - 6, y_, 0.4, CYAN)
            gnd_symbol(x_ - 6, y_)
        elif "B5V" in sources:
            flag(x_, y_, "5V B5V*", CYAN, left=True)
        elif any(build_mfg.is_bb(s_) for s_ in sources):
            flag(x_, y_, "3V3 BB 1", INK, left=True)
    # 5V / camera supply notes
    sh.text(tx0 + 20, 48 + th_ + 5, "* display VCC on 5 V only if YOUR board", 1.6, AMBER, "middle")
    sh.text(tx0 + 20, 48 + th_ + 7.6, "has a 3.3 V regulator; else use 3V3", 1.6, AMBER, "middle")
    sh.text(tx0 + 20, 48 + th_ + 22 + 8 * PIN + 12, "camera VCC: 3V3 shown; 5 V from B5V SPARE only", 1.6, AMBER,
            "middle")
    sh.text(tx0 + 20, 48 + th_ + 22 + 8 * PIN + 14.6, "if YOUR board carries its own regulator", 1.6, AMBER,
            "middle")
    # BGND branch to the breadboard GND reference
    wbb = wire(("BGND", "BB"), ("BB17T", "a17"))
    sh.line(sxg + 1.2, 300, 200, 300, 0.3, CYAN)
    sh.rect(200, 298, 22, 4, 0.25, INK, fill=BG, rx=0.6)
    sh.text(211, 300.7, "BB 17T", 1.6, INK, "middle")
    sh.text(224, 300.7, f"GND reference for experiments only · {wlabel(wbb)}", 1.6, INK, op=0.85)
    # breadboard zone
    sh.rect(254, 40, 50, 230, 0.25, INK, dash="2 1.2")
    sh.text(279, 37.5, "BREADBOARD HUB", 2.2, INK, "middle", "bold")
    sh.text(279, 274, "3V3 + low-current signals only", 1.7, INK, "middle")

    # ---------------- rules + legend ----------------
    rules = [
        ("All ESP32-S3 GPIO are 3.3 V logic. No 5 V signal on any GPIO.", AMBER),
        ("No battery current, 5 V or module ground on the breadboard: those run on the soldered B5V / BGND "
         "splices (22 AWG).", AMBER),
        ("Never connect the raw cell to the ESP32 3V3 or 5V pins. The cell only reaches the charger.", AMBER),
        ("The button switches the charger's boost EN, not ESP32 EN. It may not isolate USB power: unplug "
         "RUN before programming (SAFETY.md).", INK),
        ("Verify every label against the silkscreen of YOUR boards before plugging in.", INK),
        ("The I2S amp runs from the B5V splice; its BCLK/LRC/DIN accept 3.3 V logic. Its SD pin is never "
         "wired to a GPIO (the board pulls it to 5 V).", INK),
        ("Nothing here has been wired or powered yet (gate G6). This is the design intent.", INK),
    ]
    yend = notes_box(sh, 485, 30, 89, rules, "POWER RULES")
    lg = yend + 6
    sh.text(485, lg, "LEGEND", 3.0, INK, weight="bold", spacing=0.6)
    sh.line(485, lg + 1.4, 574, lg + 1.4, 0.3)
    items = [("power path (22 AWG, soldered)", CYAN, PW, None), ("signal (26 AWG Dupont)", INK, 0.3, None),
             ("optional wire / part", INK, 0.3, "1.6 1.0")]
    for i, (t, c, wd, da) in enumerate(items):
        yy = lg + 6 + i * 5
        sh.line(485, yy, 497, yy, wd, c, da)
        sh.text(500, yy + 0.7, t, 1.9, c)
    yy = lg + 21
    sh.rect(485, yy - 1.8, 12, 3.6, 0.25, INK, rx=0.6)
    sh.text(491, yy + 0.7, "BB 3T", 1.6, INK, "middle")
    sh.text(500, yy + 0.7, "via breadboard column 3, top strip", 1.9)
    gnd_symbol(491, yy + 3)
    sh.text(500, yy + 7, "to BGND splice (not the breadboard)", 1.9)
    sh.text(485, yy + 14, "#n CC AWG = wire n in hardware/connections.csv,", 1.7, INK, op=0.85)
    sh.text(485, yy + 17, "colour code, gauge. Small numbers = header pin.", 1.7, INK, op=0.85)
    # ---------------- net table (bottom left) ----------------
    tx, ty = 20.0, 322.0
    sh.text(tx, ty, "SIGNAL NETS", 3.0, INK, weight="bold", spacing=0.6)
    hdr = [(0, "NET"), (22, "ESP32"), (40, "J1"), (48, "GOES TO"), (112, "VIA"), (138, "PULL-UP"), (162, "WIRES")]
    for dxc, name in hdr:
        sh.text(tx + dxc, ty + 5, name, 1.9, INK, op=0.7)
    sh.line(tx, ty + 6.4, tx + 230, ty + 6.4, 0.3)
    half_n = (len(nets) + 1) // 2
    for i, n in enumerate(nets):
        colx = tx + (0 if i < half_n else 240)
        if i == half_n:
            for dxc, name in hdr:
                sh.text(colx + dxc, ty + 5, name, 1.9, INK, op=0.7)
            sh.line(colx, ty + 6.4, colx + 104 + 126, ty + 6.4, 0.3)
        yy = ty + 10.5 + (i % half_n) * 3.6
        wl = sorted({int(w["wire"]) for e in [("ESP32", n["src"])] + n["ends"] for w in by_end.get(e, [])})
        pu = ", ".join(f"{r} {conns[r]['value']}" for r in n["res"] if n["src"] != "3V3") or "—"
        row = [(0, n["signal"]), (22, n["src"]), (40, str(pin_no.get(n["src"], ""))),
               (48, ", ".join(f"{'Display' if c == 'TFT' else 'Camera'} {q}" for c, q in n["ends"]) or "—"),
               (112, ", ".join(s_[2:] for s_ in n["strips"]) or "direct"), (138, pu),
               (162, " ".join(f"#{x}" for x in wl))]
        for dxc, txt in row:
            sh.text(colx + dxc, yy, txt[:34], 1.8, INK, op=0.6 if n["optional"] else 1.0)
    sh.furniture(meta | {"scale": "NTS", "units": "schematic"})
    return sh


# =====================================================================================================
def sha(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:10]


def main() -> int:
    p = arc22_params.load()
    if not GLB.exists():
        raise SystemExit(f"{GLB} missing: run bash scripts/rebuild_all.sh first")
    parts = load_parts()
    errs = check_glb(p, parts)
    if errs:
        raise SystemExit("blueprint check failed:\n  " + "\n  ".join(errs))
    meta = {
        "date": datetime.date.today().isoformat(),
        "scale": "1:2",
        "source": f"arc22_params.py {sha(ROOT / 'cad' / 'arc22_params.py')} · ARC22.glb {sha(GLB)} · "
                  f"connections.csv {sha(ROOT / 'hardware' / 'connections.csv')}",
    }
    OUT.mkdir(parents=True, exist_ok=True)
    sheets = [
        ("blueprint_1_general_arrangement", sheet_general(p, parts, meta)),
        ("blueprint_2_exploded", sheet_exploded(p, parts, meta)),
        ("blueprint_3_electrical", sheet_electrical(p, meta)),
    ]
    try:
        import cairosvg
    except ImportError:
        cairosvg = None
        print("skip PNG: pip install -r cad/requirements-blueprint.txt to enable it")
    for name, sh in sheets:
        svg = sh.svg()
        (OUT / f"{name}.svg").write_text(svg, encoding="utf-8")
        if cairosvg:
            cairosvg.svg2png(bytestring=svg.encode(), write_to=str(OUT / f"{name}.png"), output_width=4200)
        print(f"wrote docs/img/blueprint/{name}.svg" + (" + .png" if cairosvg else ""))
    print(f"blueprint: 3 sheets, glb matches parameters, wiring rules pass, "
          f"{len(p.unverified)} of {len(arc22_params.MEASURED)} part sizes still reference values")
    return 0


if __name__ == "__main__":
    sys.exit(main())
