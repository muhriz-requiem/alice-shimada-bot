"""Build alice_clean.blend - a clean, organised scene for hand modelling.

Contents:
  Figure   : head (v35, watertight, flat face), torso, legs, skirt
  Hair     : current clumps (known-weaker, kept for reference/rework)
  Props    : base, backdrop
  Guides   : eye almond outlines at the decal size, mouth line, midline, hair
             clearance box - so features land where the 1:1 decal expects
  Reference: three Kotobukiya photos as textured planes at matched scale
  Camera + lights so F12 renders something usable

Units are millimetres (1 unit = 1 mm). Figure faces -Y.

Run: blender -b --factory-startup --python make_clean_scene.py
"""
import glob
import math
import os

import bpy
from mathutils import Vector

REPO = r'D:\AliceShimadaBot'
SRC = os.path.join(REPO, 'assets', 'print', 'v35')
REF = os.path.join(REPO, 'assets', 'print', 'ref', 'kotobukiya')
OUT = os.path.join(REPO, 'assets', 'print', 'work', 'alice_clean.blend')

EYE_X_MM = 6.26          # measured lens centres on the 210 mm figure
EYE_Z_MM = 182.85
DECAL_W_MM = 7.13        # 1:1 eye decal
DECAL_H_MM = 5.60
MOUTH_Z_MM = 177.2       # from the mouth mark, z = 1.161 * 152.625
MOUTH_W_MM = 4.2


def fresh():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = 'METRIC'
    sc.unit_settings.scale_length = 0.001
    sc.unit_settings.length_unit = 'MILLIMETERS'
    return sc


def coll(name):
    c = bpy.data.collections.get(name)
    if c is None:
        c = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(c)
    return c


def import_stl(path, name, collection, smooth=40.0):
    before = set(bpy.data.objects)
    bpy.ops.wm.stl_import(filepath=path)
    new = [o for o in bpy.data.objects if o not in before and o.type == 'MESH']
    for ob in new:
        ob.name = name
        ob.data.name = name
        for c in list(ob.users_collection):
            c.objects.unlink(ob)
        collection.objects.link(ob)
        bpy.ops.object.select_all(action='DESELECT')
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.shade_smooth_by_angle(angle=math.radians(smooth))
    return new[0] if new else None


def almond_curve(name, cx, collection, a=DECAL_W_MM / 2, b=DECAL_H_MM / 2,
                 z=EYE_Z_MM, y=-17.0, n=48):
    """Almond outline: two arcs meeting at pointed corners, at the decal size."""
    cu = bpy.data.curves.new(name, 'CURVE')
    cu.dimensions = '3D'
    sp = cu.splines.new('POLY')
    pts = []
    for i in range(n + 1):                     # upper arc
        t = math.pi * i / n
        pts.append((cx + a * math.cos(t), y, z + b * math.sin(t)))
    for i in range(1, n + 1):                  # lower arc, shallower and pointed
        t = math.pi * i / n
        pts.append((cx - a * math.cos(t), y, z - 0.62 * b * math.sin(t)))
    sp.points.add(len(pts) - 1)
    for p, (x, yy, zz) in zip(sp.points, pts):
        p.co = (x, yy, zz, 1.0)
    ob = bpy.data.objects.new(name, cu)
    collection.objects.link(ob)
    thicken(ob, (0.15, 0.55, 1.0), 0.30)
    return ob


def guide_material(name, colour):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    emit = nt.nodes.new('ShaderNodeEmission')
    emit.inputs['Color'].default_value = (*colour, 1.0)
    emit.inputs['Strength'].default_value = 1.6
    nt.links.new(emit.outputs['Emission'], out.inputs['Surface'])
    return m


def thicken(ob, colour, radius=0.35):
    """Guides must be visible: a zero-width curve renders as nothing."""
    ob.data.bevel_depth = radius
    ob.data.bevel_resolution = 1
    ob.data.materials.append(guide_material('guide_' + colour.__str__(), colour))


def poly_curve(name, pts, collection, colour=(1.0, 0.15, 0.15)):
    cu = bpy.data.curves.new(name, 'CURVE')
    cu.dimensions = '3D'
    sp = cu.splines.new('POLY')
    sp.points.add(len(pts) - 1)
    for p, (x, y, z) in zip(sp.points, pts):
        p.co = (x, y, z, 1.0)
    ob = bpy.data.objects.new(name, cu)
    collection.objects.link(ob)
    thicken(ob, colour)
    return ob


