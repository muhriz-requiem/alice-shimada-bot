"""Generate a 1:1 eye decal sheet from the model's own eye textures.

The eyes are the one painted feature that cannot survive printing, so they are
printed separately and applied. This writes a sheet at a known physical scale:
600 dpi, each eye exactly the size of its decal quad on the 210 mm figure, with
a 10 mm scale bar and registration crosses so a print can be checked with
calipers before anything is glued.

usage: python make_eye_decals.py <vrm> <out.png> [--height 210] [--dpi 600]
"""
import argparse
import io
import json
import struct

import numpy as np
from PIL import Image, ImageDraw

COMP = {5121: ('B', 1), 5123: ('H', 2), 5125: ('I', 4), 5126: ('f', 4)}
NCOMP = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}
EYE_MATERIALS = (9, 10)          # Face008_EyeL / EyeR


def load(path):
    data = open(path, 'rb').read()
    js_len, = struct.unpack_from('<I', data, 12)
    g = json.loads(data[20:20 + js_len].decode('utf-8'))
    return data, g, 20 + js_len + 8


def read_accessor(data, g, bs, idx):
    a = g['accessors'][idx]
    bv = g['bufferViews'][a['bufferView']]
    fmt, size = COMP[a['componentType']]
    n = NCOMP[a['type']]
    off = bs + bv.get('byteOffset', 0) + a.get('byteOffset', 0)
    stride = bv.get('byteStride') or size * n
    out = np.empty((a['count'], n), dtype=np.float64)
    for i in range(a['count']):
        out[i] = struct.unpack_from('<' + fmt * n, data, off + i * stride)
    return out


def material_image(data, g, bs, mi):
    m = g['materials'][mi]
    pbr = m.get('pbrMetallicRoughness') or {}
    ti = (pbr.get('baseColorTexture') or {}).get('index', -1)
    if ti < 0:
        return None, None
    src = g['textures'][ti].get('source', -1)
    if src < 0:
        return None, None
    im = g['images'][src]
    bv = g['bufferViews'][im['bufferView']]
    off = bs + bv.get('byteOffset', 0)
    raw = data[off:off + bv['byteLength']]
    return Image.open(io.BytesIO(raw)).convert('RGBA'), im.get('name', '')


def quad_size(points):
    """True width/height of a tilted decal quad. An axis-aligned bbox
    underestimates both when the quad follows face curvature, which squashed
    the first sheet, so project onto the best-fit plane and measure there."""
    c = points - points.mean(axis=0)
    cov = np.cov(c.T)
    w, v = np.linalg.eigh(cov)
    order = np.argsort(w)[::-1]
    e1, e2 = v[:, order[0]], v[:, order[1]]
    p1, p2 = c @ e1, c @ e2
    return float(p1.max() - p1.min()), float(p2.max() - p2.min())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('vrm')
    ap.add_argument('out')
    ap.add_argument('--height', type=float, default=210.0, help='print height mm')
    ap.add_argument('--dpi', type=int, default=600)
    args = ap.parse_args()

    data, g, bs = load(args.vrm)
    scale = args.height / 1.3763          # model is 1.3763 m tall, Z up

    # physical size of each decal, from its own geometry
    prims = g['meshes'][0]['primitives']
    pos = read_accessor(data, g, bs, prims[0]['attributes']['POSITION'])
    sizes = {}
    for mi in EYE_MATERIALS:
        vs = set()
        for prim in prims:
            if prim.get('material') != mi:
                continue
            idx = read_accessor(data, g, bs, prim['indices']).reshape(-1)
            vs.update(int(v) for v in idx)
        p = pos[sorted(vs)] * scale
        w, h = quad_size(p)
        sizes[mi] = (w, h)

    px_per_mm = args.dpi / 25.4
    margin = 8.0                          # mm
    eye_w = max(sizes[m][0] for m in sizes)
    eye_h = max(sizes[m][1] for m in sizes)
    sheet_w = margin * 2 + eye_w * 2 + 6
    sheet_h = margin * 2 + eye_h + 16

    W = int(round(sheet_w * px_per_mm))
    H = int(round(sheet_h * px_per_mm))
    sheet = Image.new('RGBA', (W, H), (255, 255, 255, 255))
    d = ImageDraw.Draw(sheet)

    x = margin * px_per_mm
    y = (margin + 4) * px_per_mm
    for mi in EYE_MATERIALS:
        img, name = material_image(data, g, bs, mi)
        if img is None:
            continue
        w_mm, h_mm = sizes[mi]
        tw = int(round(w_mm * px_per_mm))
        th = int(round(h_mm * px_per_mm))
        thumb = img.resize((tw, th), Image.LANCZOS)
        sheet.alpha_composite(thumb, (int(x), int(y)))
        # registration cross and label
        d.line([(x, y + th + 2 * px_per_mm), (x + tw, y + th + 2 * px_per_mm)],
               fill=(0, 0, 0, 255), width=max(1, int(0.15 * px_per_mm)))
        d.text((x, y + th + 3 * px_per_mm),
               f"{name[:22]}  {w_mm:.2f} x {h_mm:.2f} mm", fill=(0, 0, 0, 255))
        x += tw + 6 * px_per_mm

    # 10 mm scale bar, to verify the print with calipers
    bx, by = margin * px_per_mm, (sheet_h - 10) * px_per_mm
    d.rectangle([bx, by, bx + 10 * px_per_mm, by + 1.2 * px_per_mm],
                fill=(0, 0, 0, 255))
    d.text((bx, by - 4 * px_per_mm), "10 mm", fill=(0, 0, 0, 255))
    d.text((margin * px_per_mm, 2 * px_per_mm),
           f"1:1 at {args.dpi} dpi - figure {args.height:.0f} mm - "
           f"check the bar before applying", fill=(0, 0, 0, 255))

    sheet.convert('RGB').save(args.out, dpi=(args.dpi, args.dpi))
    print(f"wrote {args.out}  {W}x{H}px at {args.dpi} dpi")
    for mi in EYE_MATERIALS:
        print(f"  material {mi}: {sizes[mi][0]:.2f} x {sizes[mi][1]:.2f} mm")
    print(f"  sheet: {sheet_w:.1f} x {sheet_h:.1f} mm")


if __name__ == '__main__':
    main()
