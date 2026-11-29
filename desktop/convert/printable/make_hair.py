"""Hair as solid clumps (v20). The card representation fails to slice in 7
forms (see BUILD.md "Sliceability findings"); this rebuilds the hair as closed
swept solids plus a skull-fitted cap, unioned by one voxel remesh.

Shape source: Kotobukiya 1/7 reference photos (front/back/side/closeups):
  - skull-hugging cap, black headband arc over the crown
  - 4 pointed bang locks: centre pair ends ABOVE the eye box (z >= 192.5),
    outer pair falls outside |x| = 10
  - 2 chin-length side locks in front of the ears
  - wide back mass, wavy pointed hem at mid-back, blown toward +X/+Y
  - one ribbon-tied twin-tail on her left (+X), S-curve out and down,
    plus a thinner sub-strand
  - small ribbons at both temples

Print space: millimetres, figure faces -Y, her left = +X. Every anchor is
measured from the head mesh (front_y / side_x / top_z), never assumed - the
posed head is slightly yawed.

Usage:
  blender -b --python make_hair.py -- --head assets/print/v19/head.stl \
      --out assets/print/hair_test
Importable: build_hair(head_obj, voxel_mm) -> hair object.
"""
import argparse
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def log(*a):
    print("[hair]", *a)


# ---------------------------------------------------------------- measures
def make_measures(head_obj):
    vs = [v.co for v in head_obj.data.vertices]

    def front_y(x, z, win=2.0):
        sel = [p.y for p in vs if abs(p.x - x) < win and abs(p.z - z) < win]
        return min(sel) if sel else None

    def side_x(z, y, sign, win=2.0):
        sel = [p.x for p in vs if abs(p.z - z) < win and abs(p.y - y) < win]
        if not sel:
            return None
        return min(sel) if sign < 0 else max(sel)

    def top_z(x, win=1.5):
        sel = [p for p in vs if abs(p.x - x) < win and -12.0 < p.y < 0.0]
        if not sel:
            return None
        m = max(sel, key=lambda p: p.z)
        return m.z, m.y

    return front_y, side_x, top_z


# ---------------------------------------------------------------- solids
def sweep(name, pts, profiles, n=10):
    """Closed loft: elliptical rings along a polyline, bridged with quads,
    single n-gon caps at both ends. profiles = [(half_w, half_t)] per point."""
    pts = [Vector(p) for p in pts]
    bm = bmesh.new()
    rings = []
    for i, p in enumerate(pts):
        if i == 0:
            t = (pts[1] - pts[0]).normalized()
        elif i == len(pts) - 1:
            t = (pts[-1] - pts[-2]).normalized()
        else:
            t = (pts[i + 1] - pts[i - 1]).normalized()
        q = t.to_track_quat("Z", "Y")
        ax = q @ Vector((1, 0, 0))
        ay = q @ Vector((0, 1, 0))
        w, th = profiles[i]
        ring = []
        for k in range(n):
            a = 2 * math.pi * k / n
            ring.append(bm.verts.new(p + ax * (w * math.cos(a))
                                     + ay * (th * math.sin(a))))
        rings.append(ring)
    for j in range(len(rings) - 1):
        for k in range(n):
            bm.faces.new((rings[j][k], rings[j][(k + 1) % n],
                          rings[j + 1][(k + 1) % n], rings[j + 1][k]))
    bm.faces.new(reversed(rings[0]))
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    return ob


def blob(name, centre, radii, rot=None):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=1.0)
    bmesh.ops.scale(bm, vec=radii, verts=bm.verts)
    if rot is not None:
        bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=rot, verts=bm.verts)
    bmesh.ops.translate(bm, vec=centre, verts=bm.verts)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    return ob


def taper(profiles, w0, t0, tip=0.25):
    """Linear taper from (w0,t0) to a near-point."""
    n = len(profiles)
    out = []
    for i in range(n):
        u = i / (n - 1)
        s = 1.0 - (1.0 - tip) * (u ** 1.4)
        out.append((w0 * s, t0 * s))
    return out


