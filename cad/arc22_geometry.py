"""
ARC Field Scanner Mk IV "Loop" geometry library (CadQuery). Imported by build_arc22.py
and the other scripts; it never writes files itself.

Shape (side view, +X toward the camera):     Interior
      ◜‾‾‾‾‾‾‾‾‾‾‾‾‾‾ head ‾‾‾‾‾‾‾‾‾◝         head: display under the top deck,
   ◜ ◟ arc  ┌ deck / touch window ┐ (◉ nose    ESP32 + breadboard on the left wall,
  (         └─────────────────────┘  ◞        camera in the nose
  (  hand opening                  │handle│  handle: 2 x 18650 battery pack
   ◝                               │      │  foot: plain (charger + USB-C moved to the back of the arc)
     ◟_________ bottom bar ________│______│
Every module is modelled as
  hard   - things that physically exist (PCB, glass, lens, parts, headers,
           the plugged-in Dupont housings)           -> nothing may intersect
  field  - reserved air for wires/strain relief/open backs/USB plug
                                                     -> no shell material allowed
  bare   - the only zones where printed supports may touch the part
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import cadquery as cq

V = cq.Vector
PXZ = cq.Plane(origin=(0, 0, 0), xDir=(1, 0, 0), normal=(0, -1, 0))  # local (x,y) = (X,Z)
BIG = 400.0


# ---------------------------------------------------------------------------
# small helpers
# ---------------------------------------------------------------------------
def box(x0, x1, y0, y1, z0, z1) -> cq.Shape:
    x0, x1 = sorted((x0, x1))
    y0, y1 = sorted((y0, y1))
    z0, z1 = sorted((z0, z1))
    return cq.Solid.makeBox(x1 - x0, y1 - y0, z1 - z0, V(x0, y0, z0))


def cyl_x(y, z, r, x0, x1, seam=90.0) -> cq.Shape:
    x0, x1 = sorted((x0, x1))
    c = cq.Solid.makeCylinder(r, x1 - x0, V(x0, y, z), V(1, 0, 0))
    # seam: turn the seam line away from the Y = 0 split plane (a seam lying in the cut plane upsets OCC)
    return c.rotate(V(x0, y, z), V(x1, y, z), seam) if seam else c


def cyl_y(x, z, r, y0, y1) -> cq.Shape:
    y0, y1 = sorted((y0, y1))
    return cq.Solid.makeCylinder(r, y1 - y0, V(x, y0, z), V(0, 1, 0))


def cyl_z(x, y, r, z0, z1) -> cq.Shape:
    z0, z1 = sorted((z0, z1))
    return cq.Solid.makeCylinder(r, z1 - z0, V(x, y, z0), V(0, 0, 1))


def safe_clean(shape):
    try:
        c = shape.clean()
        if c.isValid():
            return c
    except Exception:
        pass
    return shape


def fuse(shapes) -> cq.Shape | None:
    shapes = [s for s in shapes if s is not None]
    if not shapes:
        return None
    out = shapes[0]
    if len(shapes) > 1:
        out = out.fuse(*shapes[1:])
    return safe_clean(out)


def drop_slivers(shape, min_vol=2.0):
    keep = [s for s in shape.Solids() if s.Volume() >= min_vol]
    if not keep:
        return shape
    return keep[0] if len(keep) == 1 else cq.Compound.makeCompound(keep)


def vol(shape) -> float:
    if shape is None:
        return 0.0
    try:
        return abs(shape.Volume())
    except Exception:
        return 0.0


def inter_vol(a, b) -> float:
    if a is None or b is None:
        return 0.0
    ba, bb = a.BoundingBox(), b.BoundingBox()
    if (ba.xmax < bb.xmin or bb.xmax < ba.xmin or ba.ymax < bb.ymin or bb.ymax < ba.ymin
            or ba.zmax < bb.zmin or bb.zmax < ba.zmin):
        return 0.0
    return vol(a.intersect(b))


def halfspace_y(lo, hi) -> cq.Shape:
    return box(-BIG, BIG, lo, hi, -BIG, BIG)


def polyline_tube(points, r) -> cq.Shape:
    parts = []
    for a, b in zip(points[:-1], points[1:]):
        a, b = V(*a), V(*b)
        d = b - a
        parts.append(cq.Solid.makeCylinder(r, d.Length, a, d.normalized()))
    for p in points:
        parts.append(cq.Solid.makeSphere(r, V(*p), angleDegrees1=-90, angleDegrees2=90))
    return fuse(parts)


def rot_y(shape, deg, cx, cz):
    """rotate about an axis parallel to Y through (cx, *, cz); +deg tips +Z toward +X"""
    return shape.rotate(V(cx, 0, cz), V(cx, 1, cz), deg)


def rounded(w: cq.Workplane, r):
    return w.offset2D(-r, "arc").offset2D(r, "arc") if r > 0.2 else w


def poly(pts):
    return cq.Workplane(PXZ).polyline(pts).close()


def ext(w, half):
    return w.extrude(half, both=True).val()


FILLET_LOG: list[str] = []  # every side fillet that could not be made at full radius


def fillet_side_edges(s, r, tag="", arcs_only=False):
    """round the edges on the two side faces (|Y| max) — gives the pillowed look.
    Tries all side edges, then only the arcs (open ends are always buried in a
    neighbouring member), then smaller radii. Anything short of the full radius
    is logged in FILLET_LOG and fails the build check (a sharp cavity edge under
    a rounded skin would leave a paper-thin wall)."""
    if r <= 0.2:
        return s
    bb = s.BoundingBox()
    es = [e for e in s.Edges() if abs(abs(e.Center().y) - bb.ymax) < 0.05]
    arcs = [e for e in es if e.geomType() == "CIRCLE"]
    for rr in (r, r * 0.8, r * 0.6):
        for edges in ((arcs,) if arcs_only else (es, arcs)):
            try:
                out = s.fillet(rr, edges)
                if out.isValid():
                    if rr < r:
                        FILLET_LOG.append(f"{tag}: radius {rr:.2f} instead of {r:.2f}")
                    return out
            except Exception:
                pass
    FILLET_LOG.append(f"{tag}: side fillet r{r:.2f} FAILED (sharp edge)")
    return s


# ---------------------------------------------------------------------------
# outer form: four members, each offset by d (d=0 outer skin, d=-WALL cavity)
# ---------------------------------------------------------------------------
def member(pts, w, r, fr, d, tag):
    wp = rounded(poly(pts), r)
    if d:
        wp = wp.offset2D(d, "arc")
    return fillet_side_edges(ext(wp, w / 2 + d), fr + d, tag)


def head_pts(p):
    return [(p.HEAD_X0, p.HEAD_Z0), (p.HEAD_X0, p.HEAD_Z1), (p.HEAD_X1, p.HEAD_Z1),
            (p.HEAD_X1, p.HEAD_Z0 + p.HEAD_CHAMFER_Z), (p.HEAD_X1 - p.HEAD_CHAMFER_X, p.HEAD_Z0)]


def m_head(p, d=0.0):
    return member(head_pts(p), p.HEAD_W, p.HEAD_R, p.HEAD_SIDE_R, d, f"head d={d}")


def arc_2d(p, d=0.0):
    o = cq.Workplane(PXZ).center(p.CO_X, p.CO_Z).circle(p.RO + d).extrude(BIG / 2, both=True).val()
    i = cq.Workplane(PXZ).center(p.CI_X, p.CI_Z).circle(p.RI - d).extrude(BIG / 2, both=True).val()
    # the cavity ends one wall short of the skin, so the buried end face is never paper-thin
    return o.cut(i).intersect(box(-BIG, p.ARC_XCUT + min(d, 0.0), -BIG, BIG, -BIG, BIG))


def m_arc(p, d=0.0):
    s = arc_2d(p, d).intersect(box(-BIG, BIG, -(p.ARC_W / 2 + d), p.ARC_W / 2 + d, -BIG, BIG))
    # arcs only at every offset: the end faces are buried in the head / bar
    return fillet_side_edges(s, p.ARC_R + d, f"arc d={d}", arcs_only=True)


def grip_frame(p):
    bx, bz, tx, tz = p.GRIP_BOT_X, p.GRIP_BOT_Z, p.GRIP_TOP_X, p.GRIP_TOP_Z
    ang = math.atan2(tx - bx, tz - bz)
    ux, uz = math.sin(ang), math.cos(ang)  # up the handle
    nx, nz = uz, -ux  # toward the front
    return bx, bz, tx, tz, ux, uz, nx, nz


def m_grip(p, d=0.0):
    bx, bz, tx, tz, ux, uz, nx, nz = grip_frame(p)
    hd, e = p.GRIP_DEPTH / 2 + d, p.GRIP_EXT + d  # exact offset at the buried ends too
    pts = [(bx - nx * hd - ux * e, bz - nz * hd - uz * e), (tx - nx * hd + ux * e, tz - nz * hd + uz * e),
           (tx + nx * hd + ux * e, tz + nz * hd + uz * e), (bx + nx * hd - ux * e, bz + nz * hd - uz * e)]
    s = ext(rounded(poly(pts), p.GRIP_PROFILE_R + d), p.GRIP_W / 2 + d)
    return fillet_side_edges(s, p.GRIP_R + d, f"grip d={d}")


def m_bar(p, d=0.0):
    pts = [(p.BAR_X0, p.BAR_Z0), (p.BAR_X1, p.BAR_Z0), (p.BAR_X1, p.BAR_Z1), (p.BAR_X0, p.BAR_Z1)]
    return member(pts, p.BAR_W, p.BAR_PROFILE_R, p.BAR_R, d, f"bar d={d}")


def head_panel(p, inset):
    return rounded(poly(head_pts(p)), p.HEAD_R).offset2D(-inset, "arc")


def window_rect(p):
    """touch window (X centre, Y centre, length along X, width along Y)"""
    return (p.DISP_CX + p.DISP_ACTIVE_OFF_Z, p.DISP_ACTIVE_OFF_Y,
            p.DISP_ACTIVE_H + 2 * p.WINDOW_MARGIN, p.DISP_ACTIVE_W + 2 * p.WINDOW_MARGIN)


def rrect_z(cx, cy, lx, ly, r, z0, z1):
    wp = cq.Workplane("XY", origin=(0, 0, z0)).center(cx, cy).rect(lx - 2 * r, ly - 2 * r)
    return wp.offset2D(r).extrude(z1 - z0).val() if r > 0 else wp.extrude(z1 - z0).val()


def addons(p) -> list:
    """Outer-only relief: the walls get thicker, never thinner. Raised armour plates on the arc,
    raised side panels on the head, the raised rim round the screen."""
    out = []
    o = cq.Workplane(PXZ).center(p.CO_X, p.CO_Z).circle(p.RO - p.ARMOUR_BAND).extrude(BIG / 2, both=True).val()
    i = cq.Workplane(PXZ).center(p.CI_X, p.CI_Z).circle(p.RI + p.ARMOUR_BAND).extrude(BIG / 2, both=True).val()
    band = o.cut(i).intersect(box(-BIG, 80, -BIG, BIG, 26, 214))
    for sy in (1, -1):
        y0, y1 = sorted((sy * (p.ARC_W / 2 - 6.0), sy * (p.ARC_W / 2 + p.ARMOUR_RAISE)))
        out.append(band.intersect(box(-BIG, BIG, y0, y1, -BIG, BIG)))
    pnl = ext(head_panel(p, p.PANEL_INSET), BIG / 2).cut(box(-BIG, p.PANEL_X0, -BIG, BIG, -BIG, BIG))
    for sy in (1, -1):
        y0, y1 = sorted((sy * (p.HEAD_W / 2 - 12.0), sy * (p.HEAD_W / 2 + p.PANEL_RAISE)))
        out.append(pnl.intersect(box(-BIG, BIG, y0, y1, -BIG, BIG)))
    wx, wy, wl, ww = window_rect(p)
    m = p.BEZEL_W + p.DECK_RIM_W
    out.append(rrect_z(wx, wy, wl + 2 * m, ww + 2 * m, 6.0, p.HEAD_Z1 - 8.0, p.HEAD_Z1 + p.DECK_RIM_RAISE))
    return [s for s in out if s is not None and vol(s) > 0.01]


def body(p, d=0.0, relief=True) -> cq.Shape:
    """Solid enclosed by the skin offset by d (d=0 outer, d=-WALL cavity). Relief only on the outside."""
    parts = [m_arc(p, d), m_head(p, d), m_grip(p, d), m_bar(p, d)]
    if d >= 0 and relief:
        parts += addons(p)
    out = parts[0].fuse(*parts[1:])
    return safe_clean(out)


def finger_opening_2d(p) -> cq.Shape:
    """The hand opening of the loop, extruded through: must never touch the cavity."""
    inner = cq.Workplane(PXZ).center(p.CI_X, p.CI_Z).circle(p.RI - 3).extrude(BIG / 2, both=True).val()
    return inner.intersect(box(-BIG, p.GRIP_X0 - 3, -BIG / 2, BIG / 2, p.BAR_Z1 + 3, p.HEAD_Z0 - 3))


# ---------------------------------------------------------------------------
# modules
# ---------------------------------------------------------------------------
@dataclass
class Module:
    name: str
    hard: dict = field(default_factory=dict)
    fields: dict = field(default_factory=dict)
    bare: dict = field(default_factory=dict)
    insert_shell: str = "LEFT"
    insert_path: list = field(default_factory=lambda: [(0.0, 80.0, 0.0), (0.0, 0.0, 0.0)])

    def hard_all(self):
        return fuse(list(self.hard.values()))

    def field_all(self):
        return fuse(list(self.fields.values()))


def display(p) -> Module:
    """Glass up under the top deck; long side along X; 14-pin header at the rear end, pins down."""
    m = Module("display")
    W = p.DISP_PCB_W
    x0, x1, cx = p.DISP_X0, p.DISP_X1, p.DISP_CX
    zt, zb = p.DISP_PCB_TOP_Z, p.DISP_PCB_BOT_Z
    m.hard["pcb"] = box(x0, x1, -W / 2, W / 2, zb, zt)
    gx = cx + p.DISP_GLASS_OFF_Z
    m.hard["glass"] = box(gx - p.DISP_GLASS_H / 2, gx + p.DISP_GLASS_H / 2, -p.DISP_GLASS_W / 2,
                          p.DISP_GLASS_W / 2, zt, p.DISP_GLASS_TOP_Z)
    m.hard["back_parts"] = box(x0 + p.DISP_BARE_END_HDR, x1 - p.DISP_BARE_END_FAR, -W / 2 + p.DISP_BARE_SIDE,
                               W / 2 - p.DISP_BARE_SIDE, zb - p.DISP_BACK_POP, zb)
    hx = x0 + p.DISP_HDR_INSET
    hl = p.DISP_HDR_PINS * 2.54
    m.hard["header"] = box(hx - 1.27, hx + 1.27, -hl / 2, hl / 2, zb - p.DISP_HDR_SPACER - 6.0, zb)
    m.hard["plugs"] = box(hx - p.DUPONT_HOUSING_W / 2, hx + p.DUPONT_HOUSING_W / 2, -hl / 2 - 0.3, hl / 2 + 0.3,
                          zb - p.PLUG_DEPTH, zb - p.DISP_HDR_SPACER)
    near = p.PLUG_DEPTH + p.WIRE_STRAIGHT_EXIT
    m.fields["hdr_wires_near"] = box(hx - 4.0, hx + 4.0, -hl / 2 - 2, hl / 2 + 2, zb - near, zb - p.DISP_HDR_SPACER)
    m.fields["hdr_wires_bend"] = box(hx - 4.0, hx + p.WIRE_BEND_R + 8.0, -hl / 2 - 2, hl / 2 + 2,
                                     zb - p.WIRE_FIELD, zb - near)
    m.fields["open_back"] = box(x0 + p.DISP_BARE_END_HDR, x1 - p.DISP_BARE_END_FAR, -W / 2 + p.DISP_BARE_SIDE,
                                W / 2 - p.DISP_BARE_SIDE, zb - p.DISP_BACK_POP - 1.5, zb)
    m.fields["glass_air"] = box(gx - p.DISP_GLASS_H / 2 - 0.3, gx + p.DISP_GLASS_H / 2 + 0.3,
                                -p.DISP_GLASS_W / 2 - 0.3, p.DISP_GLASS_W / 2 + 0.3, zt, p.HEAD_IN_TOP)
    return m


def camera(p) -> Module:
    """Behind the lens dish in the nose, looking +X. Header on the bottom edge, plugs pointing back;
    the bundle runs back along the head floor to the breadboard."""
    m = Module("camera")
    W, H = p.CAM_PCB_W, p.CAM_PCB_H
    cf, cb = p.CAM_PCB_FRONT_X, p.CAM_PCB_BACK_X
    cz = p.CAM_PCB_CZ
    zb, zt = cz - H / 2, cz + H / 2
    ay, az = p.CAM_OPT_OFF_Y, p.CAM_AXIS_Z
    m.hard["pcb"] = box(cb, cf, -W / 2, W / 2, zb, zt)
    hold_l = p.CAM_LENS_PROJ * 0.55
    s = p.CAM_HOLDER_SQ / 2
    m.hard["holder"] = box(cf, cf + hold_l, ay - s, ay + s, az - s, az + s)
    m.hard["lens"] = cyl_x(ay, az, p.CAM_LENS_D / 2, cf + hold_l - 0.1, p.CAM_LENS_FRONT_X)
    bc = p.CAM_BARE_CORNER
    m.hard["back_parts"] = box(cb - p.CAM_BACK_POP, cb, -W / 2 + bc, W / 2 - bc, zb + bc, zt - bc)
    hz = zb + p.CAM_HDR_INSET
    hl = p.CAM_HDR_PINS * 2.54
    m.hard["header"] = box(cb - 2.5 - 6.0, cb, -hl / 2, hl / 2, hz - 1.27, hz + 1.27)
    m.hard["plugs"] = box(cb - p.PLUG_DEPTH, cb - 2.5, -hl / 2 - 0.3, hl / 2 + 0.3,
                          hz - p.DUPONT_HOUSING_W / 2, hz + p.DUPONT_HOUSING_W / 2)
    near = p.PLUG_DEPTH + p.WIRE_STRAIGHT_EXIT
    m.fields["wires_back_near"] = box(cb - near, cb - 2.5, -hl / 2 - 2, hl / 2 + 2, zb - 1.0, hz + 4.0)
    m.fields["wires_back_bend"] = box(cb - p.WIRE_FIELD, cb - near, -hl / 2 - 2, hl / 2 + 2, zb - 1.0, hz + 14.0)
    m.fields["open_back"] = box(cb - p.CAM_BACK_POP - 1.5, cb, -W / 2 + bc, W / 2 - bc, zb + bc, zt - bc)
    m.fields["lens_air"] = cyl_x(ay, az, p.CAM_LENS_D / 2 + p.LENS_RADIAL_GAP - 0.05, cf + hold_l,
                                 p.APEX_X + 3)
    return m


def _esp_place(shape, p):
    """local ESP frame (board length along +X from 0, width along Z centred on 0) -> standing on end:
    local +X (antenna end) -> +Z, local -X (USB end) -> down through the head floor."""
    return rot_y(shape, -90.0, 0.0, 0.0).translate(V(p.ESP_XC, 0, p.ESP_Z0))


def esp32(p) -> Module:
    """Left head wall, standing on end: component side to the wall, headers +Y, USB-C pointing DOWN
    through the head floor (programming port under the head, inside the hand loop)."""
    m = Module("esp32")
    x0, x1, cz, W = 0.0, p.ESP_L, 0.0, p.ESP_W
    tf, bk = p.ESP_TOP_FACE_Y, p.ESP_BACK_FACE_Y
    zb, zt = cz - W / 2, cz + W / 2
    bc = p.ESP_BARE_CORNER
    loc_h, loc_f = {}, {}
    loc_h["pcb"] = box(x0, x1, tf, bk, zb, zt)
    loc_h["top_parts"] = box(x0, x1 - bc, tf - p.ESP_TOP_POP, tf, zb + 0.5, zt - 0.5)
    loc_h["top_parts_mid"] = box(x0, x1, tf - p.ESP_TOP_POP, tf, zb + bc, zt - bc)
    us = p.ESP_USB_HALF_SPAN
    loc_h["usb"] = box(x0 - p.ESP_USB_PROJ, x0 + 7.5, tf - 3.3, tf, cz - us, cz + us)
    hx, hl = p.ESP_L / 2 + p.ESP_HDR_OFF_X, p.ESP_HDR_LEN
    for side, zr in (("lo", zb + 1.27), ("hi", zt - 1.27)):
        loc_h[f"header_{side}"] = box(hx - hl / 2, hx + hl / 2, bk, bk + p.ESP_HDR_SPACER + 6.0, zr - 1.27, zr + 1.27)
        loc_h[f"plugs_{side}"] = box(hx - hl / 2 - 0.3, hx + hl / 2 + 0.3, bk + p.ESP_HDR_SPACER,
                                     bk + p.ESP_HDR_SPACER + p.DUPONT_HOUSING_L,
                                     zr - p.DUPONT_HOUSING_W / 2, zr + p.DUPONT_HOUSING_W / 2)
    near = p.ESP_HDR_SPACER + p.DUPONT_HOUSING_L + p.WIRE_STRAIGHT_EXIT
    wf = near + p.WIRE_BEND_R + p.WIRE_STRAIN
    for side, zr in (("lo", zb + 1.27), ("hi", zt - 1.27)):
        loc_f[f"wires_near_{side}"] = box(hx - hl / 2 - 2, hx + hl / 2 + 2, bk + p.ESP_HDR_SPACER, bk + near,
                                          zr - 3.0, zr + 3.0)
    # bundles leave +Y, then turn along the wall toward the breadboard
    loc_f["wires_bend"] = box(hx - hl / 2 - 5, hx + hl / 2 + 5, bk + near, bk + wf, zb - 0.5, zt + 0.5)
    uy = tf - 1.65
    pz = max(us - p.USB_PLUG_W / 2 + 0.5, 0.0)
    loc_f["prog_usb"] = box(x0 - p.ESP_USB_PROJ - p.PROG_CORRIDOR_L, x0 - p.ESP_USB_PROJ,
                            uy - p.USB_PLUG_T / 2, uy + p.USB_PLUG_T / 2,
                            cz - pz - p.USB_PLUG_W / 2, cz + pz + p.USB_PLUG_W / 2)
    m.hard = {k: _esp_place(v, p) for k, v in loc_h.items()}
    m.fields = {k: _esp_place(v, p) for k, v in loc_f.items()}
    return m


def esp_usb_span(p):
    """(x centre, y centre, length along X, width along Y) of the programming plug corridor"""
    us = p.ESP_USB_HALF_SPAN
    pz = max(us - p.USB_PLUG_W / 2 + 0.5, 0.0)
    return p.ESP_XC, p.ESP_TOP_FACE_Y - 1.65, 2 * pz + p.USB_PLUG_W, p.USB_PLUG_T


def breadboard(p) -> Module:
    """SYB-170 mini breadboard on the left wall, holes facing +Y (toward the open seam)."""
    m = Module("breadboard")
    wall = -p.INNER_SIDE_Y
    m.hard["board"] = box(p.BB_X0, p.BB_X1, wall + 0.2, p.BB_FACE_Y, p.BB_Z0, p.BB_Z1)
    m.hard["jumpers"] = box(p.BB_X0 + 1.0, p.BB_X1 - 1.0, p.BB_FACE_Y, p.BB_FACE_Y + p.JUMPER_MALE_L,
                            p.BB_Z0 + 2.0, p.BB_Z1 - 2.0)
    m.fields["jumper_bend"] = box(p.BB_X0 - 2, p.BB_X1 + 2, p.BB_FACE_Y + p.JUMPER_MALE_L,
                                  p.BB_FACE_Y + p.JUMPER_MALE_L + p.WIRE_STRAIGHT_EXIT + p.WIRE_BEND_R,
                                  p.BB_Z0, p.BB_Z1)
    return m


def battery_pack(p, grow=0.0):
    """The 2 x 18650 pack: two cells side by side in one wrap (a stadium-section prism)."""
    cx, cz = p.BAT_CX, p.BAT_CZ
    r = p.BAT_T / 2 + grow
    dx = p.BAT_W / 2 - p.BAT_T / 2
    L = p.BAT_L + 2 * grow
    s = fuse([cyl_z(cx - dx, 0, r, cz - L / 2, cz + L / 2), cyl_z(cx + dx, 0, r, cz - L / 2, cz + L / 2),
              box(cx - dx, cx + dx, -r, r, cz - L / 2, cz + L / 2)])
    return rot_y(s, p.GRIP_RAKE, cx, cz)


def battery(p) -> Module:
    m = Module("battery")
    cx, cz = p.BAT_CX, p.BAT_CZ
    m.hard["pack"] = battery_pack(p)
    leads = box(cx - p.BAT_W / 2 + 3, cx + p.BAT_W / 2 - 3, -p.BAT_T / 2, p.BAT_T / 2,
                cz - p.BAT_L / 2 - 14, cz - p.BAT_L / 2 - p.FOAM_T - 0.2)
    m.fields["leads"] = rot_y(leads, p.GRIP_RAKE, cx, cz)
    return m


def charger(p) -> Module:
    """Flat in the back of the arc, below screw S2; USB-C faces the BACK (-X), toward the user."""
    m = Module("charger")
    x0, x1, z0, cy = p.CHG_X0, p.CHG_X1, p.CHG_Z0, p.CHG_CY
    bc = p.CHG_BARE_CORNER
    m.hard["pcb"] = box(x0, x1, cy - p.CHG_W / 2, cy + p.CHG_W / 2, z0, z0 + 1.6)
    for nm, zz in (("top", (z0 + 1.6, z0 + p.CHG_H)), ("bottom", (z0 - 1.5, z0))):
        m.hard[f"parts_{nm}"] = box(x0, x1 - bc, cy - p.CHG_W / 2, cy + p.CHG_W / 2, *zz).fuse(
            box(x0, x1, cy - p.CHG_W / 2 + bc, cy + p.CHG_W / 2 - bc, *zz))
    uy, uz = cy + p.CHG_USB_OFF_Y, z0 + 1.6 + 1.65
    m.hard["usb_c"] = box(x0 - 0.6, x0 + 7.4, uy - 4.5, uy + 4.5, z0 + 1.6, z0 + 1.6 + 3.3)
    m.fields["wires"] = box(x1 + p.EDGE_GAP + 2.3, x1 + 14, cy - p.CHG_W / 2 - 1, cy + p.CHG_W / 2 + 1,
                            z0 - 1.5, z0 + p.CHG_H + 4)
    m.fields["plug_overmold_air"] = box(-40.0, x0 - 0.6, uy - p.USB_PLUG_W / 2, uy + p.USB_PLUG_W / 2,
                                        uz - p.USB_PLUG_T / 2, uz + p.USB_PLUG_T / 2)
    return m


def charger_usb(p):
    return p.CHG_CY + p.CHG_USB_OFF_Y, p.CHG_Z0 + 1.6 + 1.65


def button(p) -> Module:
    """12 mm latching button through the left side of the head, by the arc."""
    m = Module("button")
    wy = -p.INNER_SIDE_Y
    m.hard["body"] = cyl_y(p.BTN_X, p.BTN_Z, p.BTN_BODY_D / 2, wy, wy + p.BTN_DEPTH)
    m.hard["cap"] = cyl_y(p.BTN_X, p.BTN_Z, p.BTN_HOLE_D / 2 - 0.4, -p.HEAD_W / 2 - 2.0, wy)
    m.fields["leads"] = box(p.BTN_X - 8, p.BTN_X + 8, wy + p.BTN_DEPTH, wy + p.BTN_DEPTH + 8,
                            p.BTN_Z - 8, p.BTN_Z + 8)
    return m


def scan_button(p) -> Module:
    """12 mm MOMENTARY button on the left side of the handle top: the right thumb rests on it (a
    push-to-talk key, not a trigger). Scanning runs only while it is held. It goes in from OUTSIDE
    through the hole; the panel nut is run down from inside (its turning space is a reserved field)."""
    m = Module("scan_button", insert_path=[(0.0, -40.0, 0.0), (0.0, 0.0, 0.0)])
    wy, x, z = p.SBTN_WALL_Y, p.SBTN_X, p.SBTN_Z
    seat = -p.GRIP_W / 2 + p.SBTN_SEAT
    r_thr = p.SBTN_HOLE_D / 2 - 0.4
    m.hard["cap"] = cyl_y(x, z, r_thr, seat, wy)
    m.hard["body"] = cyl_y(x, z, r_thr, wy, wy + p.SBTN_DEPTH)
    m.hard["bezel"] = cyl_y(x, z, p.SBTN_BEZEL_D / 2, seat - 2.0, seat)
    m.fields["nut_turn"] = cyl_y(x, z, p.SBTN_BODY_D / 2 + 1.0, wy, wy + 3.5)
    m.fields["leads"] = box(x - 7, x + 7, wy + p.SBTN_DEPTH, wy + p.SBTN_DEPTH + 6, z - 7, z + 7)
    return m


def speaker(p) -> Module:
    """28 mm speaker face-down on a foam gasket behind the grille in the right head panel."""
    m = Module("speaker", insert_shell="RIGHT", insert_path=[(0.0, -60.0, 0.0), (0.0, 0.0, 0.0)])
    y1 = p.SPK_FACE_Y
    m.hard["cone"] = cyl_y(p.SPK_X, p.SPK_Z, p.SPK_D / 2, y1 - p.SPK_T, y1)
    m.fields["leads"] = box(p.SPK_X - p.SPK_D / 2 - 6, p.SPK_X - 4, y1 - p.SPK_T - 6, y1 - p.SPK_T,
                            p.SPK_Z - 10, p.SPK_Z + 2)
    return m


def amp(p) -> Module:
    """MAX98357A I2S amp board flat on the right head wall (foam pad), header row along its top
    edge with the jumpers standing toward the seam, speaker terminal along the bottom edge."""
    m = Module("amp", insert_shell="RIGHT", insert_path=[(0.0, -60.0, 0.0), (0.0, 0.0, 0.0)])
    x0, x1, z0, z1 = p.AMP_X0, p.AMP_X1, p.AMP_Z0, p.AMP_Z1
    y0, y1 = p.AMP_PCB_Y0, p.AMP_PCB_Y1
    m.hard["pcb"] = box(x0, x1, y0, y1, z0, z1)
    m.hard["parts"] = box(x0 + 2, x1 - 2, y0 - p.AMP_PARTS_T, y0, z0 + p.AMP_TERM_D + 0.5, z1 - 3.5)
    xc = (x0 + x1) / 2
    m.hard["terminal"] = box(xc - p.AMP_TERM_W / 2, xc + p.AMP_TERM_W / 2, y0 - p.AMP_TERM_H, y0,
                             z0, z0 + p.AMP_TERM_D)
    hz = z1 - 1.5
    hl = 7 * 2.54
    m.hard["jumpers"] = box(xc - hl / 2 - 0.3, xc + hl / 2 + 0.3, y0 - p.PLUG_DEPTH, y0, hz - 1.6, hz + 1.6)
    m.fields["jumper_bend"] = box(xc - hl / 2 - 2, xc + hl / 2 + 2, y0 - p.PLUG_DEPTH - p.WIRE_STRAIGHT_EXIT - p.WIRE_BEND_R,
                                  y0 - p.PLUG_DEPTH, hz - 4, hz + 4)
    m.fields["speaker_leads"] = box(xc - 6, xc + 6, y0 - p.AMP_TERM_H - 5, y0 - p.AMP_TERM_H, z0 - 1, z0 + p.AMP_TERM_D)
    return m


def modules(p) -> dict[str, Module]:
    return {m.name: m for m in (display(p), camera(p), esp32(p), breadboard(p), battery(p), charger(p), button(p),
                                scan_button(p), speaker(p), amp(p))}


# ---------------------------------------------------------------------------
# retention features (gentle: foam-lined slots, pads, lay-in clips, ribs).
# Every feature reaches into the wall and is clipped to the outer skin later.
# ---------------------------------------------------------------------------
def display_slots(p) -> list:
    """Four corner slots hanging from the top wall: upper jaw on the bare PCB margin outside the
    glass, lower jaw under the bare back corner, side + end stops; open toward the seam."""
    out = []
    W = p.DISP_PCB_W
    zt, zb = p.DISP_PCB_TOP_Z, p.DISP_PCB_BOT_Z
    g = p.FOAM_T + p.SLOT_EXTRA / 2
    stop = 2.0
    gx = p.DISP_CX + p.DISP_GLASS_OFF_Z
    glass = box(gx - p.DISP_GLASS_H / 2 - 0.3, gx + p.DISP_GLASS_H / 2 + 0.3, -p.DISP_GLASS_W / 2 - 0.3,
                p.DISP_GLASS_W / 2 + 0.3, zt, p.HEAD_IN_TOP + 1)
    for sy in (-1, 1):
        ey = sy * W / 2
        for sx, edge, blen in ((-1, p.DISP_X0, p.DISP_BARE_END_HDR), (1, p.DISP_X1, p.DISP_BARE_END_FAR)):
            blk = box(edge + sx * (p.EDGE_GAP + stop), edge - sx * blen,
                      ey + sy * (p.EDGE_GAP + stop), ey - sy * p.DISP_BARE_SIDE,
                      zb - g - p.JAW_T, p.HEAD_IN_TOP + 1.0)
            slot = box(edge + sx * p.EDGE_GAP, -sx * BIG, ey + sy * p.EDGE_GAP, -sy * BIG, zb - g, zt + g)
            out.append(blk.cut(slot).cut(glass))
    return out


def camera_slots(p) -> list:
    out = []
    W, H = p.CAM_PCB_W, p.CAM_PCB_H
    cf, cb = p.CAM_PCB_FRONT_X, p.CAM_PCB_BACK_X
    cz = p.CAM_PCB_CZ
    g = p.FOAM_T + p.SLOT_EXTRA / 2
    bc = p.CAM_BARE_CORNER
    stop = 1.8
    hl = p.CAM_HDR_PINS * 2.54
    for sy in (-1, 1):
        ey = sy * W / 2
        for sz in (-1, 1):
            ez = cz + sz * H / 2
            xb = cb - g - p.JAW_T if sz > 0 else cb - g
            blk = box(xb, BIG, ey + sy * (p.EDGE_GAP + stop), ey - sy * bc,
                      ez + sz * (p.EDGE_GAP + stop), ez - sz * bc)
            slot = box(cb - g, cf + g, ey + sy * p.EDGE_GAP, -sy * BIG, ez + sz * p.EDGE_GAP, -sz * BIG)
            blk = blk.cut(slot)
            if sz < 0:  # keep the header and its plugs free
                blk = blk.cut(box(cb - 20, cf + g, -hl / 2 - 1.0, hl / 2 + 1.0, ez - 20, ez + bc + 1))
                blk = blk.cut(box(cb - 20, BIG, -hl / 2 - 1.0, hl / 2 + 1.0, ez - 20, ez - p.EDGE_GAP))
            out.append(blk)
    return out


def nose_plate(p):
    """Thickens the nose behind the lens dish so the dish recess still leaves a full wall."""
    x_in = p.DISH_FACE_X - p.WALL
    return cyl_x(0, p.CAM_AXIS_Z, p.NOSE_DISH_R + p.WALL, x_in, p.APEX_X + 1)


def esp32_supports(p) -> tuple[list, list]:
    """Antenna end (top): component-side pads on the bare corners + end stops. USB end (bottom):
    no pads (connectors + buttons); a small end tab outside the USB/plug span. Lay-in snap
    clips at all four corners on the long edges, beyond the header ends."""
    out, clips = [], []
    wall_y = -p.INNER_SIDE_Y - 8.0  # reaches into the (curved) wall; clipped to the skin later
    tf, bk = p.ESP_TOP_FACE_Y, p.ESP_BACK_FACE_Y
    bc = p.ESP_BARE_CORNER
    W = p.ESP_W
    for sx, ex in ((-1, 0.0), (1, p.ESP_L)):
        for sz in (-1, 1):
            ez = sz * W / 2
            if sx > 0:  # antenna end: pads + end stops
                pc = bc - p.BARE_MARGIN  # pad stays clear of the parts even with the board shifted by its play
                out.append(box(ex, ex - sx * pc, wall_y, tf - p.FOAM_T, ez, ez - sz * pc))
                out.append(box(ex + sx * p.EDGE_GAP, ex + sx * (p.EDGE_GAP + 1.8), wall_y, bk - 0.2, ez, ez - sz * bc))
            cz0 = ez + sz * p.EDGE_GAP
            beam = box(ex - sx * 0.5, ex - sx * (bc - 0.3), wall_y, bk + 1.6, cz0, cz0 + sz * p.CLIP_T)
            xa, xb = sorted((ex - sx * 0.5, ex - sx * (bc - 0.3)))
            z_in = ez - sz * p.CLIP_HOOK
            pts = [(bk + 0.15, cz0), (bk + 0.15, z_in), (bk + 0.9, z_in), (bk + 2.1, cz0)]
            hook = cq.Workplane("YZ", origin=(xa, 0, 0)).polyline(pts).close().extrude(xb - xa).val()
            out += [beam, hook]
            clips.append(hook)
            if sx < 0:  # USB end tab outside the connector / plug span
                z_tab = max(p.ESP_USB_HALF_SPAN, p.USB_PLUG_W / 2 + max(p.ESP_USB_HALF_SPAN - p.USB_PLUG_W / 2 + 0.5, 0)) + 0.3
                if z_tab < W / 2 - 0.3:
                    arm = box(ex - sx * 0.5, ex + sx * (p.EDGE_GAP + 1.6), tf - 0.2, bk + 1.6, cz0, cz0 + sz * p.CLIP_T)
                    tab = box(ex + sx * p.EDGE_GAP, ex + sx * (p.EDGE_GAP + 1.6), tf - 0.2, bk + 1.6,
                              sz * z_tab, cz0 + sz * 0.01)
                    out.append(arm.fuse(tab))
    return [_esp_place(s, p) for s in out], [_esp_place(s, p) for s in clips]


def breadboard_frame(p) -> list:
    """Flat pad on the wall for the adhesive back + a lay-in ledge, end stops and two top tabs."""
    wall = -p.INNER_SIDE_Y - 0.3
    x0, x1, z0, z1 = p.BB_X0, p.BB_X1, p.BB_Z0, p.BB_Z1
    g = 0.3
    t = 2.0
    out = [
        box(x0 - g - t, x1 + g + t, wall, -p.INNER_SIDE_Y + 0.2, z0 - g - t, z1 + g + t),  # flat pad
        box(x0 - g - t, x1 + g + t, wall, p.BB_FACE_Y - 1.0, z0 - g - t, z0 - g),  # ledge under it
        box(x0 - g - t, x0 - g, wall, p.BB_FACE_Y - 1.0, z0 - g, z0 + 10),  # end stops
        box(x1 + g, x1 + g + t, wall, p.BB_FACE_Y - 1.0, z0 - g, z0 + 10),
    ]
    for xc in (x0 + 8, x1 - 8):  # top tabs that lap 1 mm over the board edge
        out.append(box(xc - 3, xc + 3, wall, p.BB_FACE_Y - 0.2, z1 + g, z1 + g + t))
    return out


def grip_ribs(p, cav) -> list:
    """Foam-lined ribs that cradle the battery pack in the handle (horizontal slices of the cavity)."""
    out = []
    pack = battery(p).hard["pack"]
    bb = pack.BoundingBox()
    g = p.FOAM_T + 0.1
    # straight-sided cut-out (no undercut): the RIGHT half of each rib must lift straight off
    bx_, bz_ = p.BAT_CX, p.BAT_CZ
    grown = rot_y(box(bx_ - p.BAT_W / 2 - g, bx_ + p.BAT_W / 2 + g, -p.BAT_T / 2 - g, p.BAT_T / 2 + g,
                      bz_ - p.BAT_L / 2 - g, bz_ + p.BAT_L / 2 + g), p.GRIP_RAKE, bx_, bz_)
    grip_only = box(p.GRIP_X0 - 4, p.GRIP_X1 + 4, -BIG, BIG, p.BAR_Z1 + 1, p.HEAD_Z0 - 1)
    for zc in (bb.zmin + 6, (bb.zmin + bb.zmax) / 2, bb.zmax - 6):
        sl = cav.intersect(box(-BIG, BIG, -BIG, BIG, zc - 1.2, zc + 1.2)).intersect(grip_only)
        rib = sl.cut(grown)
        # keep a wire channel open on the +Y side (power trunk)
        rib = rib.cut(box(-BIG, BIG, p.BAT_T / 2 + g, BIG, -BIG, BIG))
        out.append(rib)
        # RIGHT-shell stop on the same slice: holds the pack against the left ribs when the halves close.
        # Front part only (X >= BAT_STOP_X0), so the power trunk behind the pack stays open.
        stop = sl.cut(grown).intersect(box(p.BAT_STOP_X0, BIG, p.BAT_T / 2 + g, BIG, -BIG, BIG))
        out.append(stop)
    # floor stop under the pack (LEFT half only: always tied to the wall)
    zf = bb.zmin - g
    sl = cav.intersect(box(-BIG, BIG, -BIG, BIG, zf - 2.4, zf)).intersect(grip_only)
    floor = sl.cut(box(-BIG, BIG, 0.0, BIG, -BIG, BIG))
    out.append(floor.cut(battery(p).fields["leads"]))
    # top stop over the pack (LEFT half only), so it cannot slide up the handle
    zt = bb.zmax + g
    sl = cav.intersect(box(-BIG, BIG, -BIG, BIG, zt, zt + 2.4)).intersect(grip_only)
    out.append(sl.cut(box(-BIG, BIG, 0.0, BIG, -BIG, BIG)))
    return out


def audio_mounts(p) -> list:
    """RIGHT-wall retention: a ring round the speaker (with a lead notch) and four corner brackets
    round the amp board. Both sit ON the inner wall; the board and speaker are stuck down with foam."""
    out = []
    w = p.INNER_SIDE_Y
    g, t = p.EDGE_GAP, p.FENCE_T
    r0 = p.SPK_D / 2 + g
    ring = cyl_y(p.SPK_X, p.SPK_Z, r0 + t, p.SPK_FACE_Y - p.SPK_T + 1.0, w + 0.6).cut(
        cyl_y(p.SPK_X, p.SPK_Z, r0, -BIG, BIG))
    out.append(ring.cut(box(-BIG, p.SPK_X - r0 + 3, -BIG, BIG, p.SPK_Z - 9, p.SPK_Z - 3)))  # lead notch
    x0, x1, z0, z1 = p.AMP_X0 - g, p.AMP_X1 + g, p.AMP_Z0 - g, p.AMP_Z1 + g
    ya = p.AMP_PCB_Y0 + 0.5
    leg = 4.0
    for cx, sx in ((x0, -1), (x1, 1)):
        for cz, sz in ((z0, -1), (z1, 1)):
            a = box(min(cx, cx + sx * t), max(cx, cx + sx * t), ya, w + 0.6,
                    min(cz + sz * t, cz - sz * leg), max(cz + sz * t, cz - sz * leg))
            b = box(min(cx + sx * t, cx - sx * leg), max(cx + sx * t, cx - sx * leg), ya, w + 0.6,
                    min(cz, cz + sz * t), max(cz, cz + sz * t))
            out.append(a.fuse(b))
    return out


def charger_slots(p) -> list:
    """Two edge slots at the front end of the charger (opposite the USB-C), tethered down to the arc skin."""
    out = []
    x1, z0, cy = p.CHG_X1, p.CHG_Z0, p.CHG_CY
    g = p.FOAM_T + p.SLOT_EXTRA / 2
    bc = p.CHG_BARE_CORNER
    for sy in (-1, 1):
        ey = cy + sy * p.CHG_W / 2
        pc = bc - p.BARE_MARGIN  # jaws stay clear of the parts even with the board shifted by its play
        blk = box(x1 - pc, x1 + (p.EDGE_GAP + 2.0), ey + sy * (p.EDGE_GAP + 2.0), ey - sy * pc,
                  z0 - g - p.JAW_T - 1.6, z0 + 1.6 + g + p.JAW_T)
        slot = box(-BIG, x1 + p.EDGE_GAP, ey + sy * p.EDGE_GAP, -sy * BIG, z0 - g, z0 + 1.6 + g)
        teth = box(x1 + 0.3, x1 + (p.EDGE_GAP + 2.0), ey + sy * (p.EDGE_GAP + 2.0), ey + sy * 0.3, -BIG, z0 - g)
        out.append(blk.cut(slot).fuse(teth))
    # two hold-down fingers from the back skin over the USB-C end: the plug's pull and a lift stop here
    zt = z0 + p.CHG_H + p.EDGE_GAP
    for y0, y1 in ((cy - p.CHG_W / 2 + 2, cy - p.CHG_W / 2 + 6), (cy + p.CHG_W / 2 - 6, cy + p.CHG_W / 2 - 2)):
        out.append(box(-BIG, p.CHG_X0 + 4.0, y0, y1, zt, zt + 2.0))
    return out


# ---------------------------------------------------------------------------
# screws, openings, seam, colour regions, routes
# ---------------------------------------------------------------------------
def screw_features(p, outer):
    """Boss columns through the body; RIGHT carries the head well + clearance + a locating stub
    (LIP_H long) that drops into a socket in the LEFT boss; LEFT carries the blind pilot."""
    bosses, cuts, table, stubs, sockets = [], [], [], [], []
    for name, x, z in p.screws:
        col = cyl_y(x, z, p.BOSS_D / 2, -BIG / 2, BIG / 2).intersect(outer)
        bosses.append(col)
        seat = p.SCREW_SEAT_TO_SEAM
        cuts.append(cyl_y(x, z, p.M2_WELL_D / 2, seat, BIG / 2))
        cuts.append(cyl_y(x, z, p.M2_CLEAR_D / 2, -p.LIP_H - 0.01, seat + 0.01))
        length = p.SCREW_LEN
        pilot_depth = length - seat + 2.0
        cuts.append(cyl_y(x, z, p.M2_PILOT_D / 2, -pilot_depth, 0.01))
        stubs.append(cyl_y(x, z, p.BOSS_D / 2, -p.LIP_H, 0.01))
        sockets.append(cyl_y(x, z, p.BOSS_D / 2 + p.LIP_CLEAR, -p.LIP_H - p.LIP_CLEAR, 0.01))
        bb = col.BoundingBox()
        table.append(dict(name=name, x=x, z=z, length=length, seat_to_seam=seat,
                          engagement=round(length - seat - p.LIP_H - p.LIP_CLEAR, 2),
                          pilot_depth=pilot_depth, left_skin=round(-bb.ymin - pilot_depth, 2),
                          well_depth=round(bb.ymax - seat, 2)))
    return bosses, cuts, table, stubs, sockets


def touch_window(p):
    wx, wy, wl, ww = window_rect(p)
    c = p.WINDOW_CHAMFER
    top = p.HEAD_Z1 + p.DECK_RIM_RAISE
    win = (cq.Workplane("XY", origin=(0, 0, top + 0.6)).center(wx, wy).rect(wl + 2 * (c + 0.6), ww + 2 * (c + 0.6))
           .workplane(offset=-(c + 0.6)).rect(wl, ww).loft().val())
    return win.fuse(box(wx - wl / 2, wx + wl / 2, wy - ww / 2, wy + ww / 2, p.HEAD_IN_TOP - 1.0, top + 1.0))


def openings(p) -> dict:
    o = {"touch_window": touch_window(p)}
    lr = p.CAM_LENS_D / 2 + p.LENS_RADIAL_GAP
    o["lens_aperture"] = cyl_x(p.CAM_OPT_OFF_Y, p.CAM_AXIS_Z, lr, p.CAM_LENS_FRONT_X - 10, p.APEX_X + 5)
    o["button_hole"] = cyl_y(p.BTN_X, p.BTN_Z, p.BTN_HOLE_D / 2, -BIG / 2, -p.INNER_SIDE_Y + 1.0)
    # hold-to-scan button: hole plus a shallow flat seat for the bezel on the rounded handle side
    o["scan_button_hole"] = cyl_y(p.SBTN_X, p.SBTN_Z, p.SBTN_HOLE_D / 2, -BIG / 2, p.SBTN_WALL_Y + 1.0).fuse(
        cyl_y(p.SBTN_X, p.SBTN_Z, p.SBTN_BEZEL_D / 2 + 0.5, -BIG / 2, -p.GRIP_W / 2 + p.SBTN_SEAT))
    # speaker grille: round holes on a hex grid inside GRILLE_R (sound out; it is not decoration)
    holes = []
    pitch, rr = p.GRILLE_PITCH, p.GRILLE_R
    n = int(rr / pitch) + 2
    for j in range(-n, n + 1):
        for i in range(-n, n + 1):
            dx = (i + (0.5 if j % 2 else 0.0)) * pitch
            dz = j * pitch * math.sqrt(3) / 2
            if math.hypot(dx, dz) <= rr:
                holes.append(cyl_y(p.SPK_X + dx, p.SPK_Z + dz, p.GRILLE_HOLE_D / 2, p.INNER_SIDE_Y - 1.0, BIG / 2))
    o["speaker_grille"] = fuse(holes)
    ex, ey, el, ew = esp_usb_span(p)
    o["prog_usb_c"] = rrect_z(ex, ey, el + 1.2, ew + 1.2, 1.2, p.HEAD_Z0 - 30,
                              p.ESP_Z0 - p.ESP_USB_PROJ - 0.2)
    uy, uz = charger_usb(p)
    o["charge_usb_c"] = (cq.Workplane("YZ", origin=(-40.0, 0, 0)).center(uy, uz)
                         .rect(p.USB_PLUG_W - 1.2, p.USB_PLUG_T - 1.2).offset2D(1.2)
                         .extrude(p.CHG_X0 - 0.7 + 40.0).val())
    return o


def details_cut(p) -> cq.Shape:
    """Decorative relief (shallow, no openings): the lens dish in the nose."""
    return cyl_x(0, p.CAM_AXIS_Z, p.NOSE_DISH_R, p.DISH_FACE_X, p.APEX_X + 20)


def _ring_x(cx, cz, r0, r1):
    a = cq.Workplane(PXZ).center(cx, cz).circle(r1).extrude(BIG / 2, both=True).val()
    return a.cut(cq.Workplane(PXZ).center(cx, cz).circle(r0).extrude(BIG / 2, both=True).val())


def accent_tools(p, outer=None) -> dict:
    """Solids whose intersection with a shell is a colour region. With COLOURS = 2 (default) the build
    merges all three into BLUE; with COLOURS = 4 the priority is CYAN > GRAPHITE > BLUE. WHITE is the rest."""
    CO, RO = (p.CO_X, p.CO_Z), p.RO
    cyan, graph, blue = [], [], []
    # a 1 mm skin that follows the outside: surface details live in it (no flat cuts through fillets)
    skin = outer.cut(body(p, -1.0, relief=False)) if outer is not None else None

    def on_skin(s, fallback):
        return s.intersect(skin) if skin is not None else s.cut(fallback)
    # arc back face: segmented glow band (graphite ribs between the segments)
    ring = (cq.Workplane(PXZ).center(*CO).circle(RO + 2).circle(RO - 1.6).extrude(p.GLOW_RING_W / 2, both=True).val()
            .intersect(box(-BIG, 64, -BIG, BIG, 14, 222)))
    ribs = []
    for a in range(112, 256, 8):
        r = math.radians(a)
        c = V(CO[0] + RO * math.cos(r), 0, CO[1] + RO * math.sin(r))
        ribs.append(box(-1.0, 1.0, -30, 30, -8, 8).rotate(V(0, 0, 0), V(0, 1, 0), -90.0 - a).translate(c))
    ribs = fuse(ribs)
    cyan.append(ring.cut(ribs))
    graph.append(ring.intersect(ribs))
    # glowing line on both arc sides, just outside the armour plates
    line = _ring_x(CO[0], CO[1], RO - p.GLOW_LINE_OUT, RO - p.GLOW_LINE_IN).intersect(box(-BIG, 92, -BIG, BIG, 20, 220))
    cyan.append(on_skin(line, box(-BIG, BIG, -(p.ARC_W / 2 - 0.8), p.ARC_W / 2 - 0.8, -BIG, BIG)))
    # light line down the front of the handle
    gx1 = p.GRIP_X1
    cyan.append(box(gx1 - 1.5, gx1 + 8, -1.0, 1.0, 46, 130))
    # lens halo on the dish floor, graphite dish around it
    df = p.DISH_FACE_X
    cyan.append(cyl_x(0, p.CAM_AXIS_Z, p.HALO_R_OUT, df - 0.6, df + 0.05).cut(
        cyl_x(0, p.CAM_AXIS_Z, p.HALO_R_IN, df - 5, df + 5)))
    graph.append(cyl_x(0, p.CAM_AXIS_Z, p.NOSE_DISH_R + 1.0, df - 0.8, p.APEX_X + 2))
    # screen: thin glowing bezel round the window, graphite rim around that
    wx, wy, wl, ww = window_rect(p)
    zt = p.HEAD_Z1 - 1.0
    bez = rrect_z(wx, wy, wl + 2 * p.BEZEL_W, ww + 2 * p.BEZEL_W, 1.5, zt, zt + 10)
    cyan.append(bez)
    m = p.BEZEL_W + p.DECK_RIM_W
    graph.append(rrect_z(wx, wy, wl + 2 * m + 0.2, ww + 2 * m + 0.2, 6.1, p.HEAD_Z1 - 0.6, p.HEAD_Z1 + 10).cut(bez))
    # status dots on the rear of the deck
    for k in range(3):
        for sy in (1, -1):
            cyan.append(cyl_z(42 + k * 8, sy * 30, 1.9, p.HEAD_Z1 - 12, p.HEAD_Z1 + 10))
    # glowing strip along the lower edge of each head side
    cyan.append(box(100, 172, -BIG, -44.5, 151.0, 153.4))
    cyan.append(box(100, 172, 44.5, BIG, 151.0, 153.4))
    # the body is plain: no lettering, logos, emblems or decals anywhere
    # graphite: seam band (outer skin only), armour seams, panel outline groove
    if skin is not None:
        graph.append(skin.intersect(box(-BIG, BIG, -0.5, 0.5, -BIG, BIG)))
    for a in range(122, 250, 26):
        r = math.radians(a)
        c = V(CO[0] + (RO - 20) * math.cos(r), 0, CO[1] + (RO - 20) * math.sin(r))
        graph.append(box(-1.3, 1.3, -BIG / 2, BIG / 2, -16, 16).rotate(V(0, 0, 0), V(0, 1, 0), -90.0 - a).translate(c)
                     .cut(box(-BIG, BIG, -30, 30, -BIG, BIG)))
    keep_rear = ext(rounded(poly([(14, 120), (p.PANEL_X0, 120), (p.PANEL_X0, 250), (14, 250)]), 1), BIG / 2)
    mid = box(-BIG, BIG, -(p.HEAD_W / 2 - 4), p.HEAD_W / 2 - 4, -BIG, BIG)
    outline = (ext(head_panel(p, p.PANEL_INSET - 2.5), BIG / 2).cut(ext(head_panel(p, p.PANEL_INSET), BIG / 2))
               .cut(keep_rear))
    graph.append(on_skin(outline, mid))
    # blue: handle sleeve, raised head panels, the arc's inner face
    blue.append(m_grip(p, 0.0).intersect(box(-BIG, BIG, -BIG, BIG, p.BAR_Z1 - 4, p.HEAD_Z0)))
    pnl = ext(head_panel(p, p.PANEL_INSET), BIG / 2).cut(keep_rear)
    yb = p.HEAD_W / 2 + p.PANEL_RAISE + 0.005
    blue.append(pnl.intersect(box(-BIG, BIG, p.HEAD_W / 2 - 0.4, yb, -BIG, BIG)))
    blue.append(pnl.intersect(box(-BIG, BIG, -yb, -(p.HEAD_W / 2 - 0.4), -BIG, BIG)))
    blue.append(_ring_x(p.CI_X, p.CI_Z, p.RI - 1, p.RI + 9).intersect(box(-BIG, 80, -BIG, BIG, 30, 206)))
    return {"CYAN": fuse(cyan), "GRAPHITE": fuse(graph), "BLUE": fuse(blue)}


def routes(p) -> dict:
    r = p.ROUTE_R
    bbz = (p.BB_Z0 + p.BB_Z1) / 2
    face = p.BB_FACE_Y + p.JUMPER_MALE_L + 8
    ty = p.TRUNK_Y
    hz = p.CAM_PCB_CZ - p.CAM_PCB_H / 2 + p.CAM_HDR_INSET
    return {
        "camera_to_breadboard": ([(p.CAM_PCB_BACK_X - p.PLUG_DEPTH - 6, 0, hz + 2), (176, -8, bbz - 2),
                                  (p.BB_X1 - 6, face, bbz)], r),
        "display_to_breadboard": ([(p.DISP_X0 + 8, 0, p.DISP_PCB_BOT_Z - p.WIRE_FIELD + 4), (112, -6, 200),
                                   (p.BB_X0 + 6, face, bbz)], r),
        "esp32_to_breadboard": ([(p.ESP_XC, p.ESP_BACK_FACE_Y + 30, p.ESP_CZ), (p.BB_X0 + 10, face, bbz - 4)], r),
        # charger at the back of the arc: 5 V / GND up the arc into the head to the RUN pigtail
        "power_trunk": ([(p.CHG_X1 + 8, ty, p.CHG_Z0 + 8), (20, ty, 140), (24, ty, 162), (60, ty, 163), (150, 8, 165)],
                        p.TRUNK_R),
        # battery: factory lead + JST-PH extension, down the handle, back along the bottom bar, up the arc
        "battery_lead": ([(196, 0, 30), (186, 0, 12), (170, 0, 12), (150, 0, 24.0), (94, 0, 23.8), (70, 0, 28), (52, 0, 36), (24, 0, 64),
                          (p.CHG_X1 + 8, -6, p.CHG_Z0 - 4)], 3.0),
        "button_to_charger": ([(p.BTN_X, -p.INNER_SIDE_Y + p.BTN_DEPTH + 6, p.BTN_Z), (62, -8, 163), (24, -6, 162),
                               (20, -6, 140), (p.CHG_X1 + 8, -6, p.CHG_Z0 + 10)], 3.0),
        "scan_button_to_esp32": ([(p.SBTN_X, p.SBTN_WALL_Y + p.SBTN_DEPTH + 4, p.SBTN_Z + 8), (194, -4, 154),
                                  (150, -8, 166), (p.ESP_XC + 6, p.ESP_BACK_FACE_Y + 30, p.ESP_Z0 + 12)], 3.0),
        # crosses the seam: the RIGHT shell is wired to the LEFT half, then folded shut like a book
        "amp_to_esp32": ([((p.AMP_X0 + p.AMP_X1) / 2, p.AMP_PCB_Y0 - p.PLUG_DEPTH - 8, p.AMP_Z1 - 1.5),
                          (112, 0, p.AMP_Z1 + 2), (p.ESP_XC, p.ESP_BACK_FACE_Y + 30, p.ESP_Z1 - 14)], 3.5),
    }


HINGE_ROUTES = {"amp_to_esp32"}  # wires that cross the seam (excluded from the closing sweep)


def topology() -> list[tuple[str, str, str]]:
    return [
        ("camera", "breadboard", "SPI (CS, MOSI, MISO, SCLK) + I2C (SDA, SCL) + VCC + GND"),
        ("esp32", "breadboard", "3V3, MOSI, SCK, three chip selects"),
        ("display", "breadboard", "MOSI/SCK shared with touch, CS + T_CS"),
        ("esp32", "display", "DC, RESET, T_DO, T_IRQ, BL"),
        ("esp32", "camera", "MISO, MOSI, SCK, SDA, SCL"),
        ("battery", "charger", "BATT (JST-PH, factory lead + 300 mm extension)"),
        ("charger", "esp32", "5 V via RUN pigtail + 5 V/GND splices"),
        ("button", "charger", "EN to GND (closed = output off)"),
        ("scan_button", "esp32", "GPIO1 to GND while held (internal pull-up)"),
        ("esp32", "amp", "I2S BCLK, LRC, DIN (3.3 V logic)"),
        ("charger", "amp", "5 V + GND from the B5V / BGND splices"),
        ("amp", "speaker", "OUT+ / OUT- (screw terminal)"),
    ]


def seam_lip(p):
    """Lip on the RIGHT shell (it prints lip-down), matching groove in the LEFT wall."""
    inner = body(p, -p.WALL, relief=False)
    mid = body(p, -p.WALL * 0.45, relief=False)
    lip = mid.cut(inner).intersect(halfspace_y(-p.LIP_H, 0.01))
    g_out = body(p, -p.WALL * 0.45 + p.LIP_CLEAR, relief=False)
    g_in = body(p, -p.WALL - p.LIP_CLEAR, relief=False)
    groove = g_out.cut(g_in).intersect(halfspace_y(-p.LIP_H - p.LIP_CLEAR, 0.01))
    return lip, groove
