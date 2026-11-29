"""Write a 1:1 eye decal sheet for the printed figure.

Two sources are supported:

  --art FILE   a side-by-side two-eye PNG (transparent background), e.g. the
               anime eyes. This is the one to use: the VRM's eye material is a
               brown iris with NO sclera and NO lashes (verified in the texture
               dump), so the anime art supplies the whites, lash line and
               highlights that the model simply does not have.

  VRM          fallback: the model's own Face008_EyeL/EyeR textures.

Either way the sheet is written at a known physical scale with a 10 mm
calibration bar, so the print can be measured with calipers before applying.

Eye size on the 210 mm figure: the eye lens is 7.13 mm wide and 6.53 mm tall.
The VRM's Y axis is up, so width=X and height=Y; the 2.85 mm Z extent is the
lens bulge, not height (measuring Z was the bug that squashed the first sheet).
The anime art is 1.27:1, so at 7.13 mm wide it is 5.63 mm tall and sits inside
the lens with ~0.45 mm of skin above and below.

Print on WHITE waterslide film, not clear: the sclera is white, and on clear
film it would print as nothing and read as skin. The cut line is drawn just
outside the silhouette in light grey because a white sclera is invisible
against white film.

usage:
  python make_eye_decals.py --art D:\\aliceShimadaEyes.png out.png [--dpi 600]
  python make_eye_decals.py <vrm> out.png [--height 210] [--dpi 600]
"""
import argparse
import io
import json
import os
import struct

import numpy as np
from PIL import Image, ImageDraw, ImageFont

COMP = {5121: ('B', 1), 5123: ('H', 2), 5125: ('I', 4), 5126: ('f', 4)}
NCOMP = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}
EYE_MATERIALS = (9, 10)          # Face008_EyeL / EyeR

# measured on the 210 mm figure (see module docstring)
DEFAULT_EYE_W = 7.13
DEFAULT_EYE_H = 6.53             # used only to report the fit, not to stretch art

CUT_LINE = (150, 150, 150, 255)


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


def eye_size(vrm, height):
    """Width/height of each eye lens on the printed figure.

    VRM is Y-up, so the front-facing extent is (X, Y). Z is the bulge of the
    curved lens - treating it as height is what squashed the first sheet.
    """
    data, g, bs = load(vrm)
    scale = height / 1.3763
    prims = g['meshes'][0]['primitives']
    pos = read_accessor(data, g, bs, prims[0]['attributes']['POSITION'])
    out = {}
    for mi in EYE_MATERIALS:
        vs = set()
        for prim in prims:
            if prim.get('material') != mi:
                continue
            idx = read_accessor(data, g, bs, prim['indices']).reshape(-1)
            vs.update(int(v) for v in idx)
        p = pos[sorted(vs)] * scale
        out[mi] = ((p[:, 0].max() - p[:, 0].min()),
                   (p[:, 1].max() - p[:, 1].min()))
    return out


def split_art(path):
    """Cut a side-by-side two-eye sheet into its eyes, in x order (as drawn)."""
    im = Image.open(path).convert('RGBA')
    a = np.array(im)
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
    if len(runs) != 2:
        raise SystemExit(f'expected 2 eyes side by side in {path}, found {len(runs)}')

    eyes = []
    for x0, x1 in runs:
        rows = np.nonzero(mask[:, x0:x1 + 1].any(axis=1))[0]
        y0, y1 = int(rows.min()), int(rows.max())
        eyes.append(im.crop((x0, y0, x1 + 1, y1 + 1)))
    return eyes


def add_cut_line(eye, tw, th, ppm, pad_mm=0.5, line_px=2):
    """Resize to print size and ring the silhouette with a light cut line.

    A white sclera is invisible on white film, so the cut path has to be drawn.
    The line sits just OUTSIDE the silhouette: cutting on it leaves a <0.1 mm
    white border, which hides the ink edge instead of creating one.
    """
    pad = max(2, int(round(pad_mm * ppm)))
    canvas = Image.new('RGBA', (tw + 2 * pad, th + 2 * pad), (0, 0, 0, 0))
    canvas.alpha_composite(eye.resize((tw, th), Image.LANCZOS), (pad, pad))

    a = np.array(canvas)
    mask = a[..., 3] > 8
    grown = mask.copy()
    for _ in range(line_px):
        e = grown.copy()
        e[1:, :] |= grown[:-1, :]
        e[:-1, :] |= grown[1:, :]
        e[:, 1:] |= grown[:, :-1]
        e[:, :-1] |= grown[:, 1:]
        grown = e
    a[grown & ~mask] = CUT_LINE
    return Image.fromarray(a), pad


