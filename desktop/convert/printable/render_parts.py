"""Offscreen Workbench renders of the printable STL parts.

Renders are the empirical check that matters: volume numbers and manifold
counts can both look healthy while the surface is wrong, and the numpy
rasterizer in preview_parts.py is ~30x slower and shows no cavity/shading.

Produces, in --out:
  full_front/right/back/iso.png   all parts assembled in place
  <part>_iso.png                  per-part three-quarter view
  <part>_section.png              half-section, proves solid vs hollow

usage:
  blender -b --python render_parts.py -- --dir assets/print/parts --out assets/print/renders
"""
import argparse
import glob
import os
import sys

import bpy
from mathutils import Vector

VIEWS = {
    "front": ((0, -1, 0), (90, 0, 0)),
    "right": ((1, 0, 0), (90, 0, 90)),
    "back": ((0, 1, 0), (90, 0, 180)),
    "left": ((-1, 0, 0), (90, 0, -90)),
    "iso": ((0.62, -0.72, 0.42), (66, 0, 34)),
}


def scene_setup(res=(700, 1050)):
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    sc.render.film_transparent = False
    sc.render.image_settings.file_format = "PNG"

    sh = sc.display.shading
    sh.light = "STUDIO"
    sh.color_type = "SINGLE"
    sh.single_color = (0.80, 0.76, 0.71)
    sh.show_cavity = True
    sh.cavity_type = "BOTH"
    sh.curvature_ridge_factor = 1.4
    sh.curvature_valley_factor = 1.4
    sh.show_shadows = True
    sh.shadow_intensity = 0.35
    sh.show_object_outline = False

    world = bpy.data.worlds.new("w")
    world.color = (0.055, 0.06, 0.075)
    sc.world = world
    return sc


def import_stls(paths):
    objs = []
    op = getattr(bpy.ops.wm, "stl_import", None) or getattr(bpy.ops.import_mesh, "stl", None)
    if op is None:
        raise SystemExit("no STL importer available")
    for p in paths:
        before = set(bpy.data.objects)
        op(filepath=p)
        objs += [o for o in bpy.data.objects if o not in before and o.type == "MESH"]
    return objs


def bounds(objs):
    lo = Vector((1e9, 1e9, 1e9))
    hi = Vector((-1e9, -1e9, -1e9))
    for o in objs:
        for c in o.bound_box:
            w = o.matrix_world @ Vector(c)
            lo = Vector((min(lo[i], w[i]) for i in range(3)))
            hi = Vector((max(hi[i], w[i]) for i in range(3)))
    return lo, hi


def make_camera(sc, span):
    cd = bpy.data.cameras.new("cam")
    cd.type = "ORTHO"
    cd.ortho_scale = span
    # ortho ignores distance for scale but still clips, and the camera is
    # parked far away so the whole assembly is behind the near plane
    cd.clip_start = 0.01
    cd.clip_end = 1.0e5
    cam = bpy.data.objects.new("cam", cd)
    sc.collection.objects.link(cam)
    sc.camera = cam
    return cam


def shoot(sc, cam, center, path, view, corners, margin=1.06):
    d, rot = VIEWS[view]
    dv = Vector(d).normalized()
    cam.location = center + dv * 5000.0
    cam.rotation_euler = (-dv).to_track_quat("-Z", "Y").to_euler()
    bpy.context.view_layer.update()

    # project the bbox corners into camera space so nothing is cropped: in a
    # portrait render ortho_scale is the VERTICAL extent, so width needs U*res_y/res_x
    inv = cam.matrix_world.inverted()
    xs, ys = [], []
    for c in corners:
        p = inv @ c
        xs.append(p.x)
        ys.append(p.y)
    u_ext = max(xs) - min(xs)
    v_ext = max(ys) - min(ys)
    rx, ry = sc.render.resolution_x, sc.render.resolution_y
    cam.data.ortho_scale = max(v_ext, u_ext * ry / rx) * margin

    sc.render.filepath = path
    if os.path.exists(path):
        try:
            os.remove(path)
        except OSError:
            pass
    bpy.ops.render.render(write_still=True)
    print("RENDER", os.path.basename(path))


def corners_of(lo, hi):
    return [Vector((x, y, z)) for x in (lo.x, hi.x)
            for y in (lo.y, hi.y) for z in (lo.z, hi.z)]


def make_section(obj, axis="y"):
    """Boolean away the half nearest the viewer so the interior is visible."""
    me = obj.data.copy()
    dup = bpy.data.objects.new(obj.name + "_sec", me)
    bpy.context.collection.objects.link(dup)

    bpy.ops.mesh.primitive_cube_add(size=1.0)
    box = bpy.context.active_object
    lo, hi = bounds([dup])
    size = max((hi - lo)) * 2
    cx, cy, cz = (lo + hi) / 2
    if axis == "y":
        # keep y < mid, chop the half facing the front camera
        box.scale = (size, size / 2, size)
        box.location = (cx, cy + size / 4, cz)
    else:
        box.scale = (size, size, size / 2)
        box.location = (cx, cy, cz + size / 4)

    bpy.context.view_layer.objects.active = dup
    mod = dup.modifiers.new("cut", "BOOLEAN")
    mod.operation = "DIFFERENCE"
    mod.solver = "EXACT"
    mod.object = box
    bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.data.objects.remove(box, do_unlink=True)
    obj.hide_render = True
    return dup


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)

    os.makedirs(args.out, exist_ok=True)
    # *_flat.stl is the same part rotated for printing; including it would put
    # a stray panel lying on the bed in every assembly view
    files = sorted(f for f in glob.glob(os.path.join(args.dir, "*.stl"))
                   if not f.endswith("_flat.stl"))
    if not files:
        raise SystemExit(f"no STL in {args.dir}")

    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = scene_setup()
    objs = import_stls(files)
    lo, hi = bounds(objs)
    center = (lo + hi) / 2
    corners = corners_of(lo, hi)
    cam = make_camera(sc, max((hi - lo)))

    for view in ("front", "right", "back", "iso"):
        shoot(sc, cam, center, os.path.join(args.out, f"full_{view}.png"),
              view, corners)

    # per-part three-quarter views
    for path in files:
        name = os.path.splitext(os.path.basename(path))[0]
        bpy.ops.wm.read_factory_settings(use_empty=True)
        sc = scene_setup()
        objs = import_stls([path])
        lo, hi = bounds(objs)
        center = (lo + hi) / 2
        corners = corners_of(lo, hi)
        cam = make_camera(sc, max((hi - lo)))
        shoot(sc, cam, center, os.path.join(args.out, f"{name}_iso.png"),
              "iso", corners)
        if name in ("torso", "head", "legs"):
            dup = make_section(objs[0])
            lo2, hi2 = bounds([dup])
            c2 = (lo2 + hi2) / 2
            shoot(sc, cam, c2, os.path.join(args.out, f"{name}_section.png"),
                  "front", corners_of(lo2, hi2))


if __name__ == "__main__":
    main()
