"""Quick shaded preview of the printable STL parts, without opening Blender.

Rasterises each part front + side with a z-buffer and lays them out in a sheet,
so the remesh can be eyeballed for lost detail (hair clumps, face, ruffles).

usage: python preview_parts.py <dir> <out.png>
"""
import glob
import os
import struct
import sys

import numpy as np
from PIL import Image, ImageDraw

CELL_W, CELL_H = 420, 620
MAX_TRIS = 1_500_000


def read_stl(path):
    with open(path, "rb") as f:
        f.seek(80)
        (n,) = struct.unpack("<I", f.read(4))
        raw = f.read(50 * n)
    rec = np.frombuffer(raw, dtype=np.uint8).reshape(n, 50)
    return rec[:, 12:48].copy().view("<f4").reshape(n, 3, 3).astype(np.float64)


def raster(tri, u_axis, v_axis, d_axis, dsign, bbox, W, H):
    u = tri[:, :, u_axis]
    v = tri[:, :, v_axis]
    d = tri[:, :, d_axis] * dsign

    u0, u1, v0, v1 = bbox
    px = (u - u0) / (u1 - u0) * (W - 1)
    py = (1 - (v - v0) / (v1 - v0)) * (H - 1)

    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    ln = np.linalg.norm(n, axis=1, keepdims=True)
    ln[ln < 1e-12] = 1
    n = n / ln
    light = np.array([0.35, 0.55, 0.75])
    light /= np.linalg.norm(light)
    shade = (np.abs(n @ light) * 0.62 + 0.38)
    shade = shade[:, None]

    zbuf = np.full((H, W), 1e18)
    cbuf = np.zeros((H, W, 3))
    base = np.repeat(np.array([[0.80, 0.76, 0.72]]), len(tri), axis=0) * shade

    # largest triangles first: small ones are sub-pixel at preview size
    area = 0.5 * np.linalg.norm(np.cross(tri[:, 1] - tri[:, 0],
                                         tri[:, 2] - tri[:, 0]), axis=1)
    order = np.argsort(-area)
    if len(order) > MAX_TRIS:
        order = order[:MAX_TRIS]

    for t in order:
        x = px[t]
        y = py[t]
        dd = d[t]
        x0, x1 = int(np.floor(x.min())), int(np.ceil(x.max()))
        y0, y1 = int(np.floor(y.min())), int(np.ceil(y.max()))
        if x1 < 0 or y1 < 0 or x0 >= W or y0 >= H:
            continue
        xs = np.arange(max(x0, 0), min(x1, W - 1) + 1)
        ys = np.arange(max(y0, 0), min(y1, H - 1) + 1)
        if len(xs) == 0 or len(ys) == 0:
            continue
        gx, gy = np.meshgrid(xs, ys)
        d0 = (x[1] - x[0]) * (y[2] - y[0]) - (x[2] - x[0]) * (y[1] - y[0])
        if abs(d0) < 1e-9:
            continue
        w0 = ((x[1] - gx) * (y[2] - gy) - (x[2] - gx) * (y[1] - gy)) / d0
        w1 = ((x[2] - gx) * (y[0] - gy) - (x[0] - gx) * (y[2] - gy)) / d0
        w2 = 1 - w0 - w1
        m = (w0 >= 0) & (w1 >= 0) & (w2 >= 0)
        if not m.any():
            continue
        dz = w0 * dd[0] + w1 * dd[1] + w2 * dd[2]
        iy = np.repeat(ys[:, None], len(xs), axis=1)
        ix = np.repeat(xs[None, :], len(ys), axis=0)
        sz = zbuf[iy, ix]
        upd = m & (dz < sz)
        if not upd.any():
            continue
        sz[upd] = dz[upd]
        zbuf[iy, ix] = sz
        sc = cbuf[iy, ix]
        sc[upd] = base[t]
        cbuf[iy, ix] = sc

    img = (np.clip(cbuf, 0, 1) * 255).astype(np.uint8)
    img[zbuf > 1e17] = (26, 27, 32)
    return img


def main(src, out):
    files = sorted(glob.glob(os.path.join(src, "*.stl")))
    if not files:
        raise SystemExit(f"no STL in {src}")
    tris = {os.path.basename(f)[:-4]: read_stl(f) for f in files}

    cols = len(files)
    sheet = Image.new("RGB", (cols * CELL_W * 2 + 20, CELL_H + 30), (16, 17, 21))
    d = ImageDraw.Draw(sheet)
    for k, (name, tri) in enumerate(tris.items()):
        p = tri.reshape(-1, 3)
        lo, hi = p.min(axis=0), p.max(axis=0)
        span = float((hi - lo).max()) * 1.08
        cx, cy, cz = ((lo + hi) / 2).tolist()
        bbox_x = (cx - span / 2, cx + span / 2, cz - span / 2, cz + span / 2)
        bbox_y = (cy - span / 2, cy + span / 2, cz - span / 2, cz + span / 2)

        front = raster(tri, 0, 2, 1, 1, bbox_x, CELL_W, CELL_H)
        side = raster(tri, 1, 2, 0, 1, bbox_y, CELL_W, CELL_H)
        x = k * CELL_W * 2
        sheet.paste(Image.fromarray(front), (x, 28))
        sheet.paste(Image.fromarray(side), (x + CELL_W, 28))
        d.text((x + 6, 8), f"{name}  ({len(tri)} tris)", fill=(255, 220, 120))
        d.text((x + CELL_W + 6, 8), "side", fill=(150, 150, 160))
    sheet.save(out)
    print("wrote", out, sheet.size)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
