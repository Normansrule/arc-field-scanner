"""
render_blender.py — Cycles scenes for the ARC Field Scanner documentation images (run by render_arc22.py).

    python cad/render_blender.py <job> <out_prefix> <width> <height> <samples> [frame_start frame_end]

jobs: hero, screen, side, right, rear, exploded, cutaway, breadboard, underwater, plates, turntable
Reads cad/out/render/ (meshes + scene.json written by render_arc22.py). Needs the `bpy` module
(pip install bpy==4.2.0, Python 3.11). Never the source of truth: everything comes from cad/build.
"""
from __future__ import annotations

import json
import math
import os
import pathlib
import random
import sys

import bpy
from mathutils import Vector

HERE = pathlib.Path(__file__).resolve().parent
RDIR = HERE / "out" / "render"
REGIONS = [c for c in ("WHITE", "BLUE", "CYAN", "GRAPHITE") if (RDIR / f"LEFT_{c}.stl").exists()]  # as built (COLOURS)
S = json.loads((RDIR / "scene.json").read_text())
JOB, PREFIX = sys.argv[1], sys.argv[2]
RW, RH, SAMPLES = int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5])
F0, F1 = (int(sys.argv[6]), int(sys.argv[7])) if len(sys.argv) > 7 else (0, 0)
MM = 0.001


def srgb(h, a=1.0):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(((x + 0.055) / 1.055) ** 2.4 if x > 0.04045 else x / 12.92 for x in c) + (a,)


# ------------------------------------------------------------------ scene + colour management
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = "CYCLES"
sc.cycles.device = "CPU"
sc.cycles.samples = SAMPLES
sc.cycles.use_denoising = True
sc.cycles.max_bounces = 8
sc.cycles.transparent_max_bounces = 16
sc.render.resolution_x, sc.render.resolution_y = RW, RH
sc.render.film_transparent = False
sc.view_settings.view_transform = "AgX"          # filmic tone mapping
sc.view_settings.look = "AgX - Punchy"
sc.view_settings.exposure = -0.35
sc.render.image_settings.file_format = "PNG"
sc.render.image_settings.color_depth = "8"


# ------------------------------------------------------------------ materials
def principled(name, base, rough, metal=0.0, **kw):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = srgb(base) if isinstance(base, str) else base
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    for k, v in kw.items():
        b.inputs[k].default_value = v
    return m


