"""Headless VRM -> printable figure parts.

Pipeline:
  import VRM -> drop decal/interior materials -> body edits (bust, crotch)
  -> pose + bake -> scale to print size (mm) -> voxel remesh (unifies the 7,631
  shells) -> boolean-intersect into parts -> watertight STL per part

Face: the eye lenses (9/10), mouth (3) and highlight (11) are KEPT. They are
patches that plug openings in the face skin; dropping them prints a skull.
No socket is carved - the waterslide film sits on the lens bulge.

Everything after import is in MILLIMETRES as Blender units, because slicers
read STL as 1 unit = 1 mm. Do not switch this back to metres.

Usage (from the repo root):
  blender -b --python desktop/convert/printable/build_figure.py -- \
      --vrm "assets/models/Alice VRM/Alice_original.vrm" \
      --out assets/print/parts --height 210 --voxel 0.35
"""
import argparse
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

ADDON = "bl_ext.blender_org.vrm"
ADDONS_EXTRA = ("bl_ext.blender_org.print3d_toolbox",)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Materials that must not reach a printed solid. See printable/README.md.
#
# 3 (mouth) and 9/10 (eye lenses) are NOT decals to drop: they are the patches
# that plug openings in the face skin. The source face has 8,088 boundary edges
# and the eye/mouth openings are bordered by materials 13+9/10 and 13+3. Drop
# them and the holes get capped flat by close_mesh; carve the sockets on top and
# the head prints as a skull - two empty sockets and a mouth pit. Keeping them
# closes the face with its intended curvature and the eye gets a real lens bulge
# for the waterslide decal to sit on.
DROP_MATERIALS = {
    1, 2,            # bust alpha overlays
    6,               # nip decal
    12,              # eyebrows (thin overlay, painted back on)
    14, 15,          # kupa decal
    18, 19,          # pants, bra (hidden interior)
}
# NOTE: 4 and 13 are both head skin, not overlays. Dropping 13 leaves a mask.

# Cut ranges as fractions of total height. Measured on the IMPORTED mesh,
# which the VRM importer re-poses: arms come out horizontal at z 151-166 mm and
# the neck is a clear pinch at z 167-172 mm (width drops to ~20 mm).
#   neck 167.9 mm -> 0.815 (fraction of span, from z_min = -3.3 mm)
#   skirt hem 54.5 mm -> 0.275
PART_CUTS = [
    ("head", 0.815, 1.02),
    ("torso", 0.275, 0.815),
    ("legs", -0.02, 0.275),
]


def log(*a):
    print("[figure]", *a)


