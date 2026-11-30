"""Colour split v2 - from the 8-colour OBJ, merged to a printable plan.

Why v2: the 4-colour OBJ's grouping is not semantic. Its color_0 (a tan) covers
the DRESS, so printing that file puts a beige dress on a character whose dress is
black. The 8-colour OBJ does separate them (145k faces of "black" = the dress).

Plan, matched to the reference and to a 4-spool session:

  figure plate (4 spools)          base plate (2 spools)
  ------------------------------   ---------------------
  black   color_1  dress, shoes    green   color_5  grass base
  white   color_7  blouse, socks   maroon  color_4  flame border
  skin    color_0  face, hands
  tan     color_6 + color_2 + color_3   hair, bear

The face's eyes/brows/mouth are texture, not regions, so they remain decal work.

Each region: separate by material -> Solidify 1.2 mm -> voxel remesh 0.4 mm ->
one STL each.
"""
import math
import os

import bpy
import bmesh

SRC = r'D:\Alice Shimada Model\Alice Shimada - 8 colors.obj'
OUT_DIR = r'D:\AliceShimadaBot\assets\print\trcolor'
WORK = r'D:\AliceShimadaBot\assets\print\work\tripo_color.blend'
HEIGHT_MM = 210.0
VOXEL_MM = 0.4
SOLIDIFY_MM = 1.2

PLAN = {
    'black':  [1],
    'white':  [7],
    'skin':   [0],
    'tan':    [6, 2, 3],
    'green':  [5],
    'maroon': [4],
}


def log(*a):
    print('[col]', *a)


def finish(obj, name):
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    obj.name = name
    obj.data.name = name

    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode='OBJECT')

    sol = obj.modifiers.new('solid', 'SOLIDIFY')
    sol.thickness = SOLIDIFY_MM
    sol.offset = 0.0
    sol.use_even_offset = False
    bpy.ops.object.modifier_apply(modifier=sol.name)

    rm = obj.modifiers.new('vox', 'REMESH')
    rm.mode = 'VOXEL'
    rm.voxel_size = VOXEL_MM
    rm.use_smooth_shade = True
    if hasattr(rm, 'use_remove_disconnected'):
        rm.use_remove_disconnected = False
    bpy.ops.object.modifier_apply(modifier=rm.name)

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    vol = bm.calc_volume(signed=False) / 1000.0
    bm.free()
    d = obj.dimensions
    log(f"{name:<7} tris {len(obj.data.polygons):>7}  vol {vol:6.1f} cm3  "
        f"dims {d.x:.0f}x{d.y:.0f}x{d.z:.0f}")
    return obj


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = 'METRIC'
    sc.unit_settings.scale_length = 0.001
    sc.unit_settings.length_unit = 'MILLIMETERS'

    bpy.ops.wm.obj_import(filepath=SRC)
    ob = [o for o in bpy.data.objects if o.type == 'MESH'][0]
    ob.rotation_mode = 'XYZ'
    f = HEIGHT_MM / max(ob.dimensions)
    ob.scale = (f, f, f)
    bpy.ops.object.select_all(action='DESELECT')
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    ob.rotation_euler = (0.0, 0.0, math.radians(-90.0))
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
    log(f"scaled {ob.dimensions.x:.1f} x {ob.dimensions.y:.1f} x {ob.dimensions.z:.1f} mm")

    # Split by material with bmesh, not separate(type='MATERIAL'): that operator
    # silently did nothing here (8 materials in, 1 object out), which then looked
    # like the colour plan had failed.
    src_me = ob.data
    for name, mats in PLAN.items():
        me = src_me.copy()
        part = bpy.data.objects.new(name, me)
        bpy.context.collection.objects.link(part)

        bm = bmesh.new()
        bm.from_mesh(me)
        bm.faces.ensure_lookup_table()
        drop = [f for f in bm.faces if f.material_index not in mats]
        if drop:
            bmesh.ops.delete(bm, geom=drop, context='FACES')
        loose = [v for v in bm.verts if not v.link_faces]
        if loose:
            bmesh.ops.delete(bm, geom=loose, context='VERTS')
        bm.to_mesh(me)
        bm.free()
        me.update()

        if len(me.polygons) == 0:
            log(f"{name}: empty after extraction; skipped")
            bpy.data.objects.remove(part, do_unlink=True)
            continue

        finish(part, name)
        path = os.path.join(OUT_DIR, name + '.stl')
        bpy.ops.object.select_all(action='DESELECT')
        part.select_set(True)
        bpy.context.view_layer.objects.active = part
        bpy.ops.wm.stl_export(filepath=path, export_selected_objects=True,
                              ascii_format=False)

    bpy.ops.wm.save_as_mainfile(filepath=WORK)
    log(f"wrote STLs -> {OUT_DIR}")


if __name__ == '__main__':
    main()