def add_texture(m, scale, strength, layer_lines=False, edge_wear=None):
    """faint print texture: fine noise, plus horizontal layer lines (assembly Y = print Z), plus
    light wear on convex edges only"""
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = scale
    h = noise.outputs["Fac"]
    if layer_lines:  # 0.2 mm layers stacked along Y (both shells print seam-down)
        tc = nt.nodes.new("ShaderNodeTexCoord")
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(tc.outputs["Object"], sep.inputs[0])
        wave = nt.nodes.new("ShaderNodeMath")
        wave.operation = "SINE"
        mul = nt.nodes.new("ShaderNodeMath")
        mul.operation = "MULTIPLY"
        mul.inputs[1].default_value = 2 * math.pi / 0.0002
        nt.links.new(sep.outputs["Y"], mul.inputs[0])
        nt.links.new(mul.outputs[0], wave.inputs[0])
        add = nt.nodes.new("ShaderNodeMath")
        add.operation = "MULTIPLY_ADD"
        add.inputs[1].default_value = 0.35
        nt.links.new(wave.outputs[0], add.inputs[0])
        nt.links.new(noise.outputs["Fac"], add.inputs[2])
        h = add.outputs[0]
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = strength
    bump.inputs["Distance"].default_value = 0.00015
    nt.links.new(h, bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    if edge_wear:
        geo = nt.nodes.new("ShaderNodeNewGeometry")
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position = 0.53
        ramp.color_ramp.elements[1].position = 0.62
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.inputs["A"].default_value = b.inputs["Base Color"].default_value
        mix.inputs["B"].default_value = srgb(edge_wear)
        nt.links.new(geo.outputs["Pointiness"], ramp.inputs["Fac"])
        nt.links.new(ramp.outputs["Color"], mix.inputs["Factor"])
        nt.links.new(mix.outputs["Result"], b.inputs["Base Color"])


def emissive(name, color, strength):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = color
    em.inputs["Strength"].default_value = strength
    nt.links.new(em.outputs[0], nt.nodes["Material Output"].inputs[0])
    return m


MAT = {}
MAT["WHITE"] = principled("white_matte_pla", "#F2F4F5", 0.6)
add_texture(MAT["WHITE"], 900.0, 0.06, layer_lines=True, edge_wear="#D6D9D8")
# render albedo darker than the filament colour #0B3D91 so the lit result reads as deep ocean blue
MAT["BLUE"] = principled("blue_softtouch", "#06296C", 0.8, **{"Sheen Weight": 0.15, "Sheen Tint": srgb("#3A6BC4")})
add_texture(MAT["BLUE"], 2500.0, 0.04, layer_lines=True)
# AgX desaturates bright emitters: the render colour is pushed past #3FD0FF so it lands on it
MAT["CYAN"] = emissive("cyan_glow", (0.0, 0.40, 1.0, 1.0), 2.0)
MAT["GRAPHITE"] = principled("graphite_rubber", "#2B2F33", 0.5, 0.15)
JUMPER_COLS = {"red": "#C8433A", "black": "#202326", "yellow": "#E1B12C", "green": "#2E9E5B", "blue": "#2F6FD0",
               "white": "#E8E8E2", "orange": "#E07A2E", "purple": "#7B4FB8"}
MOD = {"display": ("#1E4E8C", 0.45), "display_glass": ("#06080B", 0.05), "camera": ("#1F5E3A", 0.45),
       "camera_lens": ("#0A0C10", 0.04), "esp32": ("#163A6B", 0.4), "breadboard": ("#EDEBE4", 0.6),
       "battery": ("#2C6F8F", 0.35), "charger": ("#3B2A57", 0.45), "button": ("#9AA1A9", 0.3),
       "scan_button": ("#9AA1A9", 0.3), "speaker": ("#4A4F56", 0.35), "amp": ("#4B2266", 0.45),
       "route": ("#E0782E", 0.5), "jumpers": ("#C8433A", 0.5)}
for k, c in JUMPER_COLS.items():
    MOD["jumper_" + k] = (c, 0.55)
for k, (c, r) in MOD.items():
    MAT["mod_" + k] = principled("mod_" + k, c, r, 0.6 if k in ("button", "scan_button") else 0.0,
                                 **({"Coat Weight": 1.0, "Coat Roughness": 0.03} if k in ("display_glass", "camera_lens") else {}))
ui = bpy.data.materials.new("screen_ui")
ui.use_nodes = True
nt = ui.node_tree
nt.nodes.remove(nt.nodes["Principled BSDF"])
tex = nt.nodes.new("ShaderNodeTexImage")
tex.image = bpy.data.images.load(str(RDIR / "scan_ui.png"))
em = nt.nodes.new("ShaderNodeEmission")
em.inputs["Strength"].default_value = 1.6
nt.links.new(tex.outputs["Color"], em.inputs["Color"])
nt.links.new(em.outputs[0], nt.nodes["Material Output"].inputs[0])
MAT["screen"] = ui


# ------------------------------------------------------------------ geometry
def load(path, mat, name=None):
    bpy.ops.wm.stl_import(filepath=str(path), global_scale=MM)
    o = bpy.context.selected_objects[0]
    o.name = name or path.stem
    o.data.materials.append(mat)
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(30))
    return o


def screen_plane():
    w = S["window"]  # x, y, length along X, width along Y, z of the glass top
    bpy.ops.mesh.primitive_plane_add(size=1, location=(w["x"] * MM, w["y"] * MM, (w["z"] + 0.05) * MM))
    o = bpy.context.object
    o.scale = (w["l"] * MM, w["w"] * MM, 1)
    o.name = "screen_ui"
    o.data.materials.append(MAT["screen"])
    # image up = toward the nose (+X), image right = -Y (read from the user's side behind the deck)
    uv = o.data.uv_layers.active
    for poly in o.data.polygons:
        for li in poly.loop_indices:
            v = o.data.vertices[o.data.loops[li].vertex_index].co
            uv.data[li].uv = (0.5 - v.y, 0.5 + v.x)
    return o