def import_vrm(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    try:
        bpy.ops.preferences.addon_enable(module=ADDON)
    except Exception as exc:
        raise SystemExit(f"VRM addon not available: {exc}")
    bpy.ops.import_scene.vrm(filepath=path)
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    if not meshes:
        raise SystemExit("VRM import produced no mesh")
    return meshes[0]


def flatten_bust(obj, z0=143.0, z1=170.0, x_max=24.0, y_plane=9.0,
                 front_sign=1.0, strength=0.9):
    """Flatten the chest. Must run in the REST pose: after posing, the folded
    arms sit in front of the chest and any depth test would catch them too.

    y_plane is the allowed protrusion *in front of the body axis*, in the same
    units as the mesh. front_sign says which way "front" points in local space,
    because that space is rotated 180 deg about Z relative to world.
    """
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    zc = (z0 + z1) / 2.0
    half = max(1e-6, (z1 - z0) / 2.0)
    moved = 0
    for v in bm.verts:
        if not (z0 <= v.co.z <= z1):
            continue
        ax = abs(v.co.x)
        if ax > x_max:
            continue
        d = front_sign * v.co.y
        if d <= y_plane:
            continue
        fx = 1.0 - (ax / x_max) ** 4
        fz = 1.0 - (abs(v.co.z - zc) / half) ** 4
        w = max(0.0, min(fx, fz)) * strength
        if w <= 0.0:
            continue
        v.co.y = front_sign * (d + (y_plane - d) * w)
        moved += 1
    bm.to_mesh(me)
    bm.free()
    me.update()
    log(f"bust flattened: {moved} verts pulled to {y_plane:.4f}")


def smooth_crotch(obj, z0=70.0, z1=104.0, x_max=16.0, iterations=10,
                  factor=0.7):
    """The body mesh models a prominent crotch bulge plus a crease. Dropping
    the kupa2 decal removes the texture but not the geometry, so it still reads
    as anatomy. Smooth it into a neutral rounded form.

    Done in bmesh, NOT with a Smooth modifier: at this point the armature
    modifier is still in the stack, and applying a later modifier bakes the
    current pose into the mesh - which then gets applied a second time by
    pose_and_bake() and throws vertices tens of millimetres away.
    """
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    zc = (z0 + z1) / 2.0
    half = max(1e-6, (z1 - z0) / 2.0)

    sel = {}
    for v in bm.verts:
        if not (z0 <= v.co.z <= z1):
            continue
        ax = abs(v.co.x)
        if ax > x_max:
            continue
        fx = max(0.0, 1.0 - (ax / x_max) ** 2)
        fz = max(0.0, 1.0 - (abs(v.co.z - zc) / half) ** 2)
        w = fx * fz
        if w > 0.02:
            sel[v] = w
    if not sel:
        bm.free()
        log("crotch region empty; nothing smoothed")
        return

    for _ in range(iterations):
        moves = {}
        for v, w in sel.items():
            nb = [e.other_vert(v).co for e in v.link_edges]
            if not nb:
                continue
            avg = Vector((0.0, 0.0, 0.0))
            for c in nb:
                avg += c
            avg /= len(nb)
            moves[v] = v.co.lerp(avg, factor * w)
        for v, co in moves.items():
            v.co = co

    bm.to_mesh(me)
    bm.free()
    me.update()
    log(f"crotch smoothed: {len(sel)} verts, {iterations} bmesh iters")


def smooth_nose(obj, front_sign, sf, z0=1.168, z1=1.194, x_max_mm=4.5,
                front_min=0.075, bump_mm=1.0):
    """The source nose is a wedge that prints as a thin fin.

    v21 tried a region Laplacian and FALSIFIED it: protrusion went UP
    (20.69 -> 20.97 mm), head volume collapsed 11.4 -> 7.1 cm3 and the remesh
    zippered two valence-36 edges. A Laplacian can invert a thin wedge (tip
    pushed past its base), self-intersecting the face shell. Do not retry it.

    v22 instead CLAMPS the fin back to a controlled rounded bump over the local
    cheek plane: each selected vert moves backward only, by w * max(0, depth -
    cap), where cap = cheek plane + a gaussian bump. Bounded and monotone, so
    it cannot invert or self-intersect. The band sits between the mouth mark
    (z 1.161) and the eye marks (z 1.198); only front-facing verts are touched.
    """
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    x_max = x_max_mm / sf
    zc = (z0 + z1) / 2.0
    half = max(1e-6, (z1 - z0) / 2.0)

    sel = {}
    for v in bm.verts:
        if not (z0 <= v.co.z <= z1):
            continue
        if front_sign * v.co.y < front_min:
            continue
        ax = abs(v.co.x)
        if ax > x_max:
            continue
        fx = max(0.0, 1.0 - (ax / x_max) ** 2)
        fz = max(0.0, 1.0 - (abs(v.co.z - zc) / half) ** 2)
        # saturate the core at 1 so the fin tip is fully clamped; v22's plain
        # fx*fz left the tip (near a band edge) only partly moved
        w = min(1.0, fx * fz * 2.5)
        if w > 0.02:
            sel[v] = w
    if not sel:
        bm.free()
        log("nose region empty; nothing smoothed")
        return

    # local central-face plane just outside the nose (|x| 3-5 mm). v22 used the
    # cheek (|x| 6-10) which recedes ~4 mm, so its cap dished the target.
    cheek = [front_sign * v.co.y for v in bm.verts
             if z0 <= v.co.z <= z1
             and 3.0 / sf <= abs(v.co.x) <= 5.0 / sf
             and front_sign * v.co.y > front_min]
    plane = sum(cheek) / len(cheek) if cheek else front_min
    before = max(front_sign * v.co.y for v in sel) * sf
    moved = 0
    for v, w in sel.items():
        gx = math.exp(-((v.co.x / (2.5 / sf)) ** 2))
        gz = math.exp(-(((v.co.z - zc) / (half * 0.8)) ** 2))
        cap = plane + (bump_mm / sf) * gx * gz
        d = front_sign * v.co.y
        if d > cap:
            v.co.y -= front_sign * w * (d - cap)
            moved += 1
    after = max(front_sign * v.co.y for v in sel) * sf
    bm.to_mesh(me)
    bm.free()
    me.update()
    log(f"nose clamped to bump: {moved}/{len(sel)} verts, cheek plane "
        f"{plane * sf:.2f} mm, protrusion {before:.2f} -> {after:.2f} mm "
        f"(target <= {plane * sf + bump_mm:.2f})")


FACE_MARKS = {"eye_l": 9, "eye_r": 10, "mouth": 3}


def collect_face_marks(obj):
    """Record where the eye and mouth decals sit BEFORE they are dropped. Those
    coordinates are the artist's own feature placement, so they beat eyeballing
    socket positions later.

    Also returns the FRONT SIGN. The mesh's local space here is rotated 180 deg
    about Z relative to world (prepare() applies that transform), so "front" is
    +Y in this space and -Y afterwards. Getting this wrong silently flattens
    the back instead of the bust.
    """
    me = obj.data
    marks = {}
    for name, mi in FACE_MARKS.items():
        vs = set()
        for p in me.polygons:
            if p.material_index == mi:
                vs.update(p.vertices)
        if not vs:
            continue
        pts = [me.vertices[i].co for i in vs]
        cx = sum(p.x for p in pts) / len(pts)
        cy = sum(p.y for p in pts) / len(pts)
        cz = sum(p.z for p in pts) / len(pts)
        rx = max(abs(p.x - cx) for p in pts)
        rz = max(abs(p.z - cz) for p in pts)
        marks[name] = (cx, cy, cz, rx, rz)
        log(f"face mark {name}: centre=({cx:.3f},{cy:.3f},{cz:.3f}) "
            f"r=({rx:.3f},{rz:.3f})")

    centre_y = sum(v.co.y for v in me.vertices) / max(1, len(me.vertices))
    eye_y = marks.get("eye_l", marks.get("eye_r", (0, centre_y, 0)))[1]
    front_sign = 1.0 if eye_y > centre_y else -1.0
    log(f"front sign = {front_sign:+.0f} (eyes y={eye_y:.3f}, "
        f"body y={centre_y:.3f})")
    return marks, front_sign


def carve_face(obj, marks, depth, front_sign=1.0, strength=0.9):
    """Shallow elliptical recesses where the decals were, so waterslide eyes
    and mouth have a seat instead of floating on a blank curve.

    Front is -Y, so pushing +Y pushes INTO the head."""
    if not marks:
        return
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    total = 0
    for name, (cx, cy, cz, rx, rz) in marks.items():
        ax = max(rx * 1.15, 1e-4)
        az = max(rz * 1.15, 1e-4)
        d = depth * (0.6 if name == "mouth" else 1.0)
        for v in bm.verts:
            dx = (v.co.x - cx) / ax
            dz = (v.co.z - cz) / az
            r2 = dx * dx + dz * dz
            if r2 > 1.0:
                continue
            if front_sign * (v.co.y - cy) < -az:
                continue          # don't touch the back of the head
            v.co.y -= front_sign * d * (1.0 - r2) * strength
            total += 1
    bm.to_mesh(me)
    bm.free()
    me.update()
    log(f"face sockets carved: {total} verts, depth {depth * 1000:.2f} mm (native)")


def flatten_features(obj, marks, front_sign, sf, strength=0.95,
                     max_shift_mm=2.0, mouth_mm=(3.6, 2.6), front_min=0.070):
    """Flatten the eyes and mouth onto local planes, with a smooth rim.

    Requested: nothing raised. Eyelid, lash line and smile come from ink/paint.

    History of this function, measured:
      v33  30-iteration Laplacian: head volume 11.4 -> 5.6 cm3 (face caved in),
           90 non-manifold. A Laplacian shrinks toward neighbours; it cannot
           flatten a pad without pulling the whole panel inward.
      v34  plane fit with a hard 1.35-radius rim: mouth fixed, but ragged folds
           where the flattened ellipse met the cheeks, and the chin
           over-flattened because the mouth mark is the 20 mm patch, not the
           lips (4.5 mm shift).

    So: a smoothstep rim (zero slope at the boundary, so no fold), a per-feature
    radius, and the mouth driven by an explicit lip-sized ellipse rather than by
    its patch mark.
    """
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()

    def fit_plane(pts):
        import numpy as np
        n = len(pts)
        sx = sum(p.x for p in pts); sz = sum(p.z for p in pts); sy = sum(p.y for p in pts)
        sxx = sum(p.x * p.x for p in pts); szz = sum(p.z * p.z for p in pts)
        sxz = sum(p.x * p.z for p in pts)
        sxy = sum(p.x * p.y for p in pts); szy = sum(p.z * p.y for p in pts)
        A = np.array([[n, sx, sz], [sx, sxx, sxz], [sz, sxz, szz]], dtype=float)
        rhs = np.array([sy, sxy, szy], dtype=float)
        try:
            a, b, c = np.linalg.solve(A, rhs)
        except np.linalg.LinAlgError:
            a, b, c = sy / max(1, n), 0.0, 0.0
        return float(a), float(b), float(c)

    done = 0
    for name, (cx, cy, cz, rx, rz) in marks.items():
        if name == "mouth":
            ax, az = mouth_mm[0] / sf, mouth_mm[1] / sf
        else:
            ax, az = max(rx, 1e-6) * 1.7, max(rz, 1e-6) * 1.7

        ring = [v.co for v in bm.verts
                if front_sign * (v.co.y - cy) > 0.0
                and 1.0 <= math.hypot((v.co.x - cx) / ax, (v.co.z - cz) / az) <= 1.6]
        if len(ring) < 12:
            log(f"  {name}: too few ring verts ({len(ring)}); skipped")
            continue
        a, b, c = fit_plane(ring)

        moved = 0
        worst = 0.0
        cap = max_shift_mm / sf
        for v in bm.verts:
            if front_sign * (v.co.y - cy) < 0.0:
                continue
            r = math.hypot((v.co.x - cx) / ax, (v.co.z - cz) / az)
            if r >= 1.0:
                continue
            t = 1.0 - r * r
            w = strength * t * t
            d = (a + b * v.co.x + c * v.co.z) - v.co.y
            d = max(-cap, min(cap, d))
            v.co.y += d * w
            moved += 1
            worst = max(worst, abs(d * w))
        resid = max((abs(v.co.y - (a + b * v.co.x + c * v.co.z))
                     for v in bm.verts
                     if front_sign * (v.co.y - cy) > 0.0
                     and math.hypot((v.co.x - cx) / ax, (v.co.z - cz) / az) < 0.7),
                    default=0.0) * sf
        done += 1
        log(f"  {name}: radius {ax * sf:.1f}x{az * sf:.1f} mm, moved {moved}, "
            f"max shift {worst * sf:.2f} mm, residual {resid:.2f} mm")

    bm.to_mesh(me)
    bm.free()
    me.update()
    log(f"face flattened: {done} features, smoothstep rim, no ridges added")


def flatten_face(obj, front_sign, sf, x_max_mm=15.0, z0_mm=170.0,
                 z1_mm=196.0, iterations=30, factor=0.7, front_min=0.070):
    """Make the eye and mouth area one smooth, essentially flat panel.

    Requested by the user: nothing raised. The eyelid, lash line and smile are
    carried by the decal and by paint, so the geometry must not add pads, rims
    or ridges that would fight the decal or cast their own shadows.

    Why the existing face does not satisfy that: the eye lenses (materials 9/10)
    and the mouth (3) are patches plugged into holes, so after remeshing they
    read as raised pads with rims, and the mouth as a blob. A Laplacian over the
    whole face region is the only cheap way to erase them while keeping the
    skull: it flattens the pads toward the surrounding surface without cutting
    holes (the v18 lesson: dropping the patches printed a skull).

    The weight fades at the region edge, so the panel blends into the cheeks
    instead of ending in a step.
    """
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    xm = x_max_mm / sf
    z0, z1 = z0_mm / sf, z1_mm / sf

    sel = {}
    for v in bm.verts:
        if not (z0 <= v.co.z <= z1):
            continue
        if abs(v.co.x) > xm:
            continue
        if front_sign * v.co.y < front_min:
            continue
        fx = 1.0 - (abs(v.co.x) / xm) ** 4
        fz = min((v.co.z - z0) / 0.15, (z1 - v.co.z) / 0.15)
        w = max(0.0, min(fx, fz, 1.0))
        if w > 0.02:
            sel[v] = w
    if not sel:
        bm.free()
        log("face region empty; nothing flattened")
        return

    def relief():
        eye = [front_sign * v.co.y for v in sel
               if abs(v.co.x) < 0.030]
        return (max(eye) - min(eye)) * sf if eye else 0.0

    before = relief()
    for _ in range(iterations):
        moves = {}
        for v, w in sel.items():
            nb = [e.other_vert(v).co for e in v.link_edges]
            if not nb:
                continue
            avg = Vector((0.0, 0.0, 0.0))
            for c in nb:
                avg += c
            avg /= len(nb)
            moves[v] = v.co.lerp(avg, factor * w)
        for v, co in moves.items():
            v.co = co
    after = relief()
    bm.to_mesh(me)
    bm.free()
    me.update()
    log(f"face flattened: {len(sel)} verts, {iterations} iters, "
        f"relief {before:.2f} -> {after:.2f} mm (no added ridges)")


FACE_SKIN = {4, 13}       # face shell, head skin


def smooth_face(obj, front_sign, iterations=6, factor=0.5):
    """Blend the patch seams out of the face SKIN.

    Measured on v29 (head voxelled at 0.3 mm): the finer voxel holds more relief
    (+0.35 mm on the lid) but also exposes the source's construction - a raised
    rim around each lens patch and a jagged mouth patch, because this VRM's face
    is a flat-ish plane with decal patches glued into its openings, not a sculpt.

    A finer voxel therefore reads MORE like a doll, not more like the figure.
    This pass smooths only the skin (materials 4/13) on the front of the face:
    the lens and mouth patches keep their bulge, while the skin is pulled up to
    their rims, so the seams become gentle blends instead of steps.
    """
    me = obj.data
    skin_v = set()
    for p in me.polygons:
        if p.material_index in FACE_SKIN:
            skin_v.update(p.vertices)
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    sel = {}
    for i in skin_v:
        v = bm.verts[i]
        if front_sign * v.co.y < 0.06:
            continue                      # front of the face only
        if abs(v.co.x) > 0.038 or not (1.135 <= v.co.z <= 1.225):
            continue
        sel[v] = 1.0
    if not sel:
        bm.free()
        log("face skin region empty; nothing smoothed")
        return
    for _ in range(iterations):
        moves = {}
        for v in sel:
            nb = [e.other_vert(v).co for e in v.link_edges]
            if not nb:
                continue
            avg = Vector((0.0, 0.0, 0.0))
            for c in nb:
                avg += c
            avg /= len(nb)
            moves[v] = v.co.lerp(avg, factor)
        for v, co in moves.items():
            v.co = co
    bm.to_mesh(me)
    bm.free()
    me.update()
    log(f"face skin smoothed: {len(sel)} verts, {iterations} iters "
        f"(lens and mouth patches untouched)")


def smooth_mouth(obj, marks, front_sign, sf, bump_mm=1.2,
                 core_x_mm=4.5, core_z_mm=4.0, rim_x_mm=(5.0, 8.0)):
    """Pull the mouth patch back to a shallow lip.

    Measured on v24's head: at mouth height the surface bulges 3.4 mm at x=0
    relative to the cheeks 4 mm away (front y -14.25 vs ~-10.9), with a 2 mm
    groove at z 176. That bulge is material 3's own curvature - the 20.5 mm
    patch that plugs the mouth opening - and it reads as a muzzle.

    Same bounded backward-only clamp as the nose: it cannot invert the surface.
    The cap plane comes from the cheeks around the mouth, not from a guess.
    """
    mark = marks.get("mouth")
    if mark is None:
        log("no mouth mark; skipping mouth clamp")
        return
    cx, cy, cz, rx, rz = mark
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()

    ax = core_x_mm / sf
    az = core_z_mm / sf
    sel = {}
    for v in bm.verts:
        dx = (v.co.x - cx) / ax
        dz = (v.co.z - cz) / az
        r2 = dx * dx + dz * dz
        if r2 > 1.0:
            continue
        if front_sign * (v.co.y - cy) < 0.0:
            continue
        w = min(1.0, (1.0 - r2) * 3.0)
        if w > 0.02:
            sel[v] = w
    if not sel:
        bm.free()
        log("mouth region empty; nothing clamped")
        return

    lo, hi = (x / sf for x in rim_x_mm)
    rim = [front_sign * v.co.y for v in bm.verts
           if cz - az <= v.co.z <= cz + az
           and lo <= abs(v.co.x) <= hi
           and front_sign * v.co.y > 0.0]
    plane = sum(rim) / len(rim) if rim else front_sign * cy
    before = max(front_sign * v.co.y for v in sel) * sf
    moved = 0
    for v, w in sel.items():
        d = front_sign * v.co.y
        cap = plane + bump_mm / sf
        if d > cap:
            v.co.y -= front_sign * w * (d - cap)
            moved += 1
    after = max(front_sign * v.co.y for v in sel) * sf
    bm.to_mesh(me)
    bm.free()
    me.update()
    log(f"mouth clamped: {moved}/{len(sel)} verts, cheek plane "
        f"{plane * sf:.2f} mm, bulge {before:.2f} -> {after:.2f} mm")


def add_eyelid_ridge(obj, marks, front_sign, height_mm, sf, band=0.22,
                     inner=0.90, outer=1.26):
    """Raise a lid ridge along the upper arc of each eye lens.

    Why: the lens bulge gives the decal a seat, but the eye has no lid edge, so
    a flat decal on a smooth curve reads as a sticker. A ridge above the lens
    gives the upper lash line a real edge to sit under.

    Size is an empirical constraint, not a preference: the head is voxel-remeshed
    at 0.5 mm, and this project already measured that a sub-voxel feature is
    smoothed away (the 0.9 mm socket survived, a 0.25 mm one did not). A 0.4 mm
    ridge therefore only exists as a suggestion; the default is 0.7 mm and the
    build logs the relief actually measured on the exported head.

    Geometry is displacement OUTWARD only (front direction), with a smooth
    radial falloff, so it cannot invert the surface the way v21's Laplacian did.
    Runs in native units, before the pose bake and the scale.
    """
    if not marks:
        return
    h = height_mm / sf
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    total = 0
    for name, (cx, cy, cz, rx, rz) in marks.items():
        if name not in ("eye_l", "eye_r"):
            continue
        ax, az = max(rx, 1e-6), max(rz, 1e-6)
        for v in bm.verts:
            dx = (v.co.x - cx) / ax
            dz = (v.co.z - cz) / az
            r = math.hypot(dx, dz)
            if not (inner <= r <= outer):
                continue
            if dz < -0.15:            # upper arc only, not the lower lid
                continue
            if front_sign * (v.co.y - cy) < 0.0:
                continue              # front surface only
            # gaussian across the band, and fades out toward the eye corners
            g = math.exp(-(((r - 1.05) / band) ** 2))
            ang = math.atan2(dz, dx)
            corner = max(0.0, math.sin(ang)) ** 0.5
            w = g * corner
            if w < 0.02:
                continue
            v.co.y += front_sign * h * w
            total += 1
    bm.to_mesh(me)
    bm.free()
    me.update()
    log(f"eyelid ridges: {total} verts, request {height_mm:.2f} mm "
        f"(voxel {0.5:.2f} mm - must exceed it to survive)")


def pose_and_bake(obj, pose_name):
    """Apply a named pose from poses.py and bake it into the mesh, so the
    remesh/split stages see the posed geometry rather than the rest pose."""
    from poses import POSES, apply_aim

    if pose_name not in POSES:
        raise SystemExit(f"unknown pose {pose_name!r}; have {sorted(POSES)}")
    arm = next((o for o in bpy.data.objects if o.type == "ARMATURE"), None)
    if arm is None:
        log("no armature; pose skipped")
        return
    # shape keys block modifier application; expressions are all at rest here
    if obj.data.shape_keys:
        obj.shape_key_clear()
    apply_aim(arm, POSES[pose_name])
    mod = next((m for m in obj.modifiers if m.type == "ARMATURE"), None)
    if mod is None:
        log("no armature modifier; pose left unbaked")
        return
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.modifier_apply(modifier=mod.name)
    log(f"pose {pose_name!r} applied and baked")


HAIR_MATERIALS = {7, 8}


def trim_hair_alpha(obj, threshold=0.45):
    """Hair cards get their wispy shape from the texture's ALPHA channel. Their
    geometry is a full rectangle, so solidifying without trimming turns the
    bangs into a solid curtain over the face - which is exactly what happened.

    Sample the base-colour texture's alpha at each hair face and delete the
    transparent ones. The card outline in the texture becomes real geometry.
    """
    import numpy as np

    me = obj.data
    if not me.uv_layers:
        log("no UV layer; cannot alpha-trim hair")
        return
    uvl = me.uv_layers.active.data

    cache = {}

    def image_for(mat):
        if mat is None or mat.node_tree is None:
            return None
        if mat.name in cache:
            return cache[mat.name]
        arr = None
        for n in mat.node_tree.nodes:
            if n.type == "TEX_IMAGE" and n.image is not None:
                im = n.image
                w, h = im.size
                if w == 0 or h == 0:
                    continue
                arr = np.array(im.pixels[:], dtype=np.float32).reshape(h, w, 4)
                break
        cache[mat.name] = arr
        return arr

    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    uv_bm = bm.loops.layers.uv.active
    if uv_bm is None:
        bm.free()
        log("bmesh has no UV layer; cannot alpha-trim hair")
        return

    drop = []
    kept = 0
    for f in bm.faces:
        if f.material_index not in HAIR_MATERIALS:
            continue
        mat = me.materials[f.material_index] if f.material_index < len(me.materials) else None
        img = image_for(mat)
        if img is None:
            continue
        h, w = img.shape[:2]
        u = sum(l[uv_bm].uv.x for l in f.loops) / len(f.loops) % 1.0
        v = sum(l[uv_bm].uv.y for l in f.loops) / len(f.loops) % 1.0
        x = min(w - 1, max(0, int(u * w)))
        y = min(h - 1, max(0, int(v * h)))
        if img[y, x, 3] < threshold:
            drop.append(f)
        else:
            kept += 1

    if drop:
        bmesh.ops.delete(bm, geom=drop, context="FACES")
        loose = [v for v in bm.verts if not v.link_faces]
        if loose:
            bmesh.ops.delete(bm, geom=loose, context="VERTS")
    bm.to_mesh(me)
    bm.free()
    me.update()
    log(f"hair alpha-trim: kept {kept} faces, dropped {len(drop)} "
        f"(threshold {threshold})")


def smooth_all(obj, iterations=2, factor=0.25):
    """Light Laplacian pass to knock voxel stair-stepping off a just-remeshed
    surface without rounding the forms."""
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    for _ in range(iterations):
        moves = {}
        for v in bm.verts:
            nb = [e.other_vert(v).co for e in v.link_edges]
            if not nb:
                continue
            avg = Vector((0.0, 0.0, 0.0))
            for c in nb:
                avg += c
            avg /= len(nb)
            moves[v] = v.co.lerp(avg, factor)
        for v, co in moves.items():
            v.co = co
    bm.to_mesh(me)
    bm.free()
    me.update()


def thicken_hair(obj, thickness_mm, hair_voxel_mm=0.0, join=True):
    """Hair is a stack of zero-thickness cards.

    Two modes:
      join=True  - solidify, voxel-fuse, and join back into the body. Durable,
                   but any voxel fine enough to print fuses the bangs into a
                   plate over the face, and coarser voxels make it a helmet.
      join=False - solidify only, keep as a separate object. The authored
                   locks and the gaps between them survive, which is the only
                   way the face stays readable and the hair looks like the
                   sculpt. Prints as a garage-kit hair piece.
    """
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    hair_faces = [f for f in bm.faces if f.material_index in HAIR_MATERIALS]
    if not hair_faces:
        bm.free()
        log("no hair faces found; skipping hair thicken")
        return

    hbm = bmesh.new()
    vmap = {}
    for f in hair_faces:
        vs = []
        for v in f.verts:
            if v not in vmap:
                vmap[v] = hbm.verts.new(v.co)
            vs.append(vmap[v])
        try:
            hbm.faces.new(vs)
        except ValueError:
            pass
    bmesh.ops.delete(bm, geom=hair_faces, context="FACES")
    loose = [v for v in bm.verts if not v.link_faces]
    if loose:
        bmesh.ops.delete(bm, geom=loose, context="VERTS")
    bm.to_mesh(me)
    bm.free()
    me.update()

    hme = bpy.data.meshes.new("hair")
    hbm.to_mesh(hme)
    hbm.free()
    hair = bpy.data.objects.new("hair", hme)
    bpy.context.collection.objects.link(hair)

    mod = hair.modifiers.new("hairsolid", "SOLIDIFY")
    mod.thickness = thickness_mm
    mod.offset = 0.0
    mod.use_even_offset = True
    bpy.context.view_layer.objects.active = hair
    bpy.ops.object.modifier_apply(modifier=mod.name)

    if hair_voxel_mm > 0.0:
        rm = hair.modifiers.new("hairvox", "REMESH")
        rm.mode = "VOXEL"
        rm.voxel_size = hair_voxel_mm
        rm.use_smooth_shade = True
        bpy.ops.object.modifier_apply(modifier=rm.name)
        smooth_all(hair, iterations=2, factor=0.3)

    if join:
        bpy.ops.object.select_all(action="DESELECT")
        hair.select_set(True)
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.join()
        log(f"hair fused into body: {len(hair_faces)} cards -> "
            f"mesh now {len(obj.data.polygons)} faces")
        return None

    log(f"hair kept separate: {len(hair_faces)} cards, "
        f"{len(hair.data.polygons)} faces after solidify")
    # Tried: the 3D-Print-Toolbox clean operator. It made the hair fully
    # watertight (0 non-manifold edges) and DESTROYED two thirds of the volume
    # (12.6 -> 4.1 cm3) and the slicer still rejected it. Manifoldness is not
    # the cause; do not re-add this.
    return hair


def strip_hair(obj):
    """Remove the hair cards entirely (clump mode). The cards are a separate
    shell cloud; deleting them leaves the skull untouched, and make_hair.py
    rebuilds the hair as closed solids from the exported head."""
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    drop = [f for f in bm.faces if f.material_index in HAIR_MATERIALS]
    bmesh.ops.delete(bm, geom=drop, context="FACES")
    loose = [v for v in bm.verts if not v.link_faces]
    if loose:
        bmesh.ops.delete(bm, geom=loose, context="VERTS")
    bm.to_mesh(me)
    bm.free()
    me.update()
    log(f"hair cards stripped for clump rebuild: {len(drop)} faces")


def strip_materials(obj):
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    drop = [f for f in bm.faces if f.material_index in DROP_MATERIALS]
    log(f"dropping {len(drop)} faces "
        f"({len(drop) / max(1, len(bm.faces)) * 100:.1f}% of {len(bm.faces)})")
    bmesh.ops.delete(bm, geom=drop, context="FACES")
    loose = [v for v in bm.verts if not v.link_faces]
    if loose:
        bmesh.ops.delete(bm, geom=loose, context="VERTS")
    bm.to_mesh(me)
    bm.free()
    me.update()
    log(f"kept {len(me.polygons)} faces")


def prepare(obj, target_height_mm):
    if obj.data.shape_keys:
        obj.shape_key_clear()
        log("cleared shape keys")
    # NOTE: do not strip modifiers here - the armature has to survive until
    # pose_and_bake() applies it. Shape keys block that, so clear them only.

    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    dim = obj.dimensions
    factor = target_height_mm / max(dim.x, dim.y, dim.z)
    obj.matrix_world = Matrix.Diagonal((factor, factor, factor, 1.0)) @ obj.matrix_world
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    log(f"scale x{factor:.5f} -> dims "
        f"{obj.dimensions.x:.1f} x {obj.dimensions.y:.1f} x {obj.dimensions.z:.1f} mm")
    return factor


def mesh_volume(me):
    bm = bmesh.new()
    bm.from_mesh(me)
    vol = bm.calc_volume(signed=False)
    bm.free()
    return vol / 1000.0  # mm^3 -> cm^3


def close_mesh(obj):
    """Voxel remesh only fills interiors for CLOSED input. The source has 8,088
    open boundary edges (skirt hems, hair cards, the neck join), and everywhere
    it is open the remesh extrudes a voxel-thin wall instead of a solid. Fill
    every boundary loop and make normals consistent first."""
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.fill_holes(sides=0)
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    log(f"closed boundaries -> {len(obj.data.polygons)} faces")


def check_sane(obj, target_mm):
    """A blown-up deformation still writes valid-looking STLs. Fail loudly:
    the largest dimension must stay near the requested height."""
    d = obj.dimensions
    biggest = max(d.x, d.y, d.z)
    smallest = min(d.x, d.y, d.z)
    log(f"dims {d.x:.1f} x {d.y:.1f} x {d.z:.1f} mm")
    if biggest > target_mm * 1.25:
        raise SystemExit(
            f"SANITY FAIL: largest dimension {biggest:.1f} mm exceeds "
            f"{target_mm * 1.25:.1f} mm - geometry exploded")
    if smallest < 1.0:
        raise SystemExit(f"SANITY FAIL: degenerate dimension {smallest:.2f} mm")


def remesh(obj, voxel_mm, target_tris):
    mod = obj.modifiers.new("voxel", "REMESH")
    mod.mode = "VOXEL"
    mod.voxel_size = voxel_mm
    mod.use_smooth_shade = True
    bpy.ops.object.modifier_apply(modifier=mod.name)
    log(f"remesh @ {voxel_mm:.2f} mm -> {len(obj.data.polygons)} tris")

    if len(obj.data.polygons) > target_tris:
        dec = obj.modifiers.new("dec", "DECIMATE")
        dec.decimate_type = "COLLAPSE"
        dec.ratio = target_tris / len(obj.data.polygons)
        bpy.ops.object.modifier_apply(modifier=dec.name)
        log(f"decimated -> {len(obj.data.polygons)} tris")


# Rebuilt skirt tiers: (z_top, z_bottom, r_top, r_bottom, lobes, phase), mm.
# Measured from the source skirt: z 50-118, radius 16 -> 59 mm.
SKIRT_TIERS = (
    # top tier starts high and narrow so its rim tucks INSIDE the bodice and
    # hides the torso's cut edge at the waist
    (142.0, 104.0, 12.0, 38.0, 8, 0.0),
    (118.0, 88.0, 22.0, 50.0, 10, 0.7),
    (102.0, 60.0, 30.0, 59.0, 12, 1.4),
)


def waist_center(obj, z0=118.0, z1=140.0):
    pts = [v.co for v in obj.data.vertices if z0 <= v.co.z <= z1]
    if not pts:
        return (0.0, 0.0)
    return (sum(p.x for p in pts) / len(pts), sum(p.y for p in pts) / len(pts))


def strip_skirt(obj):
    """Material 21 above z=120 is bodice/suspenders; below it is the skirt.
    The skirt is thin open layers closer together than any printable voxel, so
    it is deleted and rebuilt rather than remeshed."""
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    drop = [f for f in bm.faces
            if f.material_index == 21 and f.calc_center_median().z < 120.0]
    log(f"removing source skirt: {len(drop)} faces")
    bmesh.ops.delete(bm, geom=drop, context="FACES")
    loose = [v for v in bm.verts if not v.link_faces]
    if loose:
        bmesh.ops.delete(bm, geom=loose, context="VERTS")
    bm.to_mesh(me)
    bm.free()
    me.update()


def make_skirt(thickness, cx, cy, nt=192, nz=6):
    """Three overlapping conical tiers with a sinusoidal hem, solidified to a
    real wall. Not remeshed, so the ruffle survives."""
    objs = []
    for ti, (zt, zb, rt, rb, lobes, phase) in enumerate(SKIRT_TIERS):
        me = bpy.data.meshes.new(f"skirt_t{ti}")
        bm = bmesh.new()
        grid = []
        for j in range(nz + 1):
            u = j / nz
            z = zt + (zb - zt) * u
            r = rt + (rb - rt) * (u ** 0.9)
            wave = 3.0 * max(0.0, (u - 0.55) / 0.45) ** 1.5
            row = []
            for i in range(nt):
                th = 2.0 * math.pi * i / nt
                zz = z + wave * math.sin(lobes * th + phase)
                rr = r * (1.0 + 0.012 * math.sin(lobes * th + phase))
                row.append(bm.verts.new((cx + rr * math.sin(th),
                                         cy + rr * math.cos(th), zz)))
            grid.append(row)
        for j in range(nz):
            for i in range(nt):
                bm.faces.new((grid[j][i], grid[j][(i + 1) % nt],
                              grid[j + 1][(i + 1) % nt], grid[j + 1][i]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        bm.normal_update()
        f0 = bm.faces[:][0]
        c0 = f0.calc_center_median()
        if f0.normal.dot(Vector((c0.x - cx, c0.y - cy, 0.0))) < 0:
            bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
        bm.to_mesh(me)
        bm.free()

        ob = bpy.data.objects.new(f"skirt_t{ti}", me)
        bpy.context.collection.objects.link(ob)
        mod = ob.modifiers.new("solid", "SOLIDIFY")
        mod.thickness = thickness
        mod.offset = -1.0
        mod.use_even_offset = True
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.modifier_apply(modifier=mod.name)
        log(f"skirt tier {ti}: {len(ob.data.polygons)} polys, "
            f"{mesh_volume(ob.data):.1f} cm3")
        objs.append(ob)

    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    joined = bpy.context.view_layer.objects.active
    joined.name = "skirt"

    # Slice-tested: Anycubic Slicer Next rejects the thin-shell form of this
    # part ("found slicing or export error", exit -100). A 1.0 mm voxel solid
    # of the same shape slices (2h 36m, 54.5 g), while 0.4 mm does not - the
    # finer remesh keeps too much of the self-intersecting ruffle structure.
    # For FDM the fill costs nothing, so export the proven solid.
    rm = joined.modifiers.new("skirtvox", "REMESH")
    rm.mode = "VOXEL"
    rm.voxel_size = 1.0
    rm.use_smooth_shade = True
    bpy.ops.object.modifier_apply(modifier=rm.name)
    log(f"skirt remeshed solid @1.0mm: {len(joined.data.polygons)} polys")
    return joined


def export_obj(obj, path):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.wm.stl_export(filepath=path, export_selected_objects=True,
                          ascii_format=False)
    log(f"wrote {os.path.basename(path)} ({len(obj.data.polygons)} polys)")


def make_box(z0, z1, x0, x1, y0, y1, name):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(x1 - x0, y1 - y0, z1 - z0), verts=bm.verts)
    bmesh.ops.translate(bm, vec=((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2),
                        verts=bm.verts)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    return ob


def clean_non_manifold(obj, voxel_mm):
    """Voxel remesh zippers thin sheets into edges shared by many faces.
    The 3D-Print Toolbox operator deletes and rebuilds those regions."""
    for extra in ADDONS_EXTRA:
        try:
            bpy.ops.preferences.addon_enable(module=extra)
        except Exception:
            log(f"optional addon missing: {extra}")

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj

    if hasattr(bpy.ops.mesh, "print3d_clean_non_manifold"):
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        try:
            bpy.ops.mesh.print3d_clean_non_manifold()
        finally:
            bpy.ops.object.mode_set(mode="OBJECT")
        log("print3d clean_non_manifold applied")
    else:
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=voxel_mm * 0.05)
        bmesh.ops.dissolve_degenerate(bm, dist=voxel_mm * 0.05,
                                      edges=bm.edges[:])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        bm.to_mesh(obj.data)
        bm.free()
        log("fallback cleanup applied")


def split_part(src_obj, name, z0, z1, bounds, out_dir, voxel_mm):
    x0, x1, y0, y1 = bounds
    me = src_obj.data.copy()
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)

    box = make_box(z0, z1, x0 - 1, x1 + 1, y0 - 1, y1 + 1, f"{name}_cut")
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    mod = obj.modifiers.new("cut", "BOOLEAN")
    mod.operation = "INTERSECT"
    mod.solver = "EXACT"
    mod.object = box
    bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.data.objects.remove(box, do_unlink=True)

    # The exact boolean leaves sub-voxel cracks where thin sheets meet the cut
    # plane. Re-voxelling the finished part closes them and is the only step
    # that reliably guarantees a watertight shell. Cost: ~0.35 mm rounding on
    # the cut edge, which is below nozzle resolution.
    seal = obj.modifiers.new("seal", "REMESH")
    seal.mode = "VOXEL"
    seal.voxel_size = voxel_mm
    seal.use_smooth_shade = True
    bpy.ops.object.modifier_apply(modifier=seal.name)

    clean_non_manifold(obj, voxel_mm)

    me = obj.data
    zs = [v.co.z for v in me.vertices]
    log(f"{name:<6} polys={len(me.polygons):>7} "
        f"z=[{min(zs):>6.1f},{max(zs):>6.1f}] mm")

    path = os.path.join(out_dir, f"{name}.stl")
    bpy.ops.wm.stl_export(filepath=path, export_selected_objects=True,
                          ascii_format=False)
    vol = mesh_volume(me)
    log(f"{name:<6} volume={vol:>6.1f} cm3")
    polys = len(me.polygons)
    bpy.data.objects.remove(obj, do_unlink=True)
    return path, polys


def split_part_plane(src_obj, name, z0, voxel_mm, out_dir):
    """Cut a part with a PLANE instead of a boolean.

    Needed when the head must be voxelled before the body is: the source at
    that point still has ~8k boundary edges, and an EXACT boolean intersect
    against it did not cut - v27's "head" came out z 129.9..203.5 (73.6 mm,
    46 non-manifold edges) with torso geometry attached.

    A bisect splits faces without needing closed input, and the exposed rim is
    then filled so the seal remesh sees a solid.
    """
    me = src_obj.data.copy()
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    bm.from_mesh(me)
    geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
    # clear_inner removes the negative side of the plane, so keep z >= z0
    bmesh.ops.bisect_plane(bm, geom=geom, plane_co=(0.0, 0.0, z0),
                           plane_no=(0.0, 0.0, 1.0),
                           clear_inner=True, clear_outer=False)
    bm.edges.ensure_lookup_table()
    rim = [e for e in bm.edges if e.is_boundary]
    if rim:
        bmesh.ops.holes_fill(bm, edges=rim, sides=0)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(me)
    bm.free()
    me.update()

    seal = obj.modifiers.new("seal", "REMESH")
    seal.mode = "VOXEL"
    seal.voxel_size = voxel_mm
    seal.use_smooth_shade = True
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=seal.name)
    clean_non_manifold(obj, voxel_mm)

    zs = [v.co.z for v in obj.data.vertices]
    log(f"{name:<6} plane-cut polys={len(obj.data.polygons):>7} "
        f"z=[{min(zs):>6.1f},{max(zs):>6.1f}] mm")
    path = os.path.join(out_dir, f"{name}.stl")
    bpy.ops.wm.stl_export(filepath=path, export_selected_objects=True,
                          ascii_format=False)
    log(f"{name:<6} volume={mesh_volume(obj.data):>6.1f} cm3")
    polys = len(obj.data.polygons)
    bpy.data.objects.remove(obj, do_unlink=True)
    return path, polys


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--vrm", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--height", type=float, default=210.0, help="mm")
    ap.add_argument("--voxel", type=float, default=0.5, help="mm")
    ap.add_argument("--head-voxel", type=float, default=0.0,
                    help="mm; 0 keeps the body voxel. The head is cut from the "
                         "un-remeshed surface and voxelled separately, so the "
                         "face keeps detail the 0.5 mm body voxel destroys")
    ap.add_argument("--target-tris", type=int, default=700_000)
    ap.add_argument("--skirt-thickness", type=float, default=1.5, help="mm")
    ap.add_argument("--no-skirt", action="store_true",
                    help="keep the source skirt instead of rebuilding it")
    ap.add_argument("--pose", default=None, help="pose name from poses.py")
    ap.add_argument("--hair-thickness", type=float, default=1.1, help="mm")
    ap.add_argument("--hair-voxel", type=float, default=0.0,
                    help="mm; 0 keeps the hair as separate solid cards")
    ap.add_argument("--hair-fused", action="store_true",
                    help="fuse hair into the body instead of a separate part")
    ap.add_argument("--hair-alpha", type=float, default=0.45,
                    help="alpha threshold for trimming hair card outlines")
    ap.add_argument("--no-hair-trim", action="store_true",
                    help="keep full hair cards instead of alpha-trimming them")
    ap.add_argument("--hair-clumps", action="store_true",
                    help="rebuild hair as closed solid clumps (make_hair.py) "
                         "instead of solidified cards; cards do not slice")
    ap.add_argument("--clump-voxel", type=float, default=0.45,
                    help="mm; voxel union size for the clump hair")
    ap.add_argument("--flat-chest", action="store_true",
                    help="flatten the bust before posing (rest-pose pass)")
    ap.add_argument("--no-crotch", action="store_true",
                    help="skip smoothing the modelled crotch bulge")
    ap.add_argument("--smooth-nose", action="store_true",
                    help="round the wedge nose fin (region Laplacian, rest pose)")
    ap.add_argument("--flatten-face", action="store_true",
                    help="smooth the eye+mouth area into one flat panel; no "
                         "raised lid or lash geometry - paint carries those")
    ap.add_argument("--smooth-face", action="store_true",
                    help="blend lens/mouth patch seams out of the face skin")
    ap.add_argument("--no-mouth-clamp", action="store_true",
                    help="skip pulling the mouth patch back to a shallow lip")
    ap.add_argument("--eyelid-ridge", type=float, default=0.0,
                    help="mm; raise the upper lid ridge above each eye lens "
                         "(must exceed the 0.5 mm voxel to survive)")
    # 0 by default: waterslide film is 0.02 mm and needs no seat. A carve
    # shallower than the 0.5 mm voxel is erased anyway, and a deeper one is
    # exactly the crater that made the face read as a skull.
    ap.add_argument("--socket-depth", type=float, default=0.0,
                    help="mm; must exceed the remesh voxel (0.5) or it is smoothed away")
    ap.add_argument("--no-face-sockets", action="store_true",
                    help="skip carving eye/mouth recesses")
    args = ap.parse_args(argv)

    os.makedirs(args.out, exist_ok=True)
    obj = import_vrm(args.vrm)
    log(f"imported {obj.name!r}: {len(obj.data.polygons)} polys")

    face_marks, front_sign = collect_face_marks(obj)
    strip_materials(obj)

    # Everything up to prepare() runs in the model's NATIVE units. The armature
    # is native-scaled too, and an armature modifier deforms in bone space: if
    # the mesh is scaled 152x and the bones are not, a 0.3-unit bone offset
    # throws vertices ~45 mm. So pose and body edits happen first, scale after.
    sf = args.height / max(obj.dimensions)
    if args.flat_chest:
        flatten_bust(obj, z0=143.0 / sf, z1=170.0 / sf, x_max=24.0 / sf,
                     y_plane=9.0 / sf, front_sign=front_sign)
    if not args.no_face_sockets and args.socket_depth > 0.0:
        carve_face(obj, face_marks, depth=args.socket_depth / sf,
                   front_sign=front_sign)
        log(f"  (socket depth {args.socket_depth:.2f} mm vs voxel "
            f"{args.voxel:.2f} mm - must be larger to survive)")
    if not args.no_crotch:
        smooth_crotch(obj, z0=70.0 / sf, z1=104.0 / sf, x_max=16.0 / sf)
    if args.smooth_nose:
        smooth_nose(obj, front_sign, sf)
    if args.flatten_face:
        flatten_features(obj, face_marks, front_sign, sf)
    if args.smooth_face:
        smooth_face(obj, front_sign)
    if not args.no_mouth_clamp:
        smooth_mouth(obj, face_marks, front_sign, sf)
    if args.eyelid_ridge > 0.0:
        add_eyelid_ridge(obj, face_marks, front_sign, args.eyelid_ridge, sf)
    if args.pose:
        pose_and_bake(obj, args.pose)

    prepare(obj, args.height)
    hair_obj = None
    if args.hair_clumps:
        strip_hair(obj)
    else:
        if not args.no_hair_trim:
            trim_hair_alpha(obj, args.hair_alpha)
        hair_obj = thicken_hair(obj, args.hair_thickness, args.hair_voxel,
                                join=args.hair_fused)
    skirt_obj = None
    if not args.no_skirt:
        cx, cy = waist_center(obj)
        strip_skirt(obj)
        skirt_obj = make_skirt(args.skirt_thickness, cx, cy)

    close_mesh(obj)

    # Bounds are taken from the CLOSED source, before any remesh, and the cut
    # planes are derived from them once. That matters when the head is built at
    # a finer voxel than the body: both cuts then use identical z values, so the
    # neck plane matches instead of stepping by a voxel.
    co = [v.co for v in obj.data.vertices]
    z_min, z_max = min(v.z for v in co), max(v.z for v in co)
    bounds = (min(v.x for v in co), max(v.x for v in co),
              min(v.y for v in co), max(v.y for v in co))
    span = z_max - z_min
    log(f"z range {z_min:.1f} .. {z_max:.1f} mm, span {span:.1f}")

    def cut_range(f0, f1):
        return (max(z_min - 1, z_min + span * f0),
                min(z_max + 1, z_min + span * f1))

    total = 0
    rest = list(PART_CUTS)
    if args.head_voxel > 0.0 and args.head_voxel < args.voxel:
        # The face is ~28 mm wide and the voxel is 7% of that: at 0.5 mm every
        # facial feature saturates (measured: a 1.0 mm lid ridge survives as
        # 0.34 mm). Cut the head from the un-remeshed surface and voxel it
        # finer, so detail is never destroyed in the first place.
        name, f0, f1 = PART_CUTS[0]
        z0, z1 = cut_range(f0, f1)
        log(f"head built from the source surface @ {args.head_voxel:.2f} mm "
            f"(body stays {args.voxel:.2f} mm)")
        _, n = split_part_plane(obj, name, z0, args.head_voxel, args.out)
        total += n
        rest = list(PART_CUTS[1:])

    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    remesh(obj, args.voxel, args.target_tris)
    check_sane(obj, args.height)
    log(f"solid volume {mesh_volume(obj.data):.1f} cm3 "
        f"(a hollow shell would be a small fraction of this)")

    for name, f0, f1 in rest:
        z0, z1 = cut_range(f0, f1)
        _, n = split_part(obj, name, z0, z1, bounds, args.out, args.voxel)
        total += n
    log(f"wrote {len(PART_CUTS)} parts, {total} tris total -> {args.out}")

    if skirt_obj is not None:
        export_obj(skirt_obj, os.path.join(args.out, "skirt.stl"))
    if args.hair_clumps:
        # clumps are anchored to the exported head's own surface, so they fit
        # this build's posed skull exactly (the head is deterministic for a
        # given parameter set)
        from make_hair import build_hair
        before = set(bpy.data.objects)
        bpy.ops.wm.stl_import(filepath=os.path.join(args.out, "head.stl"))
        head = next(o for o in set(bpy.data.objects) - before
                    if o.type == "MESH")
        hair_obj = build_hair(head, args.clump_voxel)
    if hair_obj is not None:
        export_obj(hair_obj, os.path.join(args.out, "hair.stl"))


if __name__ == "__main__":
    main()