def font(px):
    for name in ('arial.ttf', 'segoeui.ttf', 'DejaVuSans.ttf'):
        try:
            return ImageFont.truetype(name, px)
        except OSError:
            continue
    return ImageFont.load_default()


def _scratch():
    return ImageDraw.Draw(Image.new('RGB', (1, 1)))


def fit(text, max_px, px):
    """Largest font <= px whose rendering of text fits max_px."""
    d, f = _scratch(), font(px)
    while px > 8 and d.textlength(text, font=f) > max_px:
        px -= 1
        f = font(px)
    return f


def wrap(text, max_px, px):
    """Greedy word wrap measured in pixels, so nothing leaves the sheet."""
    d, f = _scratch(), font(px)
    lines, cur = [], ''
    for word in text.split():
        t = (cur + ' ' + word).strip()
        if cur and d.textlength(t, font=f) > max_px:
            lines.append(cur)
            cur = word
        else:
            cur = t
    if cur:
        lines.append(cur)
    return lines, f


def sheet(eyes, out, dpi, header, footer):
    """eyes: list of dicts with label, img, w_mm, h_mm.

    The printed height is passed in rather than derived from the file: the VRM
    iris texture is a square 256x256 render of a 7.13 x 6.53 mm lens, so
    preserving the texture's aspect would stretch it 9% too tall.
    """
    ppm = dpi / 25.4
    margin, gap = 6.0, 6.0

    placed = []
    for e in eyes:
        tw = int(round(e['w_mm'] * ppm))
        th = int(round(e['h_mm'] * ppm))
        canvas, pad = add_cut_line(e['img'], tw, th, ppm)
        placed.append([e['label'], canvas, pad, e['w_mm'], e['h_mm']])

    max_h = max(p[4] for p in placed)
    sheet_w = margin * 2 + sum(p[3] for p in placed) + gap * (len(placed) - 1)
    avail = (sheet_w - 2 * margin) * ppm

    top = 12.0
    label_y = top + max_h + 3.5
    bar_y = label_y + 10.0
    foot_lines, f_tiny = wrap(footer, avail, int(1.05 * ppm))
    line_h = 2.6
    sheet_h = bar_y + 6.0 + line_h * len(foot_lines)

    W, H = int(round(sheet_w * ppm)), int(round(sheet_h * ppm))
    img = Image.new('RGBA', (W, H), (255, 255, 255, 255))
    d = ImageDraw.Draw(img)
    f_small = fit(header, avail, int(1.4 * ppm))

    d.text((margin * ppm, 2.0 * ppm), header, font=f_small, fill=(0, 0, 0, 255))

    x = margin
    for label, canvas, pad, w_mm, h_mm in placed:
        # the cut-line pad extends outside the decal, hence the -pad offset
        img.alpha_composite(canvas, (int(round((x - pad / ppm) * ppm)),
                                     int(round((top - pad / ppm) * ppm))))
        d.text((x * ppm, label_y * ppm), label, font=f_tiny, fill=(0, 0, 0, 255))
        d.text((x * ppm, (label_y + 2.6) * ppm), f"{w_mm:.2f} x {h_mm:.2f} mm",
               font=f_tiny, fill=(60, 60, 60, 255))
        x += w_mm + gap

    # calibration bar: 10 x 1 mm segments, measured with calipers
    bx, by = margin, bar_y
    w1 = max(1, int(0.25 * ppm))
    for i in range(10):
        d.rectangle([(bx + i) * ppm, by * ppm, (bx + i + 0.9) * ppm,
                     (by + 1.0) * ppm],
                    fill=(0, 0, 0, 255) if i % 2 == 0 else (255, 255, 255, 255),
                    outline=(0, 0, 0, 255), width=w1)
    d.text((bx * ppm, (by + 1.8) * ppm), "10 x 1 mm - caliper check",
           font=f_tiny, fill=(60, 60, 60, 255))

    for i, line in enumerate(foot_lines):
        d.text((margin * ppm, (bar_y + 5.6 + i * line_h) * ppm), line,
               font=f_tiny, fill=(60, 60, 60, 255))

    img = img.convert('RGB')

    # A PNG's dpi tag is a hint that most print dialogs ignore, which is how a
    # 1:1 sheet ends up 97 % or 104 % of size. A PDF page has absolute
    # dimensions, so put the sheet on A4 at true size and ship that as well.
    page_w, page_h = 210.0, 297.0
    at = (10.0, 10.0)
    page = Image.new('RGB', (int(round(page_w * ppm)), int(round(page_h * ppm))),
                     (255, 255, 255))
    page.paste(img, (int(round(at[0] * ppm)), int(round(at[1] * ppm))))
    ImageDraw.Draw(page).text(
        (at[0] * ppm, (at[1] + sheet_h + 2.0) * ppm),
        "A4 - print at 100 % (actual size), not fit-to-page - "
        "verify the 10 mm bar", font=font(int(1.2 * ppm)), fill=(0, 0, 0))

    img.save(out, dpi=(dpi, dpi))
    pdf = os.path.splitext(out)[0] + '.pdf'
    page.save(pdf, 'PDF', resolution=dpi)
    print(f"wrote {out}  {W}x{H}px at {dpi} dpi  sheet {sheet_w:.1f} x {sheet_h:.1f} mm")
    print(f"wrote {pdf}  A4 at {page_w:.0f} x {page_h:.0f} mm, content at {at[0]:.0f},{at[1]:.0f} mm")
    for label, canvas, _, w_mm, h_mm in placed:
        print(f"  {label:<26} {w_mm:.2f} x {h_mm:.2f} mm  "
              f"({canvas.width} x {canvas.height} px incl. cut line)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('vrm', nargs='?', help='VRM to read the eye size/textures from')
    ap.add_argument('out')
    ap.add_argument('--art', help='side-by-side two-eye PNG to print instead')
    ap.add_argument('--height', type=float, default=210.0, help='print height mm')
    ap.add_argument('--dpi', type=int, default=600)
    ap.add_argument('--eye-width', type=float, default=None,
                    help=f'printed eye width mm (default {DEFAULT_EYE_W} or measured)')
    args = ap.parse_args()

    if not args.art and not args.vrm:
        ap.error('need --art FILE or a VRM')

    measured = eye_size(args.vrm, args.height) if args.vrm else {}
    if args.eye_width:
        eye_w = args.eye_width
    elif measured:
        eye_w = max(w for w, _ in measured.values())
    else:
        eye_w = DEFAULT_EYE_W

    header = (f"1:1 at {args.dpi} dpi, figure {args.height:.0f} mm - "
              f"print at 100%")

    if args.art:
        eyes = split_art(args.art)
        src_ppm = eyes[0].width / eye_w
        print(f"art: {os.path.basename(args.art)}  "
              f"{eyes[0].width}x{eyes[0].height} px/eye  "
              f"{src_ppm * 25.4:.0f} dpi at {eye_w:.2f} mm")
        if src_ppm * 25.4 < 300:
            print("  WARNING: under 300 dpi at this size - will look soft")
        labels = ['LEFT (as drawn)', 'RIGHT (as drawn)']
        items = [dict(label=lbl, img=img, w_mm=eye_w,
                      h_mm=eye_w * img.height / img.width)
                 for lbl, img in zip(labels, eyes)]
        footer = ("white film, cut on grey line - clear film "
                  "would make the sclera see-through")
    else:
        data, g, bs = load(args.vrm)
        items = []
        for mi in EYE_MATERIALS:
            img, name = material_image(data, g, bs, mi)
            if img is None:
                continue
            # draw at the lens size, not the square texture's aspect
            h = measured.get(mi, (eye_w, DEFAULT_EYE_H))[1]
            items.append(dict(label=f"{name[:20]} (iris only)", img=img,
                              w_mm=eye_w, h_mm=h))
        footer = "VRM art has no sclera or lashes - prefer --art for the face"
    sheet(items, args.out, args.dpi, header, footer)

    # report, never silently stretch
    for mi, (w, h) in measured.items():
        print(f"  lens material {mi}: {w:.2f} x {h:.2f} mm")
        if w - 0.001 > eye_w:
            print('    note: printed art is narrower than the lens')


if __name__ == '__main__':
    main()