def build(shells=("LEFT", "RIGHT"), modules=False, routes=False, offsets=None):
    offsets = offsets or {}
    objs = []
    for side in shells:
        for col in REGIONS:
            o = load(RDIR / f"{side}_{col}.stl", MAT[col])
            o.location.y += offsets.get(side, 0.0) * MM
            objs.append(o)
    if modules:
        for f in sorted(RDIR.glob("mod_*.stl")):
            key = f.stem[4:]
            o = load(f, MAT.get("mod_" + key, MAT["mod_display"]))
            o.location.y += offsets.get("modules", 0.0) * MM
            objs.append(o)
    if routes:
        for f in sorted(RDIR.glob("route_*.stl")):
            o = load(f, MAT["mod_route"])
            o.location.y += offsets.get("modules", 0.0) * MM
            objs.append(o)
    so = screen_plane()
    so.location.y += offsets.get("modules", 0.0) * MM
    objs.append(so)
    return objs


def bounds(objs):
    bpy.context.view_layer.update()  # scale/location edits reach matrix_world only after an update
    pts = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return lo, hi, (lo + hi) / 2, (hi - lo).length / 2


# ------------------------------------------------------------------ lights / camera
def area(name, loc, target, energy, color, size):
    bpy.ops.object.light_add(type="AREA", location=loc)
    lt = bpy.context.object
    lt.name = name
    lt.data.energy, lt.data.color, lt.data.size = energy, color, size
    lt.rotation_euler = (target - lt.location).to_track_quat("-Z", "Y").to_euler()
    return lt


def studio(ctr, lo, bg="#DCE5EB", floor_col="#C9D2D8"):
    """three-point studio: cool key, soft fill, cyan rim"""
    bpy.ops.mesh.primitive_plane_add(size=8, location=(ctr.x, ctr.y, lo.z))
    floor = bpy.context.object
    floor.data.materials.append(principled("floor", floor_col, 0.7))
    w = bpy.data.worlds.new("w")
    sc.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs["Color"].default_value = srgb(bg)
    w.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.22
    area("key", ctr + Vector((0.55, -0.75, 0.75)), ctr, 26, (0.86, 0.93, 1.0), 0.6)
    area("fill", ctr + Vector((-0.2, 0.9, 0.25)), ctr, 7, (1.0, 0.98, 0.96), 1.2)
    area("rim", ctr + Vector((-0.75, -0.2, 0.55)), ctr, 40, (0.25, 0.82, 1.0), 0.35)
    return floor


def bloom(threshold=1.2, mix=0.15):
    """subtle bloom on the glow only: the threshold sits above everything but emission"""
    if bpy.app.version >= (5, 0, 0):
        # Blender 5 moved the compositor to node groups; the renders are made with bpy 4.2.0 (requirements),
        # and a 5.x fallback simply skips this subtle bloom
        print("bloom skipped on Blender", bpy.app.version_string)
        return
    sc.use_nodes = True
    tree = sc.node_tree
    for n in list(tree.nodes):
        tree.nodes.remove(n)
    rl = tree.nodes.new("CompositorNodeRLayers")
    gl = tree.nodes.new("CompositorNodeGlare")
    gl.glare_type, gl.quality, gl.threshold, gl.size, gl.mix = "FOG_GLOW", "HIGH", threshold, 8, mix
    comp = tree.nodes.new("CompositorNodeComposite")
    tree.links.new(rl.outputs["Image"], gl.inputs["Image"])
    tree.links.new(gl.outputs["Image"], comp.inputs["Image"])


bpy.ops.object.camera_add()
CAM = bpy.context.object
sc.camera = CAM
CAM.data.sensor_width = 36


def aim(ctr, rad, az, el, lens=70, dof=None, scale=1.12, focus=None):
    a, e = math.radians(az), math.radians(el)
    d = Vector((math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)))
    CAM.data.lens = lens
    fov = 2 * math.atan(18 / lens) * min(1.0, RH / RW)
    dist = rad / math.sin(fov / 2) * scale
    CAM.location = ctr + d * dist
    CAM.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    CAM.data.dof.use_dof = dof is not None
    if dof:
        CAM.data.dof.focus_distance = (focus - CAM.location).length if focus is not None else dist
        CAM.data.dof.aperture_fstop = dof
    return dist


def render(name):
    sc.render.filepath = f"{PREFIX}_{name}.png"
    bpy.ops.render.render(write_still=True)


def project(points, name):
    from bpy_extras.object_utils import world_to_camera_view
    bpy.context.view_layer.update()
    res = {}
    for k, (x, y, z) in points.items():
        co = world_to_camera_view(sc, CAM, Vector((x * MM, y * MM, z * MM)))
        res[k] = (co.x * RW, (1 - co.y) * RH)
    pathlib.Path(f"{PREFIX}_{name}.json").write_text(json.dumps(res))


