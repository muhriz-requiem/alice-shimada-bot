"""Colour mockup of the printable parts (Workbench, per-material).

This answers "what would 4 filaments actually produce?" for the geometry that
exists, not for the geometry we wish existed. Two things it deliberately shows:

  * the legs are banded by Z, which is how stripes are done without per-pixel
    colour: alternating bands are separate extruder assignments and the slicer
    only changes filament at the boundaries, not every layer.
  * the torso is a single colour. It carries blouse + pinafore + skin, and the
    fused remesh has no region information, so it cannot be multi-colour until
    the body is split by garment. That is the honest limit, and the render shows
    it rather than hiding it.

usage:
  blender -b --python render_colors.py -- --dir assets/print/v18 --out out/
"""
import argparse
import glob
import math
import os
import sys

import bpy
from mathutils import Vector

VIEWS = {
    "front": (0, -1, 0),
    "iso": (0.62, -0.72, 0.42),
    "back": (0, 1, 0),
}

# linear RGB (Workbench diffuse_color); sRGB targets in the comments
PALETTE = {
    "skin":   (0.780, 0.520, 0.430),   # ~#F0C8B4
    "white":  (0.840, 0.840, 0.820),   # ~#F2F0EA
    "black":  (0.030, 0.030, 0.035),   # ~#3A3A3E - reads black under studio light
    "blonde": (0.620, 0.430, 0.140),   # ~#E0BA72
    "green":  (0.090, 0.200, 0.060),   # ~#4E7A38
    "pink":   (0.700, 0.220, 0.240),   # ~#E8A0A6
    "tan":    (0.560, 0.340, 0.120),   # ~#D8A85C
}

PART_COLOUR = {
    "head": "skin",
    "torso": "white",
    "skirt": "black",
    "hair": "blonde",
    "base": "green",
    "backdrop": "pink",
    "bear_head": "tan",
}

SHOE_TOP = 8.0          # mm; below this the legs are shoe, above is stocking
STRIPE = 7.5            # mm per stripe band


def material(name):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*PALETTE[name], 1.0)
    return m


def assign_single(ob, colour):
    ob.data.materials.clear()
    ob.data.materials.append(material(colour))


def assign_legs(ob):
    """Shoes at the bottom, then alternating stocking stripes by Z."""
    ob.data.materials.clear()
    for name in ("black", "white", "skin"):
        ob.data.materials.append(material(name))
    black, white, skin = 0, 1, 2
    for poly in ob.data.polygons:
        z = sum(ob.data.vertices[i].co.z for i in poly.vertices) / len(poly.vertices)
        if z < SHOE_TOP:
            poly.material_index = black
        elif z > 50.0:                  # hidden under the skirt; keep it skin
            poly.material_index = skin
        else:
            band = int((z - SHOE_TOP) // STRIPE)
            poly.material_index = white if band % 2 == 0 else black


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    os.makedirs(args.out, exist_ok=True)

    files = sorted(f for f in glob.glob(os.path.join(args.dir, "*.stl"))
                   if not f.endswith("_flat.stl"))

    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.render.resolution_x, sc.render.resolution_y = 760, 1100
    sc.render.film_transparent = False
    sh = sc.display.shading
    sh.light = "STUDIO"
    sh.color_type = "MATERIAL"
    sh.show_cavity = True
    sh.cavity_type = "BOTH"
    sh.show_shadows = True
    sh.shadow_intensity = 0.30
    world = bpy.data.worlds.new("w")
    world.color = (0.16, 0.17, 0.19)
    sc.world = world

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

    cd = bpy.data.cameras.new("cam")
    cd.type = "ORTHO"
    cd.clip_end = 1.0e5
    cam = bpy.data.objects.new("cam", cd)
    sc.collection.objects.link(cam)
    sc.camera = cam

    for view, d in VIEWS.items():
        dv = Vector(d).normalized()
        cam.location = centre + dv * 5000.0
        cam.rotation_euler = (-dv).to_track_quat("-Z", "Y").to_euler()
        bpy.context.view_layer.update()
        inv = cam.matrix_world.inverted()
        xs, ys = [], []
        for c in corners:
            p = inv @ c
            xs.append(p.x)
            ys.append(p.y)
        u_ext, v_ext = max(xs) - min(xs), max(ys) - min(ys)
        rx, ry = sc.render.resolution_x, sc.render.resolution_y
        cam.data.ortho_scale = max(v_ext, u_ext * ry / rx) * 1.06
        sc.render.filepath = os.path.join(args.out, f"colour_{view}.png")
        bpy.ops.render.render(write_still=True)
        print("RENDER", view)


if __name__ == "__main__":
    main()
