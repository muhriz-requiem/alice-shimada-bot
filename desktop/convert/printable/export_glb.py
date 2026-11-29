"""Export the printable assembly as a GLB plus a one-click 3D viewer.

Why: the STLs are print data - 8-10 MB each, no materials, millimetre units.
A GLB keeps the colour plan, is one file, and loads in a browser with orbit,
zoom and (on a phone) AR.

The viewer is a static HTML using <model-viewer> from a CDN, so it needs a
local web server: browsers refuse to fetch a .glb over file:// (CORS).
serve.cmd starts one and opens the page.

usage:
  blender -b --python export_glb.py -- --dir assets/print/v26 --out assets/print/preview_web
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

MM_TO_M = 0.001          # glTF is metres; a 210 mm figure must be 0.21
SMOOTH_ANGLE = math.radians(40.0)

HTML = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Alice Shimada - print preview</title>
<script type="module"
        src="https://unpkg.com/@google/model-viewer@3.5.0/dist/model-viewer.min.js"></script>
<style>
  html, body {{ margin: 0; height: 100%; background: #1b1d22; }}
  model-viewer {{ width: 100%; height: 100%; }}
  #hint {{
    position: fixed; left: 12px; bottom: 10px; color: #9aa0aa;
    font: 12px/1.4 system-ui, sans-serif;
  }}
</style>
</head>
<body>
<model-viewer src="{glb}" alt="Alice Shimada figure, printable assembly"
              camera-controls auto-rotate auto-rotate-delay="1500"
              rotation-per-second="18deg" shadow-intensity="0.8"
              environment-image="neutral" exposure="1.05"
              ar ar-modes="webxr scene-viewer quick-look"
              camera-orbit="18deg 78deg 0.62m" min-field-of-view="12deg">
</model-viewer>
<div id="hint">drag = orbit &middot; scroll = zoom &middot; right-drag = pan</div>
</body>
</html>
"""

SERVE = """@echo off
rem Serves this folder and opens the 3D viewer. Close the window to stop.
cd /d "%~dp0"
start "" http://localhost:8123/
python -m http.server 8123
"""


def material(name):
    key = f"glb_{name}"
    if key in bpy.data.materials:
        return bpy.data.materials[key]
    m = bpy.data.materials.new(key)
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    r, g, b = PALETTE[name]
    bsdf.inputs["Base Color"].default_value = (r, g, b, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.6
    bsdf.inputs["Metallic"].default_value = 0.0
    return m


def assign_single(ob, colour):
    ob.data.materials.clear()
    ob.data.materials.append(material(colour))


def assign_legs(ob):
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


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    os.makedirs(args.out, exist_ok=True)

    files = sorted(f for f in glob.glob(os.path.join(args.dir, "*.stl"))
                   if not f.endswith("_flat.stl"))
    if not files:
        raise SystemExit(f"no STL in {args.dir}")

    bpy.ops.wm.read_factory_settings(use_empty=True)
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
            bpy.ops.object.select_all(action="DESELECT")
            ob.select_set(True)
            bpy.context.view_layer.objects.active = ob
            if hasattr(bpy.ops.object, "shade_smooth_by_angle"):
                bpy.ops.object.shade_smooth_by_angle(angle=SMOOTH_ANGLE)
        print(f"GLB part {name}: {len(new)} mesh(es)")

    # glTF is metres and Y-up; Blender's exporter handles the axis swap.
    for ob in [o for o in bpy.data.objects if o.type == "MESH"]:
        ob.scale = (MM_TO_M,) * 3
        ob.location = [c * MM_TO_M for c in ob.location]
    bpy.context.view_layer.update()

    bpy.ops.object.select_all(action="SELECT")
    glb = os.path.join(args.out, "alice_v26.glb")
    bpy.ops.export_scene.gltf(
        filepath=glb,
        export_format="GLB",
        use_selection=True,
        export_apply=True,
        export_yup=True,
    )
    size = os.path.getsize(glb) / 1e6
    print(f"GLB wrote {glb} ({size:.1f} MB)")

    with open(os.path.join(args.out, "index.html"), "w", encoding="utf-8") as f:
        f.write(HTML.format(glb=os.path.basename(glb)))
    with open(os.path.join(args.out, "serve.cmd"), "w", encoding="ascii",
              newline="\r\n") as f:
        f.write(SERVE)
    print(f"VIEWER wrote index.html + serve.cmd -> {args.out}")


if __name__ == "__main__":
    main()
