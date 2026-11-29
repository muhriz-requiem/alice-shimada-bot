"""Headless VRM -> printable figure parts.

Pipeline:
  import VRM -> drop decal/interior materials -> scale to print size (mm)
  -> voxel remesh (unifies the 7,631 shells) -> decimate -> boolean-intersect
  into parts -> watertight STL per part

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
DROP_MATERIALS = {
    1, 2,            # bust alpha overlays
    3,               # mouth
    6,               # nip decal
    9, 10,           # eye L/R
    11,              # skin highlight
    12,              # eyebrows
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


def flatten_bust(obj, z0=143.0, z1=170.0, x_max=24.0, y_plane=-9.0,
                 strength=0.9):
    """Flatten the chest. Must run in the REST pose: after posing, the folded
    arms sit in front of the chest and any depth test would catch them too.

    Front is -Y (eyes sit at y=-13.7), the bust reaches y=-15.7 and the
    ribcage is near y=-9, so vertices in front of y_plane are pulled back to it
    with a quartic falloff at the x and z edges to avoid a hard crease.
    """
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    zc = (z0 + z1) / 2.0
    half = max(1e-6, (z1 - z0) / 2.0)
    moved = 0
    for v in bm.verts:
        y = v.co.y
        if y >= y_plane or not (z0 <= v.co.z <= z1):
            continue
        ax = abs(v.co.x)
        if ax > x_max:
            continue
        fx = 1.0 - (ax / x_max) ** 4
        fz = 1.0 - (abs(v.co.z - zc) / half) ** 4
        w = max(0.0, min(fx, fz)) * strength
        if w <= 0.0:
            continue
        v.co.y = y + (y_plane - y) * w
        moved += 1
    bm.to_mesh(me)
    bm.free()
    me.update()
    log(f"bust flattened: {moved} verts pulled to y={y_plane}")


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


def thicken_hair(obj, thickness_mm, hair_voxel_mm=0.8):
    """Hair is a stack of zero-thickness cards. Voxel remeshing them directly
    shreds them into separated strips with holes, so give each card real
    thickness first.

    Two traps already hit here:
      - Solidify's vertex_group only scales displacement, it still duplicates
        EVERY face (weight 0 -> a coincident second surface).
      - Setting polygon.select in object mode does not flush to vertices, so
        mesh.separate grabbed the whole mesh.
    Hence: split the faces by bmesh, solidify only the hair object, join back.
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

    # Solid cards still intersect each other and the head, which the body
    # remesh turns into shards. Fuse them into clumps on their own first, at a
    # coarser voxel than the body: hair is the one region where losing detail
    # costs nothing, and shards are the single worst-looking failure.
    rm = hair.modifiers.new("hairvox", "REMESH")
    rm.mode = "VOXEL"
    rm.voxel_size = hair_voxel_mm
    rm.use_smooth_shade = True
    bpy.ops.object.modifier_apply(modifier=rm.name)

    bpy.ops.object.select_all(action="DESELECT")
    hair.select_set(True)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.join()
    log(f"hair thickened: {len(hair_faces)} cards -> "
        f"mesh now {len(obj.data.polygons)} faces")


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
    (132.0, 104.0, 14.0, 38.0, 8, 0.0),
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


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--vrm", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--height", type=float, default=210.0, help="mm")
    ap.add_argument("--voxel", type=float, default=0.5, help="mm")
    ap.add_argument("--target-tris", type=int, default=700_000)
    ap.add_argument("--skirt-thickness", type=float, default=1.5, help="mm")
    ap.add_argument("--no-skirt", action="store_true",
                    help="keep the source skirt instead of rebuilding it")
    ap.add_argument("--pose", default=None, help="pose name from poses.py")
    ap.add_argument("--hair-thickness", type=float, default=0.9, help="mm")
    ap.add_argument("--hair-voxel", type=float, default=0.8,
                    help="mm; coarser than the body, fuses hair cards")
    ap.add_argument("--flat-chest", action="store_true",
                    help="flatten the bust before posing (rest-pose pass)")
    ap.add_argument("--no-crotch", action="store_true",
                    help="skip smoothing the modelled crotch bulge")
    args = ap.parse_args(argv)

    os.makedirs(args.out, exist_ok=True)
    obj = import_vrm(args.vrm)
    log(f"imported {obj.name!r}: {len(obj.data.polygons)} polys")

    strip_materials(obj)

    # Everything up to prepare() runs in the model's NATIVE units. The armature
    # is native-scaled too, and an armature modifier deforms in bone space: if
    # the mesh is scaled 152x and the bones are not, a 0.3-unit bone offset
    # throws vertices ~45 mm. So pose and body edits happen first, scale after.
    sf = args.height / max(obj.dimensions)
    if args.flat_chest:
        flatten_bust(obj, z0=143.0 / sf, z1=170.0 / sf,
                     x_max=24.0 / sf, y_plane=-9.0 / sf)
    if not args.no_crotch:
        smooth_crotch(obj, z0=70.0 / sf, z1=104.0 / sf, x_max=16.0 / sf)
    if args.pose:
        pose_and_bake(obj, args.pose)

    prepare(obj, args.height)
    thicken_hair(obj, args.hair_thickness, args.hair_voxel)

    skirt_obj = None
    if not args.no_skirt:
        cx, cy = waist_center(obj)
        strip_skirt(obj)
        skirt_obj = make_skirt(args.skirt_thickness, cx, cy)

    close_mesh(obj)

    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    remesh(obj, args.voxel, args.target_tris)
    check_sane(obj, args.height)
    log(f"solid volume {mesh_volume(obj.data):.1f} cm3 "
        f"(a hollow shell would be a small fraction of this)")

    co = [v.co for v in obj.data.vertices]
    z_min, z_max = min(v.z for v in co), max(v.z for v in co)
    bounds = (min(v.x for v in co), max(v.x for v in co),
              min(v.y for v in co), max(v.y for v in co))
    span = z_max - z_min
    log(f"z range {z_min:.1f} .. {z_max:.1f} mm, span {span:.1f}")

    total = 0
    for name, f0, f1 in PART_CUTS:
        z0 = max(z_min - 1, z_min + span * f0)
        z1 = min(z_max + 1, z_min + span * f1)
        _, n = split_part(obj, name, z0, z1, bounds, args.out, args.voxel)
        total += n
    log(f"wrote {len(PART_CUTS)} parts, {total} tris total -> {args.out}")

    if skirt_obj is not None:
        export_obj(skirt_obj, os.path.join(args.out, "skirt.stl"))


if __name__ == "__main__":
    main()
