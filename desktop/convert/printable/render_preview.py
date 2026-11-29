"""Presentable preview of the printable parts (Cycles, smooth-shaded, coloured).

Why this exists: render_parts.py is a QC tool - Workbench, single colour, flat
shading. On a 0.5 mm voxel remesh flat shading shows every quad, so a
print-quality surface reads as shattered glass. That is a renderer artefact,
not geometry. This script answers "what will it look like", while render_parts
keeps answering "is the geometry sane".

Colours are the 4-filament / paint plan from render_colors.py, not the VRM
materials (the parts are fused solids with no region info).

usage:
  blender -b --python render_preview.py -- --dir assets/print/v23 --out assets/print/preview_v23
"""
import argparse
import glob
import math
import os
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from render_colors import PALETTE, PART_COLOUR, SHOE_TOP, STRIPE


def material(name):
    """Cycles material from the shared palette. render_colors sets only
    diffuse_color, which Workbench uses and Cycles ignores - that is why the
    first preview came out grey."""
    key = f"prev_{name}"
    if key in bpy.data.materials:
        return bpy.data.materials[key]
    m = bpy.data.materials.new(key)
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    r, g, b = PALETTE[name]
    bsdf.inputs["Base Color"].default_value = (r, g, b, 1.0)
    # printed PLA is semi-matte; keep a little sheen so forms read
    bsdf.inputs["Roughness"].default_value = 0.55
    bsdf.inputs["Specular IOR Level"].default_value = 0.35
    return m


def assign_single(ob, colour):
    ob.data.materials.clear()
    ob.data.materials.append(material(colour))


