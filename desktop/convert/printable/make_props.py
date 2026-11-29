"""Build the two structural props for the 210 mm figure.

Print space matches build_figure.py output: millimetres, +Z up, +Y front, and
the figure's lowest vertex (the tiptoe contact) at z = -3.08. Both props are
generated in that frame so they assemble without guessing offsets.

  base.stl      grass plate, socket fitted to the planted toe, slot for the
                backdrop, sized from the measured footprint
  backdrop.stl  bear-flame panel: flat plate with a tab for the base slot

Dimensions come from v17:

  contact patch   x -12.3..-5.8   y -6.8..0.6    (7 x 9 mm, tiptoe)
  skirt back      y -62.0                         (panel must clear this)
  skirt hem       z  56.7, radius 59.3            (panel visible beyond it)

Shape note: the panel silhouette is a boolean union of prisms (one rounded base
blank, three bowed flame tongues), NOT a smooth spline. A Catmull-Rom outline
through the same points self-intersects 36 times at the notches, and a 300-point
concave n-gon cap then fails to tessellate - 615 open edges. Prisms union
cleanly; the tongues keep their sharp tips.

usage:
  blender -b --python make_props.py -- --out assets/print/props_v1 [--only base]
"""
import argparse
import math
import os
import struct
import sys

import bmesh
import bpy
import numpy as np

# --- measured inputs -------------------------------------------------------
# IMPORTANT: the figure faces -Y (verified by rendering the head from both
# sides: from +Y you see the back of the skull). So "behind her" is +Y, and an
# early version with the panel at -Y put the backdrop in front of her face.
TOP_Z = -3.077            # lowest figure vertex (legs.stl)
SINK = 1.5                # how far the shoe sits INTO the grass
BASE_TOP = TOP_Z + SINK   # the visible grass line
SKIRT_BACK_Y = 57.1       # furthest back the skirt reaches
KICK_Y = 72.7             # furthest back the kicked shoe reaches
BASE_T = 4.0
BASE_Z0 = BASE_TOP - BASE_T

# base plate: rounded rectangle, deep enough at the back to carry the panel
# behind the kicked shoe. An ellipse narrows exactly where the panel mounts,
# which is why the original 90 mm disc plan cannot work with a 124 mm panel.
BASE_X, BASE_Y = 74.0, 72.0
BASE_CY = 10.0
BASE_R = 20.0
BASE_RIPPLE = 1.2         # organic edge wobble, mm

PANEL_T = 3.0
PANEL_Y = 76.0            # front face; must clear KICK_Y
SLOT_Y = PANEL_Y + PANEL_T / 2
SLOT_W = 45.0
SLOT_T = PANEL_T + 0.7
TAB_H = 3.2               # must stay inside the 4 mm plate

# Silhouette pieces, in panel-local (u, v): v = 0 is the grass line.
# Deliberately wider than the skirt (119 mm): the reference's panel shows its
# flame tongues on BOTH sides of the skirt. At 124 mm it was narrower and the
# flames vanished behind the hem.
BLANK_W, BLANK_H, BLANK_R = 72.0, 16.0, 14.0
TONGUES = (
    # base x, base v, half width, tip x, tip v
    (-48.0, 14.0, 18.0, -58.0, 66.0),
    (0.0, 10.0, 22.0, 0.0, 105.0),
    (48.0, 14.0, 18.0, 58.0, 66.0),
)


# --- mesh helpers ----------------------------------------------------------
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def link(name, verts, faces):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.validate()
    # boolean solvers need outward normals; hand-built prisms are easy to wind
    # backwards, and a reversed solid makes EXACT silently do nothing
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    me.update()
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    return ob


def signed_area(poly):
    a = 0.0
    for i in range(len(poly)):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % len(poly)]
        a += x1 * y2 - x2 * y1
    return a * 0.5


def ccw(poly):
    return poly if signed_area(poly) > 0 else list(reversed(poly))


def prism_xy(poly, z0, z1, name="prism"):
    """Extrude an XY polygon along Z.

    Caps are single n-gons: Blender tessellates them at export, which is more
    reliable than doing it up front. Every polygon here is simple by
    construction (hulls, rectangles, triangles), so the n-gon is safe.
    """
    poly = ccw(poly)
    n = len(poly)
    verts = [(u, v, z0) for u, v in poly] + [(u, v, z1) for u, v in poly]
    faces = [list(range(n)), [i + n for i in range(n)]]
    for i in range(n):
        j = (i + 1) % n
        faces.append([i, j, j + n, i + n])
    return link(name, verts, faces)


def prism_xz(poly, y0, y1, name="prism"):
    """Extrude an XZ polygon (u -> x, v -> z) along Y."""
    poly = ccw(poly)
    n = len(poly)
    verts = [(u, y0, v) for u, v in poly] + [(u, y1, v) for u, v in poly]
    faces = [list(range(n)), [i + n for i in range(n)]]
    for i in range(n):
        j = (i + 1) % n
        faces.append([i, j, j + n, i + n])
    return link(name, verts, faces)


