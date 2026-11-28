"""Wall-thickness and overhang analysis of the printable parts.

Two questions a render cannot answer and a manifold check does not:

  thickness  - for sampled surface points, cast a ray inward along -normal and
               measure how far it travels before exiting. That is the local
               wall thickness. Report percentiles, not just an average: one
               thin spot ruins a print while the mean looks healthy.
  overhang   - fraction of surface area whose normal points down far enough to
               need support (n.z < -0.4). Decides whether a pose is printable.

usage:
  blender -b --python check_printability.py -- --dir assets/print/parts --min 0.45
"""
import argparse
import glob
import math
import os
import random
import sys

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

SAMPLES = 20000


def import_stl(path):
    op = getattr(bpy.ops.wm, "stl_import", None) or getattr(bpy.ops.import_mesh, "stl", None)
    before = set(bpy.data.objects)
    op(filepath=path)
    new = [o for o in bpy.data.objects if o not in before and o.type == "MESH"]
    return new[0]


def analyse(path, min_mm):
    obj = import_stl(path)
    me = obj.data
    bvh = BVHTree.FromObject(obj, bpy.context.evaluated_depsgraph_get())

    total_area = 0.0
    over_area = 0.0
    for p in me.polygons:
        total_area += p.area
        if p.normal.z < -0.4:
            over_area += p.area

    n = len(me.polygons)
    idx = random.sample(range(n), min(SAMPLES, n))
    thick = []
    misses = 0
    for i in idx:
        p = me.polygons[i]
        c = p.center
        nrm = p.normal
        if nrm.length < 1e-6:
            continue
        origin = c - nrm * 0.01
        hit = bvh.ray_cast(origin, -nrm, 20.0)
        if hit[0] is None:
            misses += 1
            continue
        thick.append((hit[0] - origin).length + 0.01)

    thick.sort()
    if not thick:
        print(f"{os.path.basename(path):<14} no hits")
        return
    def pct(q):
        return thick[max(0, min(len(thick) - 1, int(q * len(thick))))]

    below = sum(1 for t in thick if t < min_mm) / len(thick) * 100
    print(f"{os.path.basename(path):<14} "
          f"thick P1={pct(0.01):5.2f} P5={pct(0.05):5.2f} P50={pct(0.50):5.2f} "
          f"P95={pct(0.95):5.2f} mm | {below:5.1f}% < {min_mm} mm | "
          f"overhang {over_area / max(total_area, 1e-9) * 100:4.1f}% area | "
          f"rays_missed={misses}")

    bpy.data.objects.remove(obj, do_unlink=True)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    ap.add_argument("--min", type=float, default=0.45, help="nozzle-safe minimum")
    args = ap.parse_args(argv)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    random.seed(7)
    files = sorted(glob.glob(os.path.join(args.dir, "*.stl")))
    if not files:
        raise SystemExit(f"no STL in {args.dir}")
    print(f"THICKNESS min={args.min}mm samples={SAMPLES}")
    for f in files:
        analyse(f, args.min)


if __name__ == "__main__":
    main()