def assign_legs(ob):
    """Same Z-banded plan as render_colors (shoes, stripes, hidden thigh)."""
    ob.data.materials.clear()
    for name in ("black", "white", "skin"):
        ob.data.materials.append(material(name))
    black, white, skin = 0, 1, 2
    for poly in ob.data.polygons:
        z = sum(ob.data.vertices[i].co.z for i in poly.vertices) / len(poly.vertices)
        if z < SHOE_TOP:
            poly.material_index = black
        elif z > 50.0:
            poly.material_index = skin
        else:
            band = int((z - SHOE_TOP) // STRIPE)
            poly.material_index = white if band % 2 == 0 else black

SMOOTH_ANGLE = math.radians(40.0)

VIEWS = {
    "front": ((0, -1, 0.05), 1.0),
    "three_quarter": ((0.62, -0.78, 0.12), 1.0),
    "right": ((1, 0, 0.05), 1.0),
    "back": ((0, 1, 0.05), 1.0),
    "face": ((0.18, -1, 0.06), 1.0),    # head-only bounds, no zoom widen
}
FACE_CENTRE_Z = 185.0


def shade_smooth(ob):
    """Smooth by angle: voxel facets (<40 deg) disappear, real hard edges
    (the cut planes, panel rims) stay crisp."""
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    if hasattr(bpy.ops.object, "shade_smooth_by_angle"):
        bpy.ops.object.shade_smooth_by_angle(angle=SMOOTH_ANGLE)
    else:
        bpy.ops.object.shade_smooth()
        ob.data.use_auto_smooth = True
        ob.data.auto_smooth_angle = SMOOTH_ANGLE


def studio(sc):
    """Soft three-point area lights + a light grey world. Cycles CPU, denoised:
    deterministic headless, no GPU/OpenGL context needed (EEVEE Next is not
    reliable in background mode)."""
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = 48
    sc.cycles.use_denoising = True
    sc.render.film_transparent = False
    sc.view_settings.view_transform = "Filmic"
    sc.view_settings.look = "Medium High Contrast"

    world = bpy.data.worlds.new("studio")
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (0.05, 0.055, 0.07, 1.0)
    bg.inputs[1].default_value = 1.0
    sc.world = world

    def area(name, loc, rot, size, power, colour=(1, 1, 1)):
        d = bpy.data.lights.new(name, "AREA")
        d.shape = "SQUARE"
        d.size = size
        d.energy = power
        d.color = colour
        o = bpy.data.objects.new(name, d)
        o.location = loc
        o.rotation_euler = rot
        bpy.context.collection.objects.link(o)

    # key upper-front-left, fill front-right (cool), rim behind
    area("key", (-350, -450, 420), (math.radians(52), 0, math.radians(-38)),
         420, 900_000, (1.0, 0.97, 0.93))
    area("fill", (380, -380, 120), (math.radians(80), 0, math.radians(42)),
         380, 260_000, (0.90, 0.94, 1.0))
    area("rim", (120, 420, 300), (math.radians(-58), 0, math.radians(168)),
         300, 420_000, (1.0, 0.95, 0.98))


def frame(cam, sc, corners, centre, zoom, res):
    """Orthographic framing from the projected bounds, so every view fits."""
    inv = cam.matrix_world.inverted()
    xs, ys = [], []
    for c in corners:
        p = inv @ c
        xs.append(p.x)
        ys.append(p.y)
    u, v = max(xs) - min(xs), max(ys) - min(ys)
    cam.data.ortho_scale = max(v, u * res[1] / res[0]) * 1.04 / zoom


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--samples", type=int, default=48)
    args = ap.parse_args(argv)
    os.makedirs(args.out, exist_ok=True)

    files = sorted(f for f in glob.glob(os.path.join(args.dir, "*.stl"))
                   if not f.endswith("_flat.stl"))
    if not files:
        raise SystemExit(f"no STL in {args.dir}")

    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    studio(sc)
    sc.cycles.samples = args.samples
    res = (1000, 1400)
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.resolution_percentage = 100

    for path in files:
        name = os.path.splitext(os.path.basename(path))[0]
        before = set(bpy.data.objects)
        bpy.ops.wm.stl_import(filepath=path)
        new = [o for o in bpy.data.objects if o not in before and o.type == "MESH"]
        for ob in new:
            if name == "legs":
                assign_legs(ob)
            elif name in PART_COLOUR:
                assign_single(ob, PART_COLOUR[name])
            shade_smooth(ob)
        print(f"PREVIEW imported {name}: {len(new)} mesh(es)")

    objs = [o for o in bpy.data.objects if o.type == "MESH"]
    lo = Vector((1e9,) * 3)
    hi = Vector((-1e9,) * 3)
    for o in objs:
        for c in o.bound_box:
            w = o.matrix_world @ Vector(c)
            lo = Vector(min(lo[i], w[i]) for i in range(3))
            hi = Vector(max(hi[i], w[i]) for i in range(3))
    centre = (lo + hi) / 2
    corners = [Vector((x, y, z)) for x in (lo.x, hi.x)
               for y in (lo.y, hi.y) for z in (lo.z, hi.z)]
    # head-only framing: z band around the face
    # head only: hair spans z 141..207, skull x +-21. Frame that box exactly.
    fc = Vector((0.0, centre.y, 174.0))
    fcorners = [Vector((x, centre.y - 0.15 * (hi.y - lo.y), z))
                for x in (-22, 22) for z in (141, 207)]

    cd = bpy.data.cameras.new("cam")
    cd.type = "ORTHO"
    cd.clip_end = 1.0e5
    cd.lens = 85
    cam = bpy.data.objects.new("cam", cd)
    sc.collection.objects.link(cam)
    sc.camera = cam

    for view, (d, zoom) in VIEWS.items():
        dv = Vector(d).normalized()
        is_face = view == "face"
        c = fc if is_face else centre
        cam.location = c + dv * 3000.0
        cam.rotation_euler = (-dv).to_track_quat("-Z", "Y").to_euler()
        bpy.context.view_layer.update()
        frame(cam, sc, fcorners if is_face else corners, c, zoom, res)
        sc.render.filepath = os.path.join(args.out, f"preview_{view}.png")
        bpy.ops.render.render(write_still=True)
        print("PREVIEW", view)


if __name__ == "__main__":
    main()