def boolean(target, tool, op="DIFFERENCE"):
    m = target.modifiers.new("bool", "BOOLEAN")
    m.operation = op
    m.solver = "EXACT"
    m.object = tool
    bpy.context.view_layer.objects.active = target
    bpy.ops.object.modifier_apply(modifier=m.name)
    bpy.data.objects.remove(tool, do_unlink=True)
    return target


def report(tag, ob):
    xs = [v.co.x for v in ob.data.vertices]
    ys = [v.co.y for v in ob.data.vertices]
    zs = [v.co.z for v in ob.data.vertices]
    print(f"[props] {tag}: {len(ob.data.polygons)} polys  "
          f"x {min(xs):.1f}..{max(xs):.1f}  y {min(ys):.1f}..{max(ys):.1f}  "
          f"z {min(zs):.1f}..{max(zs):.1f}")


def export(ob, path):
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.wm.stl_export(filepath=path, export_selected_objects=True,
                          ascii_format=False)
    print(f"[props] wrote {os.path.basename(path)} "
          f"{len(ob.data.polygons)} polys")


def export_flat(ob, path):
    """Same part, rotated to lie on its face for printing.

    A 144 x 3 mm panel left upright is 541 layers of 3 mm-wide wall on a
    bed-slinger. The assembly STL stays in the shared frame; this one is a
    separate print file, laid flat (3 mm tall, ~15 layers).
    """
    from mathutils import Matrix
    me = ob.data.copy()
    me.transform(Matrix.Rotation(math.radians(90), 4, "X"))
    zs = [v.co.z for v in me.vertices]
    me.transform(Matrix.Translation((0.0, 0.0, -min(zs))))
    flat = bpy.data.objects.new(ob.name + "_flat", me)
    bpy.context.collection.objects.link(flat)
    export(flat, path)
    bpy.data.objects.remove(flat, do_unlink=True)


