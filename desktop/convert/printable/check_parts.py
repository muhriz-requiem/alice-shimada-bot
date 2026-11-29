"""Watertightness + volume check for the STL parts produced by build_figure.py.

Reads binary STL, welds vertices on a tolerance, then reports:
  - triangle count, bbox (mm)
  - edge use histogram (every edge must appear exactly twice)
  - open edges / non-manifold edges
  - enclosed volume (cm^3) and an FDM filament estimate at 15% gyroid

usage: python check_parts.py <dir-or-stl> [...]
"""
import glob
import os
import struct
import sys
from collections import Counter

import numpy as np


def read_stl(path):
    with open(path, "rb") as f:
        f.seek(80)
        (n,) = struct.unpack("<I", f.read(4))
        raw = f.read(50 * n)
    rec = np.frombuffer(raw, dtype=np.uint8).reshape(n, 50)
    tri = rec[:, 12:48].copy().view("<f4").reshape(n, 3, 3).astype(np.float64)
    return tri


def weld(tri, tol=1e-3):
    p = tri.reshape(-1, 3)
    key = np.round(p / tol).astype(np.int64)
    _, inv = np.unique(key, axis=0, return_inverse=True)
    return inv.reshape(-1, 3), np.unique(key, axis=0).astype(np.float64) * tol


def check(path):
    tri = read_stl(path)
    idx, verts = weld(tri)
    v = tri
    vol = np.einsum("ij,ij->i",
                    v[:, 0], np.cross(v[:, 1], v[:, 2])) / 6.0
    volume = abs(vol.sum()) / 1000.0  # mm^3 -> cm^3
    area = (0.5 * np.linalg.norm(np.cross(v[:, 1] - v[:, 0],
                                          v[:, 2] - v[:, 0]), axis=1)).sum() / 100.0

    e = np.vstack([idx[:, [0, 1]], idx[:, [1, 2]], idx[:, [2, 0]]])
    e = np.sort(e, axis=1)
    _, counts = np.unique(e, axis=0, return_counts=True)
    hist = Counter(counts.tolist())
    open_e = int((counts == 1).sum())
    nonman = int((counts > 2).sum())

    # volume-weighted centre of mass, from the tetrahedra (origin, tri)
    v0, v1, v2 = v[:, 0], v[:, 1], v[:, 2]
    vol6 = np.einsum("ij,ij->i", v0, np.cross(v1, v2))
    tot = vol6.sum()
    com = ((v0 + v1 + v2) / 4.0 * vol6[:, None]).sum(axis=0) / tot \
        if abs(tot) > 1e-9 else np.zeros(3)

    lo = v.reshape(-1, 3).min(axis=0)
    hi = v.reshape(-1, 3).max(axis=0)
    size = hi - lo

    # FDM mass: 1.2 mm walls (3 x 0.4) + 15 % gyroid in the remaining core
    shell = min(volume, area * 0.12)
    core = max(0.0, volume - shell)
    mass = (shell + 0.15 * core) * 1.24

    status = "WATERTIGHT" if open_e == 0 and nonman == 0 else "BROKEN"
    print(f"{os.path.basename(path):<16} {status:<11} tris={len(tri):>7} "
          f"size={size[0]:>6.1f}x{size[1]:>6.1f}x{size[2]:>6.1f}mm "
          f"vol={volume:>6.1f}cm3 area={area:>7.1f}cm2 ~{mass:>5.1f}g "
          f"com=({com[0]:>5.1f},{com[1]:>5.1f},{com[2]:>5.1f})")
    if open_e or nonman:
        print(f"    edges: open={open_e} nonmanifold={nonman} "
              f"hist={dict(sorted(hist.items()))}")
    return status == "WATERTIGHT", volume, mass, com


def main(args):
    files = []
    for a in args:
        if os.path.isdir(a):
            # *_flat.stl are print-orientation copies of a part already in the
            # folder; counting them would double the volume and move the COM
            files += sorted(f for f in glob.glob(os.path.join(a, "*.stl"))
                            if not f.endswith("_flat.stl"))
        else:
            files.append(a)
    if not files:
        print("no STL files found")
        return 1
    ok = 0
    total = 0.0
    mass = 0.0
    wsum = np.zeros(3)
    for f in files:
        good, vol, m, com = check(f)
        ok += good
        total += vol
        mass += m
        wsum += com * vol
    com_all = wsum / total if total > 0 else wsum
    print(f"\n{ok}/{len(files)} watertight | {total:.1f} cm3 enclosed | "
          f"~{mass:.0f} g PLA at 1.2 mm walls + 15 % gyroid")
    print(f"combined COM ({com_all[0]:.1f}, {com_all[1]:.1f}, {com_all[2]:.1f}) mm "
          f"- base/post must sit under this")
    return 0 if ok == len(files) else 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