# ---------------------------------------------------------------- the hair
def build_hair(head_obj, voxel_mm=0.45):
    front_y, side_x, top_z = make_measures(head_obj)
    solids = []

    # 1. skull-fitted cap: copy the head's own surface outside the face
    #    window, solidify 2 mm outward. Perfect seat, no guesswork.
    me = head_obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    drop = []
    for f in bm.faces:
        c = f.calc_center_median()
        # curved hairline: high in the centre, lower at the temples, so the
        # cap rim reads as a hairline arc instead of a horizontal shelf
        hairline = 200.0 - 0.015 * c.x * c.x
        face_window = (c.y < -6.0 and c.z < hairline and abs(c.x) <= 13.0)
        neck_front = (c.z < 172.0 and c.y < -2.0)
        if face_window or neck_front:
            drop.append(f)
    bmesh.ops.delete(bm, geom=drop, context="FACES")
    loose = [v for v in bm.verts if not v.link_faces]
    if loose:
        bmesh.ops.delete(bm, geom=loose, context="VERTS")
    cap_me = bpy.data.meshes.new("hair_cap")
    bm.to_mesh(cap_me)
    bm.free()
    cap = bpy.data.objects.new("hair_cap", cap_me)
    bpy.context.collection.objects.link(cap)
    mod = cap.modifiers.new("sol", "SOLIDIFY")
    mod.thickness = 2.0
    mod.offset = 1.0
    # NOT use_even_offset: the cap rim is a jagged voxel staircase, and the
    # even-offset miter divides by cos(normal angle) - at rim corners that
    # spiked vertices to x = -140 (measured). Plain normal offset is bounded
    # by the thickness; the voxel union cleans the rim afterwards.
    mod.use_even_offset = False
    bpy.context.view_layer.objects.active = cap
    bpy.ops.object.modifier_apply(modifier=mod.name)
    cv = [v.co for v in cap.data.vertices]
    log(f"cap: {len(cap.data.polygons)} polys from skull surface, "
        f"x {min(p.x for p in cv):.1f}..{max(p.x for p in cv):.1f} "
        f"y {min(p.y for p in cv):.1f}..{max(p.y for p in cv):.1f} "
        f"z {min(p.z for p in cv):.1f}..{max(p.z for p in cv):.1f}")
    solids.append(cap)

    # 2. headband: arc riding the measured crown, 0.5 mm embedded
    band_pts, band_prof = [], []
    for xc in (-16, -12, -8, -4, 0, 4, 8, 12, 16):
        tz = top_z(xc)
        if tz is None:
            continue
        z, y = tz
        # cap shell is 2 mm proud of the skull: the band must sit ABOVE that
        # (skull + 2.4) or it is buried inside the cap and reads as a facet
        band_pts.append((xc, y, z + 2.4))
        band_prof.append((0.9, 1.6))   # half-thickness Z, half-width Y
    solids.append(sweep("band", band_pts, band_prof, n=8))

    # 3. bangs: centre pair stops above the eye box, outer pair outside it
    bangs = [
        # (x_start, x_end, z_tip, half_w). Widths overlap at the hairline so
        # the fringe is continuous there and only separates into tips lower
        # down - otherwise the cap rim shows between locks as a flat brim.
        (-4.2, -5.0, 192.8, 4.2),
        (4.2, 5.0, 192.8, 4.2),
        (-11.0, -15.0, 178.0, 3.2),
        (11.0, 15.0, 178.0, 3.2),
    ]
    for i, (x0, x1, zt, w) in enumerate(bangs):
        fy = front_y(x0, 200.0)
        if fy is None:
            fy = -18.0
        # proud of the cap OUTER surface (fy - 2): at fy - 1 the locks were
        # buried in the 2 mm shell and only 4 mm of tip showed below the rim
        if abs(x1) <= 10.0:
            pts = [(x0, fy - 2.5, 201.0), (x0, fy - 2.8, 196.0),
                   (x1, fy - 3.0, zt)]
        else:
            pts = [(x0, fy - 2.5, 201.0), ((x0 + x1) / 2, fy - 2.0, 191.0),
                   (x1, fy + 1.5, 184.0), (x1, fy + 2.5, zt)]
        solids.append(sweep(f"bang{i}", pts, taper(pts, w, 1.3), n=10))

    # 4. side locks in front of the ears, chin length, curved toward the cheek
    for sgn in (-1, 1):
        sx = side_x(190.0, -8.0, sgn)
        if sx is None:
            sx = 17.0 * sgn
        x = sx - 0.5 * sgn
        pts = [(x, -8.0, 191.0), (x + 1.2 * sgn, -10.0, 183.0),
               (x + 1.2 * sgn, -11.0, 176.0), (x + 0.2 * sgn, -9.5, 170.0)]
        solids.append(sweep(f"side{'L' if sgn < 0 else 'R'}", pts,
                            taper(pts, 3.2, 1.2), n=10))

    # 5. back mass: wide loft down the back, blown +X/+Y, overlapping the cap.
    #    Width waves and a curved blow keep the silhouette from reading as a
    #    flat sail (first build's straight-sided plank).
    # first rings stay INSIDE the cap shell so the mass emerges from the dome
    # on a curve; a proud flat top cap read as a horizontal seam from the back
    # convex blow-out curve in y: a linear y ramp read as a flat sail from the
    # side (matched-scale comparison against reference 05/06)
    mass_pts = [(0, -0.5, 203), (0, 7.0, 196), (0.5, 10.0, 190),
                (1.5, 12.5, 178), (2.5, 15.0, 166), (3.5, 18.0, 154),
                (4.5, 20.0, 147), (5.0, 21.0, 144)]
    mass_prof = [(4.0, 1.5), (9.0, 3.0), (14.5, 4.6), (16.0, 4.4),
                 (15.0, 4.0), (15.5, 3.6), (13.0, 3.0), (10.0, 2.6)]
    solids.append(sweep("backmass", mass_pts, mass_prof, n=16))
    # strand grooves: 3 shallow ridges down the back face so the mass reads as
    # separate locks, not one slab (reference 07)
    for i, xr in enumerate((-8, 0, 8)):
        pts = [(xr, 12.0, 192), (xr + 0.5, 15.0, 178), (xr + 1.0, 18.0, 164),
               (xr + 1.5, 20.5, 152)]
        solids.append(sweep(f"groove{i}", pts,
                            [(2.2, 1.6), (2.4, 1.6), (2.4, 1.6), (1.6, 1.2)],
                            n=8))
    # wavy pointed hem: 6 long locks (reference locks are 15-20 mm, not the
    # 8 mm cones of the first build), S-curved in y, varying length
    for i, (xt, zl) in enumerate(((-11, 134.0), (-5, 138.0), (1, 132.5),
                                  (7, 136.0), (12, 133.5), (16, 139.0))):
        pts = [(xt, 16.0, 154.0), (xt + 1.0, 19.0, 146.0),
               (xt + 2.5, 21.0, (146 + zl) / 2), (xt + 4.0, 22.5, zl)]
        solids.append(sweep(f"tip{i}", pts, taper(pts, 2.8, 2.2), n=10))

    # 6. twin-tail on her left (+X): knot at the measured side surface,
    #    S-curve out/down, thinner sub-strand
    tx = side_x(192.0, 2.0, +1)
    if tx is None:
        tx = 14.0
    tie = (tx - 0.5, 2.0, 192.0)
    tail_pts = [tie, (tx + 6, 6, 186), (tx + 10, 10, 178),
                (tx + 13, 13, 169), (tx + 12, 17, 161), (tx + 15, 20, 156),
                (tx + 18, 22, 158)]
    solids.append(sweep("twintail", tail_pts,
                        [(3.6, 3.6), (3.2, 3.2), (2.8, 2.8), (2.2, 2.2),
                         (1.6, 1.6), (1.0, 1.0), (0.35, 0.35)], n=12))
    sub_pts = [(tx + 9, 9, 179), (tx + 13, 12, 171),
               (tx + 14, 16, 163), (tx + 17, 19, 161)]
    solids.append(sweep("tailsub", sub_pts,
                        [(1.8, 1.8), (1.5, 1.5), (1.0, 1.0), (0.3, 0.3)], n=8))

    # 7. ribbons: knot + two wings + one hanging tail, >=1.5 mm thick
    def ribbon(name, c, out_dir):
        c = Vector(c)
        d = Vector(out_dir).normalized()
        side = d.cross(Vector((0, 0, 1.0))).normalized()
        solids.append(blob(name + "_knot", c, (1.3, 1.3, 1.3)))
        for j, sgn in enumerate((-1, 1)):
            # fan the two wings apart sideways; coincident wings (same centre)
            # read as one ball, measured in the first build
            rot = (Matrix.Rotation(0.5 * sgn, 3, "Z")
                   @ Matrix.Rotation(0.5, 3, "X"))
            wing_c = c + d * 2.0 + side * (1.4 * sgn) + Vector((0, 0, 0.8))
            solids.append(blob(name + f"_wing{j}", wing_c, (2.6, 0.8, 1.5),
                               rot))
        tail_pts = [c + Vector((0, 0, -0.5)), c + d * 1.0 + Vector((0, 0, -3)),
                    c + d * 1.5 + Vector((0, 0, -6))]
        solids.append(sweep(name + "_ribtail", tail_pts,
                            [(1.0, 0.8), (0.9, 0.8), (0.3, 0.3)], n=6))

    lx = side_x(192.0, -6.0, -1)
    if lx is None:
        lx = -18.0
    ribbon("ribL", (lx + 0.5, -6.0, 192.0), (-1, -0.3, 0))
    ribbon("ribR", (tx + 0.5, 2.0, 193.5), (1, 0.3, 0))

    # union: one voxel remesh over the joined closed solids
    bpy.ops.object.select_all(action="DESELECT")
    for o in solids:
        o.select_set(True)
    bpy.context.view_layer.objects.active = solids[0]
    bpy.ops.object.join()
    hair = bpy.context.view_layer.objects.active
    hair.name = "hair"
    rm = hair.modifiers.new("union", "REMESH")
    rm.mode = "VOXEL"
    rm.voxel_size = voxel_mm
    rm.use_smooth_shade = True
    bpy.ops.object.modifier_apply(modifier=rm.name)
    log(f"union @{voxel_mm:.2f} mm -> {len(hair.data.polygons)} polys")

    from build_figure import mesh_volume, smooth_all
    smooth_all(hair, iterations=1, factor=0.2)
    d = hair.dimensions
    log(f"hair dims {d.x:.1f} x {d.y:.1f} x {d.z:.1f} mm, "
        f"volume {mesh_volume(hair.data):.1f} cm3")
    return hair


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--head", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--voxel", type=float, default=0.45)
    args = ap.parse_args(argv)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.wm.stl_import(filepath=args.head)
    head = [o for o in bpy.data.objects if o.type == "MESH"][0]
    hair = build_hair(head, args.voxel)
    os.makedirs(args.out, exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    hair.select_set(True)
    bpy.context.view_layer.objects.active = hair
    path = os.path.join(args.out, "hair.stl")
    bpy.ops.wm.stl_export(filepath=path, export_selected_objects=True,
                          ascii_format=False)
    log(f"wrote {path}")


if __name__ == "__main__":
    main()
