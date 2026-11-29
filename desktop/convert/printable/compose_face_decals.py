"""Composite the real eye decals onto a known-scale head render.

Purpose: prove the decal lands on the printed lens instead of assuming it.
The render must be orthographic with a known mm-per-pixel and centre, so the
composite is a measurement, not an artist's guess.

Measured print-space facts used here (scale 152.625 for a 210 mm figure):
  lens centre  x = +-0.041 * sf = +-6.26 mm,  z = 1.198 * sf = 182.85 mm
  lens size    7.02 x 6.40 mm   (rx 0.023, rz 0.021 native)
  decal size   7.13 x 5.60 mm   (art aspect, sits inside the lens)

usage:
  python compose_face_decals.py --render head_front.png --ppm 27.2727 \
      --cx 600 --cy 600 --centre-z 184 --art D:\\aliceShimadaEyes.png \
      --out face_decals_check.png
"""
import argparse
import os
import sys

from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from make_eye_decals import split_art

EYE_X_MM = 6.26
EYE_Z_MM = 182.85
DECAL_W_MM = 7.13
DECAL_H_MM = 5.60


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--render", required=True)
    ap.add_argument("--ppm", type=float, required=True, help="pixels per mm")
    ap.add_argument("--cx", type=float, required=True, help="image x of mm x=0")
    ap.add_argument("--cy", type=float, required=True, help="image y of centre z")
    ap.add_argument("--centre-z", type=float, default=184.0, help="mm at --cy")
    ap.add_argument("--art", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    base = Image.open(args.render).convert("RGBA")
    left, right = split_art(args.art)
    w = int(round(DECAL_W_MM * args.ppm))
    h = int(round(DECAL_H_MM * args.ppm))

    # art is drawn L then R as seen from the viewer, so 'left' goes at x = -6.26
    for img, x_mm in ((left, -EYE_X_MM), (right, +EYE_X_MM)):
        px = args.cx + x_mm * args.ppm
        py = args.cy + (args.centre_z - EYE_Z_MM) * args.ppm
        tile = img.resize((w, h), Image.LANCZOS)
        base.alpha_composite(tile, (int(round(px - w / 2)), int(round(py - h / 2))))
        d = ImageDraw.Draw(base)
        # lens outline for scale: 7.02 x 6.40 mm ellipse at the same centre
        rw, rh = 3.51 * args.ppm, 3.20 * args.ppm
        d.ellipse([px - rw, py - rh, px + rw, py + rh], outline=(255, 0, 0, 160), width=1)

    base.convert("RGB").save(args.out)
    print(f"wrote {args.out}: decals {DECAL_W_MM} x {DECAL_H_MM} mm at "
          f"x +-{EYE_X_MM} z {EYE_Z_MM} mm, {args.ppm:.2f} px/mm, "
          f"lens outline 7.02 x 6.40 mm")


if __name__ == "__main__":
    main()
