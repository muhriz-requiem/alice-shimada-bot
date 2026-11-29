"""Colour render of the VRM source (Cycles CPU, headless-safe).

Workbench shows form but no textures; this is for judging the *character*
(skin, hair, blouse, skirt, stripes) next to the printable parts.
"""
import argparse
import os
import sys

import bpy
from mathutils import Vector

VIEWS = {
    "front": ((0, -1, 0), (90, 0, 0)),
    "iso": ((0.62, -0.72, 0.26), (78, 0, 34)),
    "back": ((0, 1, 0), (90, 0, 180)),
    "right": ((1, 0, 0), (90, 0, 90)),
}


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--vrm", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--samples", type=int, default=48)
    args = ap.parse_args(argv)
    os.makedirs(args.out, exist_ok=True)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.preferences.addon_enable(module="bl_ext.blender_org.vrm")
    bpy.ops.import_scene.vrm(filepath=args.vrm)

    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = args.samples
    sc.cycles.use_denoising = True
    sc.render.resolution_x, sc.render.resolution_y = 720, 1080
    sc.render.film_transparent = False
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"

    world = bpy.data.worlds.new("w")
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (0.30, 0.31, 0.34, 1.0)
    bg.inputs[1].default_value = 1.1
    sc.world = world

    def light(name, loc, energy, size):
        d = bpy.data.lights.new(name, "AREA")
        d.energy = energy
        d.size = size
        ob = bpy.data.objects.new(name, d)
        ob.location = loc
        sc.collection.objects.link(ob)
        ob.rotation_euler = (Vector((0, 0, 0.75)) - Vector(loc)).to_track_quat(
            "-Z", "Y").to_euler()
        return ob

    light("key", (-1.6, -2.2, 2.4), 900, 2.0)
    light("fill", (2.2, -1.4, 1.4), 320, 2.2)
    light("rim", (0.6, 2.4, 2.0), 500, 1.6)

    obj = [o for o in bpy.data.objects if o.type == "MESH"][0]
    lo = Vector((min(v[0] for v in obj.bound_box), min(v[1] for v in obj.bound_box),
                 min(v[2] for v in obj.bound_box)))
    hi = Vector((max(v[0] for v in obj.bound_box), max(v[1] for v in obj.bound_box),
                 max(v[2] for v in obj.bound_box)))
    center = (lo + hi) / 2
    span = max((hi - lo)) * 1.12

    cd = bpy.data.cameras.new("cam")
    cd.type = "ORTHO"
    cd.ortho_scale = span
    cam = bpy.data.objects.new("cam", cd)
    sc.collection.objects.link(cam)
    sc.camera = cam

    for name, (d, rot) in VIEWS.items():
        dv = Vector(d).normalized()
        cam.location = center + dv * span * 4
        cam.rotation_euler = (-dv).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.join(args.out, f"src_{name}.png")
        bpy.ops.render.render(write_still=True)
        print("RENDER", name)


if __name__ == "__main__":
    main()