# ------------------------------------------------------------------ underwater
def underwater(ctr, lo, hi, rad):
    w = bpy.data.worlds.new("deep")
    sc.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs["Color"].default_value = srgb("#03182C")
    w.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.6
    # sand floor with ripples
    bpy.ops.mesh.primitive_plane_add(size=4, location=(ctr.x, ctr.y, lo.z - 0.004))
    sand = bpy.context.object
    sm = principled("sand", "#5E7F86", 0.9)
    nt = sm.node_tree
    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.inputs["Scale"].default_value = 18.0
    wave.inputs["Distortion"].default_value = 6.0
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.35
    nt.links.new(wave.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], nt.nodes["Principled BSDF"].inputs["Normal"])
    sand.data.materials.append(sm)
    # blue fog: a volume box around the scene
    bpy.ops.mesh.primitive_cube_add(size=1, location=ctr + Vector((0, 0, 0.35)))
    fog = bpy.context.object
    fog.scale = (3.0, 3.0, 1.6)
    fm = bpy.data.materials.new("fog")
    fm.use_nodes = True
    nt = fm.node_tree
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    vol = nt.nodes.new("ShaderNodeVolumePrincipled")
    vol.inputs["Color"].default_value = srgb("#2F8FB0")
    vol.inputs["Density"].default_value = 0.55
    vol.inputs["Anisotropy"].default_value = 0.55
    vol.inputs["Absorption Color"].default_value = srgb("#1F6A8A")
    nt.links.new(vol.outputs[0], nt.nodes["Material Output"].inputs["Volume"])
    fog.data.materials.append(fm)
    # god rays: a sun through a perforated ceiling (gobo) inside the fog
    bpy.ops.mesh.primitive_plane_add(size=3.5, location=(ctr.x, ctr.y, hi.z + 0.55))
    gobo = bpy.context.object
    gm = bpy.data.materials.new("gobo")
    gm.use_nodes = True
    nt = gm.node_tree
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.inputs["Scale"].default_value = 7.0
    vor.feature = "DISTANCE_TO_EDGE"
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.06
    ramp.color_ramp.elements[1].position = 0.12
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    dif = nt.nodes.new("ShaderNodeBsdfDiffuse")
    dif.inputs["Color"].default_value = (0, 0, 0, 1)
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(vor.outputs["Distance"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], mix.inputs["Fac"])
    nt.links.new(tr.outputs[0], mix.inputs[1])
    nt.links.new(dif.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], nt.nodes["Material Output"].inputs[0])
    gobo.data.materials.append(gm)
    bpy.ops.object.light_add(type="SUN", location=(ctr.x, ctr.y, hi.z + 1.2))
    sun = bpy.context.object
    sun.data.energy = 9.0
    sun.data.color = (0.55, 0.85, 1.0)
    sun.data.angle = math.radians(1.5)
    sun.rotation_euler = (math.radians(14), math.radians(-12), 0)
    area("key", ctr + Vector((0.45, -0.6, 0.35)), ctr, 22, (0.7, 0.9, 1.0), 0.6)
    area("fill", ctr + Vector((-0.1, -0.7, 0.05)), ctr, 6, (0.5, 0.8, 1.0), 0.8)
    area("rim", ctr + Vector((-0.6, -0.15, 0.4)), ctr, 30, (0.25, 0.82, 1.0), 0.35)
    # marine snow: tiny drifting particles
    rnd = random.Random(22)
    pm = principled("snow", "#DDEFF5", 0.6, **{"Emission Color": srgb("#BFEFFF"), "Emission Strength": 0.4})
    for _ in range(420):
        r = rnd.uniform(0.00025, 0.0011)
        loc = ctr + Vector((rnd.uniform(-0.55, 0.65), rnd.uniform(-0.65, 0.5), rnd.uniform(-0.12, 0.42)))
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=r, location=loc)
        bpy.context.object.data.materials.append(pm)
    # scan target: a weathered rock out in front of the nose, painted by the scan beam
    lens = Vector(S["lens"]) * MM
    tgt = lens + Vector((0.26, -0.03, -0.11))
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=5, radius=0.075, location=tgt)
    rock = bpy.context.object
    rock.scale = (1.0, 1.25, 0.8)
    disp = rock.modifiers.new("d", "DISPLACE")
    t = bpy.data.textures.new("rock", "CLOUDS")
    t.noise_scale = 0.28
    disp.texture, disp.strength = t, 0.03
    bpy.ops.object.shade_smooth()
    rm = principled("rock", "#6F8F96", 0.85)
    nt = rm.node_tree
    tc = nt.nodes.new("ShaderNodeTexCoord")
    # cyan scan lines on the side facing the beam: wave bands in Z, masked to the beam spot
    wv = nt.nodes.new("ShaderNodeTexWave")
    wv.wave_type = "BANDS"
    wv.bands_direction = "Z"
    wv.inputs["Scale"].default_value = 18.0
    nt.links.new(tc.outputs["Object"], wv.inputs["Vector"])
    thr = nt.nodes.new("ShaderNodeMath")
    thr.operation = "GREATER_THAN"
    thr.inputs[1].default_value = 0.88
    nt.links.new(wv.outputs["Fac"], thr.inputs[0])
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sep.inputs[0])
    face = nt.nodes.new("ShaderNodeMath")
    face.operation = "LESS_THAN"
    face.inputs[1].default_value = -0.005
    nt.links.new(sep.outputs["X"], face.inputs[0])
    both = nt.nodes.new("ShaderNodeMath")
    both.operation = "MULTIPLY"
    nt.links.new(thr.outputs[0], both.inputs[0])
    nt.links.new(face.outputs[0], both.inputs[1])
    emn = nt.nodes.new("ShaderNodeMath")
    emn.operation = "MULTIPLY"
    emn.inputs[1].default_value = 9.0
    nt.links.new(both.outputs[0], emn.inputs[0])
    b = nt.nodes["Principled BSDF"]
    b.inputs["Emission Color"].default_value = (0.0, 0.45, 1.0, 1.0)
    nt.links.new(emn.outputs[0], b.inputs["Emission Strength"])
    rock.data.materials.append(rm)
    # the scan beam: a soft emissive cone from the lens to the rock
    d = tgt - lens
    bpy.ops.mesh.primitive_cone_add(vertices=48, radius1=0.004, radius2=0.05, depth=d.length,
                                    location=lens + d / 2)
    cone = bpy.context.object
    cone.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
    bm = bpy.data.materials.new("beam")
    bm.use_nodes = True
    nt = bm.node_tree
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    nt.links.new(tr.outputs[0], nt.nodes["Material Output"].inputs["Surface"])
    ve = nt.nodes.new("ShaderNodeEmission")  # volume emission: a glowing, see-through beam
    ve.inputs["Color"].default_value = (0.0, 0.5, 1.0, 1.0)
    ve.inputs["Strength"].default_value = 26.0
    nt.links.new(ve.outputs[0], nt.nodes["Material Output"].inputs["Volume"])
    cone.data.materials.append(bm)
    cone.visible_shadow = False
    # a cyan spot from the lens so the beam also lights the fog
    bpy.ops.object.light_add(type="SPOT", location=lens)
    sp = bpy.context.object
    sp.data.energy, sp.data.color = 3.0, (0.2, 0.75, 1.0)
    sp.data.spot_size = math.radians(18)
    sp.data.shadow_soft_size = 0.002
    sp.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    return tgt


