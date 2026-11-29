"""Smoke test for the printable-figure scripts.

Catches the two failures that have actually cost time here:
  1. a module that fails at import (missing `math`, renamed helper)
  2. a pose naming a bone the armature does not have (silently ignored by
     apply_aim, so the limb simply does not move)

usage:
  blender -b --python selftest.py -- --vrm <path>
"""
import argparse
import importlib
import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

# preview_parts is deliberately excluded: it is a system-Python tool and needs
# PIL, which Blender's bundled interpreter does not ship.
MODULES = ["poses", "build_figure", "check_parts", "render_parts",
           "render_source", "pose_preview", "check_printability"]


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--vrm", required=True)
    args = ap.parse_args(argv)

    ok = True
    for name in MODULES:
        try:
            importlib.import_module(name)
            print(f"IMPORT ok    {name}")
        except Exception as exc:
            ok = False
            print(f"IMPORT FAIL  {name}: {exc}")

    from poses import POSES

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.preferences.addon_enable(module="bl_ext.blender_org.vrm")
    bpy.ops.import_scene.vrm(filepath=args.vrm)
    arm = next((o for o in bpy.data.objects if o.type == "ARMATURE"), None)
    if arm is None:
        print("ARMATURE FAIL none found")
        sys.exit(1)

    bones = set(arm.pose.bones.keys())
    for pose_name, pose in POSES.items():
        missing = [b for b in pose if b not in bones]
        if missing:
            ok = False
            print(f"POSE FAIL    {pose_name}: missing {missing}")
        else:
            print(f"POSE ok      {pose_name} ({len(pose)} bones)")

    print("SELFTEST", "PASS" if ok else "FAIL")
    if not ok:
        sys.exit(1)


if __name__ == "__main__":
    main()
