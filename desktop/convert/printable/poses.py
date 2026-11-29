"""Pose presets for the printable figure, expressed as WORLD-SPACE directions.

Why not Euler angles: MMD/VRM bone local axes vary per bone and per importer,
and errors compound down a chain (a wrong sign on a shoulder flips the whole
arm). Aiming each bone at a world direction is unambiguous and parent-safe.

Convention, from the axis probes and the front render:
    character faces -Y, up is +Z
    her RIGHT = -X, her LEFT = +X

Each pose is an ORDERED mapping (parents before children):
    bone name -> (x, y, z) desired world direction of the bone
                 or (x, y, z, twist_degrees) to also roll about the bone axis
"""
import math

POSES = {
    "skip": {
        # torso: forward lean plus a roll toward her left (4th value = twist)
        "上半身": (-0.06, -0.10, 1.0, 12.0),
        "上半身2": (-0.04, -0.06, 1.0, 8.0),
        # head: looking slightly down and to her right, counter-twisted.
        # Keep the tilt shallow or the bangs hide the whole face.
        "首": (-0.03, -0.07, 1.0, -8.0),
        "頭": (-0.02, -0.08, 1.0, -6.0),

        # arms folded up in front of the chest, holding the bear.
        # forearms point forward rather than inward, so the hands stay apart
        # by roughly the bear's width instead of crossing.
        "右腕": (-0.12, -0.28, -0.95),
        "右ひじ": (0.38, -0.82, 0.43),
        "右手首": (0.26, -0.92, 0.30),
        "左腕": (0.12, -0.28, -0.95),
        "左ひじ": (-0.38, -0.82, 0.43),
        "左手首": (-0.26, -0.92, 0.30),

        # legs: right planted and near-vertical; left kicked BACK and out to
        # her left, shin angled so the foot stays below the skirt hem and is
        # visible from the front (a lifted foot hides behind the skirt).
        "右足": (0.04, -0.10, -0.99),
        "右ひざ": (0.02, 0.02, -1.0),
        "右足首": (0.02, -0.95, -0.30),
        "左足": (0.30, 0.42, -0.86),
        "左ひざ": (0.22, 0.80, -0.56),
        "左足首": (0.05, 0.35, -0.94),
    },
}


def resolve(name):
    if name not in POSES:
        raise SystemExit(f"unknown pose {name!r}; have {sorted(POSES)}")
    return POSES[name]


def apply_aim(arm, pose):
    """Aim bones at world directions, parents first. Shared by the previewer
    and the print build so both use identical maths."""
    import bpy
    from mathutils import Matrix, Vector

    for pb in arm.pose.bones:
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
        pb.location = (0.0, 0.0, 0.0)
        pb.scale = (1.0, 1.0, 1.0)
    bpy.context.view_layer.update()

    inv = arm.matrix_world.inverted().to_3x3()
    for bone, wdir in pose.items():
        pb = arm.pose.bones.get(bone)
        if pb is None:
            print("MISSING", bone)
            continue
        twist = 0.0
        if len(wdir) == 4:
            wdir, twist = wdir[:3], wdir[3]
        d = (inv @ Vector(wdir)).normalized()
        if d.length < 1e-9:
            continue
        cur = (pb.tail - pb.head).normalized()
        q = cur.rotation_difference(d)
        pb.matrix = (Matrix.Translation(pb.head) @ q.to_matrix().to_4x4()
                     @ Matrix.Translation(-pb.head) @ pb.matrix)
        if twist:
            # roll about the bone's own axis, after aiming
            pb.matrix = pb.matrix @ Matrix.Rotation(
                math.radians(twist), 4, "Y")
        bpy.context.view_layer.update()
