"""Tripo/Claude model -> print-ready solid (v2, order fixed).

v1 failure, kept as the reason for the order below: it separated loose shells
and dropped the small ones BEFORE remeshing. Tripo builds hair and face from
many small shells, so that deleted parts of the head - the render came back as a
spray of shards with no head. 25 loose parts, 9 dropped, and the head went with
them.

Order now: join everything -> close -> ONE voxel remesh (which fuses overlapping
shells and closes what is left) -> only then remove small disconnected blobs from
the fused result.
"""
import math
import os

import bpy
import bmesh
from mathutils import Vector

SRC = r'D:\Alice Shimada Model\Alice Shimada.blend'
OUT_DIR = r'D:\AliceShimadaBot\assets\print\tr2'
WORK = r'D:\AliceShimadaBot\assets\print\work\tripo_clean.blend'
HEIGHT_MM = 210.0
VOXEL_MM = 0.4
TARGET_TRIS = 500_000
MIN_BLOB_MM3 = 60.0


def log(*a):
    print('[prep]', *a)


def mesh_volume_mm3(me):
    bm = bmesh.new()
    bm.from_mesh(me)
    v = abs(bm.calc_volume(signed=False))
    bm.free()
    return v


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=SRC)
    sc = bpy.context.scene
    sc.unit_settings.system = 'METRIC'
    sc.unit_settings.scale_length = 0.001
    sc.unit_settings.length_unit = 'MILLIMETERS'

    obj = bpy.data.objects['Alice_Shimada']
    for o in list(bpy.data.objects):
        if o.type != 'MESH':
            bpy.data.objects.remove(o, do_unlink=True)

    f = HEIGHT_MM / max(obj.dimensions)
    obj.scale = (f, f, f)
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    d = obj.dimensions
    log(f"scaled {d.x:.1f} x {d.y:.1f} x {d.z:.1f} mm")

    # Tripo's head/face/hair are SINGLE-SIDED surfaces (zero thickness). Filling
    # holes does not help: the remesh then builds a thin wall and the head comes
    # out as a hollow bowl (two renders showed the inside of the skull).
    # Give every surface real thickness first, then remesh fuses it all.
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode='OBJECT')

    sol = obj.modifiers.new('solid', 'SOLIDIFY')
    sol.thickness = 1.2          # mm
    sol.offset = 0.0
    sol.use_even_offset = False  # a jagged rim miter-spikes with even offset
    bpy.ops.object.modifier_apply(modifier=sol.name)
    log(f"solidified 1.2 mm -> {len(obj.data.polygons)} tris")

    # ONE remesh fuses the overlapping shells and any remaining gaps
    rm = obj.modifiers.new('vox', 'REMESH')
    rm.mode = 'VOXEL'
    rm.voxel_size = VOXEL_MM
    rm.use_smooth_shade = True
    # CRITICAL: the default culls pieces it judges disconnected, which deleted
    # Tripo's separately-shelled head (two renders with no head at all).
    if hasattr(rm, "use_remove_disconnected"):
        rm.use_remove_disconnected = False
    bpy.ops.object.modifier_apply(modifier=rm.name)
    log(f"remesh @ {VOXEL_MM} mm -> {len(obj.data.polygons)} tris")

    # now the fused result can be cleaned: drop small disconnected blobs
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.separate(type='LOOSE')
    bpy.ops.object.mode_set(mode='OBJECT')
    parts = [o for o in bpy.data.objects if o.type == 'MESH']
    keep, dropped = [], 0
    for p in parts:
        v = mesh_volume_mm3(p.data)
        if v >= MIN_BLOB_MM3:
            keep.append(p)
        else:
            dropped += 1
            bpy.data.objects.remove(p, do_unlink=True)
    log(f"fused into {len(parts)} blobs; kept {len(keep)}, dropped {dropped} under {MIN_BLOB_MM3} mm3")

    bpy.ops.object.select_all(action='DESELECT')
    for p in keep:
        p.select_set(True)
    bpy.context.view_layer.objects.active = keep[0]
    bpy.ops.object.join()
    body = bpy.context.view_layer.objects.active
    body.name = 'alice'

    if len(body.data.polygons) > TARGET_TRIS:
        dec = body.modifiers.new('dec', 'DECIMATE')
        dec.decimate_type = 'COLLAPSE'
        dec.ratio = TARGET_TRIS / len(body.data.polygons)
        bpy.ops.object.modifier_apply(modifier=dec.name)
        log(f"decimated -> {len(body.data.polygons)} tris")

    bm = bmesh.new()
    bm.from_mesh(body.data)
    hist = {}
    for e in bm.edges:
        n = len(e.link_faces)
        hist[n] = hist.get(n, 0) + 1
    vol = bm.calc_volume(signed=False) / 1000.0
    bm.free()
    d = body.dimensions
    log(f"final {d.x:.1f} x {d.y:.1f} x {d.z:.1f} mm, vol {vol:.1f} cm3, edges {hist}")

    bpy.ops.wm.save_as_mainfile(filepath=WORK)
    path = os.path.join(OUT_DIR, 'figure.stl')
    bpy.ops.object.select_all(action='DESELECT')
    body.select_set(True)
    bpy.context.view_layer.objects.active = body
    bpy.ops.wm.stl_export(filepath=path, export_selected_objects=True,
                          ascii_format=False)
    log(f"wrote {path}")


if __name__ == '__main__':
    main()
