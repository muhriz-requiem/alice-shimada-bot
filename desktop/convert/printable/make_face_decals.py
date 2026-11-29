"""1:1 face decal sheet: eyes + brows + mouth + cheek blush, on one A4 PDF.

Extends make_eye_decals.sheet (same cut line, caliper bar, absolute-size A4).
Sources, measured not assumed:
  eyes   --art anime PNG (sclera/lashes/highlights the VRM does not have)
  brows  VRM material 12 overlay, alpha-trimmed, drawn at its measured extent
  mouth  VRM material 3 patch art, alpha-trimmed, at its measured extent
  blush  drawn: the reference (Kotobukiya photos 08/09) shows 4 short diagonal
         pink strokes per cheek, not a soft airbrush patch

VRM is Y-up: printed width = X extent, height = Y extent (Z is depth/bulge).

usage:
  python make_face_decals.py "assets/models/Alice VRM/Alice_original.vrm" \
      --art D:\\aliceShimadaEyes.png assets/print/face_1to1_600dpi.png --dpi 600
"""
import argparse
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from make_eye_decals import (DEFAULT_EYE_W, eye_size, load, material_image,
                             read_accessor, sheet, split_art)

BROW_MAT, MOUTH_MAT = 12, 3


def feature_points(vrm, height, mi):
    data, g, bs = load(vrm)
    scale = height / 1.3763
    prims = g['meshes'][0]['primitives']
    pos = read_accessor(data, g, bs, prims[0]['attributes']['POSITION'])
    vs = set()
    for prim in prims:
        if prim.get('material') != mi:
            continue
        idx = read_accessor(data, g, bs, prim['indices']).reshape(-1)
        vs.update(int(v) for v in idx)
    if not vs:
        return None
    return pos[sorted(vs)] * scale


def extent(p):
    return (p[:, 0].max() - p[:, 0].min(), p[:, 1].max() - p[:, 1].min())


def feature_size(vrm, height, mi):
    """Printed (X, Y) extent of one material's vertices, mm."""
    p = feature_points(vrm, height, mi)
    return None if p is None else extent(p)


def brow_uv_span(vrm):
    """UV extent of the brow overlay quads (usually 0..1); the ink's physical
    size is its pixel fraction of the texture divided by this span."""
    data, g, bs = load(vrm)
    prims = g['meshes'][0]['primitives']
    us, vs = [], []
    for prim in prims:
        if prim.get('material') != BROW_MAT:
            continue
        uv = read_accessor(data, g, bs, prim['attributes']['TEXCOORD_0'])
        us.append((uv[:, 0].min(), uv[:, 0].max()))
        vs.append((uv[:, 1].min(), uv[:, 1].max()))
    if not us:
        return (1.0, 1.0)
    su = max(b for _, b in us) - min(a for a, _ in us)
    sv = max(b for _, b in vs) - min(a for a, _ in vs)
    return (max(su, 1e-6), max(sv, 1e-6))


def ink_runs(img):
    """Split an overlay texture into its ink blobs by empty column runs."""
    a = np.array(img)
    mask = a[..., 3] > 8
    cols = mask.any(axis=0)
    runs, start = [], None
    for i, v in enumerate(cols):
        if v and start is None:
            start = i
        elif not v and start is not None:
            runs.append((start, i - 1))
            start = None
    if start is not None:
        runs.append((start, len(cols) - 1))
    out = []
    for x0, x1 in runs:
        rows = np.nonzero(mask[:, x0:x1 + 1].any(axis=1))[0]
        out.append(img.crop((x0, int(rows.min()), x1 + 1, int(rows.max()) + 1)))
    return out


def alpha_trim(img):
    a = np.array(img)
    mask = a[..., 3] > 8
    rows = np.nonzero(mask.any(axis=1))[0]
    cols = np.nonzero(mask.any(axis=0))[0]
    if len(rows) == 0 or len(cols) == 0:
        return None
    return img.crop((int(cols.min()), int(rows.min()),
                     int(cols.max()) + 1, int(rows.max()) + 1))