# ------------------------------------------------------------------ jobs
def main():
    bloom()
    if JOB in ("hero", "screen", "side", "right", "rear", "turntable"):
        objs = build()
        lo, hi, ctr, rad = bounds(objs)
        studio(ctr, lo)
        shots = {"hero": (-48, 14, 70, 2.8), "screen": (-14, 46, 70, None), "side": (-90, 2, 85, None),
                 "right": (118, 10, 70, None), "rear": (152, 18, 70, None)}
        if JOB == "turntable":
            pivot = bpy.data.objects.new("pivot", None)
            sc.collection.objects.link(pivot)
            pivot.location = ctr
            bpy.context.view_layer.update()  # the pivot's world matrix must be current before parenting
            for o in objs:
                o.parent = pivot
                o.matrix_parent_inverse = pivot.matrix_world.inverted()
            aim(ctr, rad, -90, 12, 70, scale=1.05)
            n = S["turntable_frames"]
            for fr in range(F0, F1):
                pivot.rotation_euler = (0, 0, 2 * math.pi * fr / n)
                sc.render.filepath = f"{PREFIX}_{fr:04d}.png"
                bpy.ops.render.render(write_still=True)
            return
        az, el, lens, dof = shots[JOB]
        focus = Vector(S["lens"]) * MM if JOB == "hero" else None
        aim(ctr, rad, az, el, lens, dof=dof, scale=0.9 if JOB == "screen" else 1.1, focus=focus)
        if JOB == "screen":  # look down the deck at the lit scan UI
            w = S["window"]
            tgt = Vector((w["x"] * MM, w["y"] * MM, w["z"] * MM))
            CAM.location = tgt + Vector((-0.30, 0.10, 0.36))
            CAM.rotation_euler = (tgt - CAM.location).to_track_quat("-Z", "Y").to_euler()
            CAM.data.lens = 55
        render(JOB)
    elif JOB == "underwater":
        objs = build()
        lo, hi, ctr, rad = bounds(objs)
        tgt = underwater(ctr, lo, hi, rad)
        bloom(1.0, 0.25)
        sc.view_settings.exposure = 0.2
        both = ctr * 0.6 + tgt * 0.4
        aim(both, rad * 1.25, -38, 10, 70, dof=2.8, scale=1.0, focus=Vector(S["lens"]) * MM)
        render(JOB)
    elif JOB == "exploded":
        off = S["explode"]
        objs = build(modules=True, routes=False, offsets=off)
        lo, hi, ctr, rad = bounds(objs)
        studio(ctr, lo)
        # screws float on their axes between the halves
        sm = principled("screw", "#8E959C", 0.3, 0.9)
        for s in S["screws"]:
            bpy.ops.mesh.primitive_cylinder_add(radius=0.001, depth=0.012,
                                                location=(s["x"] * MM, (off["RIGHT"] + 50) * MM, s["z"] * MM),
                                                rotation=(math.pi / 2, 0, 0))
            bpy.context.object.data.materials.append(sm)
        aim(ctr, rad, 32, 24, 60, scale=1.0)
        render(JOB)
    elif JOB in ("cutaway", "breadboard"):
        objs = build(shells=("LEFT",), modules=True, routes=(JOB == "cutaway"))
        lo, hi, ctr, rad = bounds(objs)
        studio(ctr, lo)
        if JOB == "cutaway":
            aim(ctr, rad, 72, 8, 70, scale=1.05)
        else:
            tgt = Vector((150 * MM, -30 * MM, 192 * MM))
            CAM.location = tgt + Vector((-0.04, 0.24, 0.06))
            CAM.rotation_euler = (tgt - CAM.location).to_track_quat("-Z", "Y").to_euler()
            CAM.data.lens = 50
        render(JOB)
        if JOB == "cutaway":
            project({k: tuple(v) for k, v in S["callouts"].items()}, JOB)
    elif JOB == "samples":  # the three print-first fit samples, flat on the bed
        objs, x = [], 0.0
        for f in sorted((HERE / "out" / "fit_samples").glob("*.stl")):
            o = load(f, MAT["WHITE"])
            bpy.context.view_layer.update()
            lo_, hi_, _, _ = bounds([o])
            o.location.x += x - lo_.x
            o.location.y -= (lo_.y + hi_.y) / 2
            x += (hi_.x - lo_.x) + 0.025
            objs.append(o)
        lo, hi, ctr, rad = bounds(objs)
        studio(ctr, lo, bg="#AEBCC6", floor_col="#6F7E89")
        aim(ctr, rad, -62, 38, 60, scale=0.85)
        render(JOB)
    elif JOB == "plates":  # the two shells as they sit on the P1S bed (seam face down)
        objs = []
        for side, M in S["print_transforms"].items():
            for col in REGIONS:
                o = load(RDIR / f"{side}_{col}.stl", MAT[col], f"{side}_{col}_print")
                mw = [[M[r][c] for c in range(4)] for r in range(4)]
                from mathutils import Matrix
                T = Matrix(mw)
                T.translation = T.translation * MM
                o.matrix_world = T @ o.matrix_world
                o.location.x += (0.0 if side == "LEFT" else 0.29)
                objs.append(o)
        lo, hi, ctr, rad = bounds(objs)
        for side, dx in (("LEFT", 0.0), ("RIGHT", 0.29)):
            bpy.ops.mesh.primitive_plane_add(size=0.256, location=(0.128 + dx, 0.128, 0.0))
            bpy.context.object.data.materials.append(principled("bed", "#2A2E33", 0.45, 0.4))
        studio(ctr, lo, floor_col="#9AA4AB")
        aim(ctr, rad, -70, 64, 50, scale=0.95)
        render(JOB)
    else:
        raise SystemExit(f"unknown job {JOB}")


main()
_ = os