def ref_plane(path, name, collection, centre_x, height_mm=247.0, y=40.0):
    """Reference photo on a plane, scaled so the figure inside it is ~210 mm."""
    img = bpy.data.images.load(path, check_existing=True)
    w, h = img.size
    width_mm = height_mm * (w / h)
    me = bpy.data.meshes.new(name)
    verts = [(-width_mm / 2, 0, -height_mm / 2), (width_mm / 2, 0, -height_mm / 2),
             (width_mm / 2, 0, height_mm / 2), (-width_mm / 2, 0, height_mm / 2)]
    me.from_pydata(verts, [], [(0, 1, 2, 3)])
    me.update()
    uv = me.uv_layers.new(name='UVMap')
    for i, co in enumerate([(0, 0), (1, 0), (1, 1), (0, 1)]):
        uv.data[i].uv = co
    ob = bpy.data.objects.new(name, me)
    ob.location = (centre_x, y, 105.0)
    collection.objects.link(ob)

    mat = bpy.data.materials.new(name + '_mat')
    mat.use_nodes = True
    nt = mat.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    emit = nt.nodes.new('ShaderNodeEmission')
    tex = nt.nodes.new('ShaderNodeTexImage')
    tex.image = img
    nt.links.new(tex.outputs['Color'], emit.inputs['Color'])
    nt.links.new(emit.outputs['Emission'], out.inputs['Surface'])
    me.materials.append(mat)
    return ob


def main():
    sc = fresh()
    fig, hair, props, guides, refs = (coll('Figure'), coll('Hair'),
                                      coll('Props'), coll('Guides'),
                                      coll('Reference'))

    for part in ('head', 'torso', 'legs', 'skirt'):
        p = os.path.join(SRC, part + '.stl')
        if os.path.exists(p):
            import_stl(p, part, fig)
    for part, target in (('hair', hair), ('base', props), ('backdrop', props)):
        p = os.path.join(SRC, part + '.stl')
        if os.path.exists(p):
            import_stl(p, part, target)

    # guides: where the 1:1 decals must land
    almond_curve('eye_L_outline', -EYE_X_MM, guides)
    almond_curve('eye_R_outline', +EYE_X_MM, guides)
    poly_curve('midline', [(0, -17, 168), (0, -17, 197)], guides)
    poly_curve('mouth_line', [(-MOUTH_W_MM / 2, -17, MOUTH_Z_MM),
                              (MOUTH_W_MM / 2, -17, MOUTH_Z_MM)], guides)
    # hair clearance: bangs must stay out of this box (x +-10, z 172..192).
    # A CURVE, not a filled plane - a plane sat in front of the face and blocked it.
    x0, x1, z0, z1, y0 = -10.0, 10.0, 172.0, 192.0, -21.0
    poly_curve('eye_box_keep_clear',
               [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1),
                (x0, y0, z1), (x0, y0, z0)], guides)

    # References: the classic trace-over setup. The front photo sits BEHIND the
    # figure at matched scale, so in Front Ortho you can sculpt over it. The
    # back and side photos are hidden by default (they would block the view).
    picks = [('kotobukiya_alice_shimada03.jpg', 'ref_front_3q', 0.0, 90.0, False, False),
             ('kotobukiya_alice_shimada07.jpg', 'ref_back', 0.0, -90.0, True, False),
             ('kotobukiya_alice_shimada05.jpg', 'ref_side', 95.0, 0.0, True, True)]
    for fn, name, x, y, hidden, rotate in picks:
        p = os.path.join(REF, fn)
        if not os.path.exists(p):
            continue
        ob = ref_plane(p, name, refs, x, y=y)
        if rotate:
            ob.rotation_euler = (0.0, 0.0, math.radians(90))
        if hidden:
            ob.hide_set(True)
            ob.hide_render = True

    # camera + lights so F12 works immediately
    cam_d = bpy.data.cameras.new('cam')
    cam_d.type = 'ORTHO'
    cam_d.ortho_scale = 260
    cam = bpy.data.objects.new('cam', cam_d)
    sc.collection.objects.link(cam)
    cam.location = (0, -600, 110)
    cam.rotation_euler = (math.radians(90), 0, 0)
    sc.camera = cam

    for nm, loc, rot, size, power in (
            ('key', (-320, -420, 400), (0.85, 0, -0.7), 380, 900000),
            ('fill', (380, -300, 160), (1.3, 0, 0.95), 340, 250000)):
        ld = bpy.data.lights.new(nm, 'AREA')
        ld.size = size
        ld.energy = power
        lo = bpy.data.objects.new(nm, ld)
        lo.location = loc
        lo.rotation_euler = rot
        sc.collection.objects.link(lo)

    sc.render.engine = 'CYCLES'
    sc.cycles.samples = 48
    sc.render.resolution_x = 1000
    sc.render.resolution_y = 1400

    bpy.ops.wm.save_as_mainfile(filepath=OUT)
    print('SAVED', OUT)
    for c in bpy.data.collections:
        print('COLL', c.name, len(c.objects))


if __name__ == '__main__':
    main()
