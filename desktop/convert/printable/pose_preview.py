"""Pose preview loop: import the VRM once, then render each named pose.

Renders without baking, so switching poses is free (no re-import, no remesh).
Workbench, so a pose iteration is a few seconds.

usage:
  blender -b --python pose_preview.py -- --vrm <path> --out <dir> --poses probe_x,probe_y
"""
import argparse
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from poses import resolve, POSES, apply_aim  # noqa: E402


def reset_pose(arm):
    for pb in arm.pose.bones:
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)


def apply(arm, pose):
    """Thin wrapper so the previewer and the build share one implementation."""
    apply_aim(arm, pose)


def setup(res=(600, 900)):
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.image_settings.file_format = "PNG"
    sh = sc.display.shading
    sh.light = "STUDIO"
    sh.color_type = "SINGLE"
    sh.single_color = (0.80, 0.76, 0.71)
    sh.show_cavity = True
    sh.cavity_type = "BOTH"
    sh.show_shadows = True
    sh.show_object_outline = False
    w = bpy.data.worlds.new("w")
    w.color = (0.055, 0.06, 0.075)
    sc.world = w
    return sc


def shoot(sc, cam, center, span, path, rot_deg, direction):
    dv = Vector(direction).normalized()
    cam.location = center + dv * span * 4
    # derive the orientation from the direction; a camera looks down its -Z
    cam.rotation_euler = (-dv).to_track_quat("-Z", "Y").to_euler()
    cam.data.ortho_scale = span
    sc.render.filepath = path
    # Windows can leave the previous PNG locked; a failed write aborts the run
    if os.path.exists(path):
        try:
            os.remove(path)
        except OSError:
            pass
    bpy.ops.render.render(write_still=True)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--vrm", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--poses", default=",".join(POSES))
    args = ap.parse_args(argv)
    os.makedirs(args.out, exist_ok=True)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.preferences.addon_enable(module="bl_ext.blender_org.vrm")
    bpy.ops.import_scene.vrm(filepath=args.vrm)

    sc = setup()
    obj = [o for o in bpy.data.objects if o.type == "MESH"][0]
    arm = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]

    lo = Vector((min(v[0] for v in obj.bound_box), min(v[1] for v in obj.bound_box),
                 min(v[2] for v in obj.bound_box)))
    hi = Vector((max(v[0] for v in obj.bound_box), max(v[1] for v in obj.bound_box),
                 max(v[2] for v in obj.bound_box)))
    center = (lo + hi) / 2
    span = max((hi - lo)) * 1.25

    cd = bpy.data.cameras.new("cam")
    cd.type = "ORTHO"
    cam = bpy.data.objects.new("cam", cd)
    sc.collection.objects.link(cam)
    sc.camera = cam

    for name in [p for p in args.poses.split(",") if p]:
        apply(arm, resolve(name))
        shoot(sc, cam, center, span, os.path.join(args.out, f"pose_{name}_front.png"),
              (90, 0, 0), (0, -1, 0))
        shoot(sc, cam, center, span, os.path.join(args.out, f"pose_{name}_iso.png"),
              (72, 0, 34), (0.62, -0.72, 0.30))
        print("POSED", name)


if __name__ == "__main__":
    main()