def smile_tile(w_mm=4.2, h_mm=1.6, ppm=600 / 25.4):
    """Reference mouth: one small closed smile curve, corners turned up."""
    W, H = int(w_mm * ppm), int(h_mm * ppm)
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    lw = max(2, int(0.30 * ppm))
    pts = []
    for i in range(25):
        u = i / 24.0
        x = W * (0.06 + 0.88 * u)
        y = H * (0.30 + 0.45 * math.sin(math.pi * u))
        pts.append((x, y))
    d.line(pts, fill=(122, 74, 58, 255), width=lw, joint='curve')
    return im


def blush_tile(strokes=4, w_mm=5.0, h_mm=3.2, ppm=600 / 25.4):
    """Reference cheek: 4 parallel diagonal pink strokes, rounded ends."""
    W, H = int(w_mm * ppm), int(h_mm * ppm)
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    lw = max(2, int(0.45 * ppm))
    for i in range(strokes):
        x0 = W * (0.12 + 0.22 * i)
        d.line([(x0, H * 0.85), (x0 + W * 0.16, H * 0.15)],
               fill=(238, 150, 140, 235), width=lw)
    return im


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('vrm')
    ap.add_argument('out')
    ap.add_argument('--art', required=True)
    ap.add_argument('--height', type=float, default=210.0)
    ap.add_argument('--dpi', type=int, default=600)
    args = ap.parse_args()

    ppm = args.dpi / 25.4
    measured = eye_size(args.vrm, args.height)
    eye_w = max(w for w, _ in measured.values())
    items = []
    for lbl, img in zip(('eye L', 'eye R'), split_art(args.art)):
        items.append(dict(label=lbl, img=img, w_mm=eye_w,
                          h_mm=eye_w * img.height / img.width))

    data, g, bs = load(args.vrm)
    # brows: the texture holds ONE stroke (256x64, single ink run); the model
    # instances it per side through UVs. So L/R are mirror copies of one ink,
    # each sized from its own side's vertex extent (x sign).
    p = feature_points(args.vrm, args.height, BROW_MAT)
    img, name = material_image(data, g, bs, BROW_MAT)
    if p is not None and img is not None:
        runs = ink_runs(img)
        if len(runs) == 1:
            ink = runs[0]
            # the overlay quad is bigger than the ink: map the ink's pixel
            # box through the quad's UV span to get its true physical size
            uv = brow_uv_span(args.vrm)
            for lbl, side, mir in (('brow L', p[p[:, 0] < 0], False),
                                   ('brow R', p[p[:, 0] >= 0], True)):
                w, h = extent(side)
                su, sv = uv
                iw = w * (ink.width / img.width) / su
                ih = h * (ink.height / img.height) / sv
                tile = ink.transpose(Image.FLIP_LEFT_RIGHT) if mir else ink
                items.append(dict(label=lbl, img=tile, w_mm=iw, h_mm=ih))
                print(f'  {lbl}: quad {w:.2f} x {h:.2f} mm, uv span '
                      f'{su:.2f} x {sv:.2f} -> ink {iw:.2f} x {ih:.2f} mm '
                      f'({ink.width / iw * 25.4:.0f} dpi)')
        else:
            print(f'  WARNING: brow ink runs = {len(runs)}, expected 1; skipped')
    else:
        print('  WARNING: no brow art/extent; skipped')

    # mouth: material 3's texture is an atlas quadrant (opaque blocks), not
    # lip ink - measured 20.5 x 12 mm is the plug quad, not the mouth. The
    # reference mouth is a small closed smile, so draw it.
    items.append(dict(label='mouth (drawn)', img=smile_tile(ppm=ppm),
                      w_mm=4.2, h_mm=1.6))
    print('  mouth: drawn smile 4.20 x 1.60 mm (VRM mouth tex is an atlas, '
          'not ink)')

    items.append(dict(label='blush L', img=blush_tile(ppm=ppm),
                      w_mm=5.0, h_mm=3.2))
    items.append(dict(label='blush R', img=blush_tile(ppm=ppm),
                      w_mm=5.0, h_mm=3.2))

    header = (f'FACE 1:1 at {args.dpi} dpi, figure {args.height:.0f} mm - '
              f'print at 100%')
    footer = ('white film, cut on grey line - eyes sit on the lens bulge, '
              'brows/mouth on the skin; blush strokes diagonal as reference')
    sheet(items, args.out, args.dpi, header, footer)


if __name__ == '__main__':
    main()