# --- 2D shapes -------------------------------------------------------------
def rounded_rect(x, y, r, n=180):
    """Rounded rectangle centred on origin, sampled into a closed polygon."""
    pts = []
    cs = [(x - r, y - r, 0.0), (-x + r, y - r, 90.0),
          (-x + r, -y + r, 180.0), (x - r, -y + r, 270.0)]
    for cx, cy, a0 in cs:
        for i in range(n // 4):
            a = math.radians(a0 + 90.0 * i / (n // 4))
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def ripple(poly, amp, cycles=7, centre=(0.0, 0.0)):
    """Low-frequency wobble so the plate reads as a grass patch, not a slab."""
    out = []
    for u, v in poly:
        dx, dy = u - centre[0], v - centre[1]
        r = math.hypot(dx, dy)
        a = math.atan2(dy, dx)
        s = 1.0 + amp / max(1e-6, r) * math.sin(cycles * a)
        out.append((centre[0] + dx * s, centre[1] + dy * s))
    return out


def tongue(bx, bv, half_w, tx, tv, bulge=0.18, n=7):
    """Flame tongue: base corners to a sharp tip, flanks bowed outward.

    Each flank runs corner -> tip; the bow is zero at both ends, so the tip
    stays sharp and the base stays a clean chord. Interpolating the flanks from
    the base CENTRE instead produced a 7 mm needle instead of a 40 mm tongue.
    """
    centre = (bx * 0.35 + tx * 0.65, bv + (tv - bv) * 0.35)
    flanks = {}
    for side in (-1, 1):
        ax, av = bx + side * half_w, bv
        du, dv = tx - ax, tv - av
        L = math.hypot(du, dv) or 1.0
        nx, ny = -dv / L, du / L
        mx, my = ax + du * 0.5, av + dv * 0.5
        if nx * (mx - centre[0]) + ny * (my - centre[1]) < 0:
            nx, ny = -nx, -ny
        pts = []
        for i in range(1, n):
            s = i / n
            bow = bulge * half_w * math.sin(math.pi * s)
            pts.append((ax + du * s + nx * bow, av + dv * s + ny * bow))
        flanks[side] = pts
    return ([(bx - half_w, bv)] + flanks[-1] + [(tx, tv)]
            + flanks[1][::-1] + [(bx + half_w, bv)])


def convex_hull(pts):
    """Monotone chain, for the toe socket outline."""
    pts = sorted(set((round(p[0], 4), round(p[1], 4)) for p in pts))
    if len(pts) < 3:
        return pts

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lo, hi = [], []
    for p in pts:
        while len(lo) >= 2 and cross(lo[-2], lo[-1], p) <= 0:
            lo.pop()
        lo.append(p)
    for p in reversed(pts):
        while len(hi) >= 2 and cross(hi[-2], hi[-1], p) <= 0:
            hi.pop()
        hi.append(p)
    return lo[:-1] + hi[:-1]


def stl_verts(path):
    d = open(path, "rb").read()
    n = struct.unpack_from("<I", d, 80)[0]
    a = np.frombuffer(d, dtype=np.uint8, count=n * 50, offset=84).reshape(n, 50)
    return a[:, 12:48].copy().view("<f4").reshape(n, 3, 3).reshape(-1, 3)


# --- base ------------------------------------------------------------------
def make_base(out, legs_stl):
    poly = ripple(rounded_rect(BASE_X, BASE_Y, BASE_R), BASE_RIPPLE,
                  centre=(0.0, BASE_CY))
    poly = [(u, v + BASE_CY) for u, v in poly]
    base = prism_xy(poly, BASE_Z0, BASE_TOP, "base")

    # Fitted socket. The grass line is 1.5 mm ABOVE the shoe's lowest point, so
    # the shoe actually sits in the pocket instead of balancing on the tip of a
    # curved sole (with the top at the lowest point the pocket can never be
    # entered - it was a knife-edge contact). The pocket outline is the shoe's
    # cross-section near the grass line, grown 0.5 mm for glue.
    v = stl_verts(legs_stl)
    sole = v[(v[:, 2] < TOP_Z + 2.1)]
    hull = convex_hull(sole[:, :2])
    cx = sum(p[0] for p in hull) / len(hull)
    cy = sum(p[1] for p in hull) / len(hull)
    grown = []
    for u, w in hull:
        dx, dy = u - cx, w - cy
        d = math.hypot(dx, dy)
        grown.append((u + 0.5 * dx / d, w + 0.5 * dy / d) if d > 1e-6 else (u, w))
    sock = prism_xy(grown, TOP_Z, BASE_TOP + 0.5, "socket")
    boolean(base, sock)
    print(f"[props] toe socket: {len(hull)}-point hull "
          f"x {min(p[0] for p in hull):.1f}..{max(p[0] for p in hull):.1f} "
          f"y {min(p[1] for p in hull):.1f}..{max(p[1] for p in hull):.1f}")

    # backdrop slot, through the plate so the tab can be glued from underneath
    slot = prism_xy([(-SLOT_W / 2, SLOT_Y - SLOT_T / 2),
                     (SLOT_W / 2, SLOT_Y - SLOT_T / 2),
                     (SLOT_W / 2, SLOT_Y + SLOT_T / 2),
                     (-SLOT_W / 2, SLOT_Y + SLOT_T / 2)],
                    BASE_Z0 - 1.0, BASE_TOP + 0.5, "slot")
    boolean(base, slot)

    export(base, os.path.join(out, "base.stl"))
    return base


# --- backdrop --------------------------------------------------------------
def make_backdrop(out):
    blank = rounded_rect(BLANK_W, BLANK_H, BLANK_R)
    blank = [(u, v + BLANK_H + BASE_TOP) for u, v in blank]
    plate = prism_xz(blank, PANEL_Y, PANEL_Y + PANEL_T, "blank")
    report("blank", plate)

    for bx, bv, hw, tx, tv in TONGUES:
        t = prism_xz([(u, v + BASE_TOP) for u, v in tongue(bx, bv, hw, tx, tv)],
                     PANEL_Y, PANEL_Y + PANEL_T, "tongue")
        boolean(plate, t, "UNION")
    report("panel", plate)

    # tab: a straight tongue below the silhouette, inside the base plate
    tab = [(-SLOT_W / 2 + 0.5, BASE_TOP - TAB_H), (SLOT_W / 2 - 0.5, BASE_TOP - TAB_H),
           (SLOT_W / 2 - 0.5, BASE_TOP + 0.6), (-SLOT_W / 2 + 0.5, BASE_TOP + 0.6)]
    tabm = prism_xz(tab, PANEL_Y + 0.15, PANEL_Y + PANEL_T - 0.15, "tab")
    boolean(plate, tabm, "UNION")
    report("panel+tab", plate)

    export(plate, os.path.join(out, "backdrop.stl"))
    export_flat(plate, os.path.join(out, "backdrop_flat.stl"))
    return plate


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--legs", default=r"D:\AliceShimadaBot\assets\print\v17\legs.stl")
    ap.add_argument("--only", choices=("base", "backdrop", "all"), default="all")
    args = ap.parse_args(argv)

    out = os.path.abspath(args.out)
    os.makedirs(out, exist_ok=True)

    if args.only in ("base", "all"):
        reset()
        make_base(out, args.legs)
    if args.only in ("backdrop", "all"):
        reset()
        make_backdrop(out)

    print(f"[props] base  x +-{BASE_X + BASE_RIPPLE:.1f} y "
          f"{BASE_CY - BASE_Y - BASE_RIPPLE:.1f}..{BASE_CY + BASE_Y + BASE_RIPPLE:.1f}"
          f" z {BASE_Z0:.2f}..{BASE_TOP:.2f}  shoe sinks {SINK:.1f} mm")
    print(f"[props] panel y {PANEL_Y:.1f}..{PANEL_Y + PANEL_T:.1f}  "
          f"gap to skirt back {PANEL_Y - SKIRT_BACK_Y:.1f} mm  "
          f"gap to kicked shoe {PANEL_Y - KICK_Y:.1f} mm")


if __name__ == "__main__":
    main()
