"""Face decal sheet for the Tripo/Claude model, at 1:1 on A4.

Source: an orthographic 1:1 render of the model's own painted texture
(face_render_1to1.png, 0.025 mm/px). The model's UVs are a scattered atlas and
the print prep remesh destroys them, so the texture cannot be cropped by UV -
rendering the face is the reliable route, and it guarantees the decal matches
what the artist painted.

Measured on the 210 mm figure: the face oval is about 22 x 17 mm and the eyes
4-5.5 mm, i.e. the old 7.13 mm eye art would be oversized on this head.

Output: PNG + PDF (A4, absolute size, 10 mm caliper bar).
"""
import os

from PIL import Image, ImageDraw, ImageFilter, ImageFont

BASE = r'D:\AliceShimadaBot\assets\print'
SRC = os.path.join(BASE, 'face_render_1to1.png')
OUT_PNG = os.path.join(BASE, 'face_decal_tripo_600dpi.png')
OUT_PDF = os.path.join(BASE, 'face_decal_tripo_600dpi.pdf')

MM_PER_PX_SRC = 44.0 / 1760.0        # how the source render was framed
DPI = 600
PPM = DPI / 25.4                     # px per mm on the sheet

CROP_W_MM = 26.0                     # face oval, a little wider than the face
CROP_H_MM = 22.0


def font(px):
    for name in ('arial.ttf', 'segoeui.ttf', 'DejaVuSans.ttf'):
        try:
            return ImageFont.truetype(name, px)
        except OSError:
            continue
    return ImageFont.load_default()


def main():
    src = Image.open(SRC).convert('RGBA')
    cx, cy = src.width // 2, src.height // 2
    half_w = int(CROP_W_MM / 2 / MM_PER_PX_SRC)
    half_h = int(CROP_H_MM / 2 / MM_PER_PX_SRC)
    face = src.crop((cx - half_w, cy - half_h, cx + half_w, cy + half_h))

    # oval mask: keep the face, drop hair at the corners and the bear at the left
    mask = Image.new('L', face.size, 0)
    d = ImageDraw.Draw(mask)
    inset = int(1.2 / MM_PER_PX_SRC)          # 1.2 mm in from the crop edge
    # shifted DOWN so the chin is included and the fringe is not
    dy = int(1.6 / MM_PER_PX_SRC)
    d.ellipse([inset, inset + dy, face.width - inset, face.height - inset + dy], fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(radius=int(0.35 / MM_PER_PX_SRC)))
    face.putalpha(mask)

    # cut line just outside the oval, in light grey (white film is invisible)
    grown = mask.filter(ImageFilter.MaxFilter(5))
    cut = Image.new('RGBA', face.size, (0, 0, 0, 0))
    cut.paste((150, 150, 150, 255), (0, 0), grown)
    cut.paste(face, (0, 0), face)
    decal = cut

    # place at 1:1 on A4
    page_w, page_h = int(210 * PPM), int(297 * PPM)
    page = Image.new('RGBA', (page_w, page_h), (255, 255, 255, 255))
    d = ImageDraw.Draw(page)

    tw = int(round(CROP_W_MM * PPM))
    th = int(round(CROP_H_MM * PPM))
    decal = decal.resize((tw, th), Image.LANCZOS)
    x, y = int(15 * PPM), int(25 * PPM)
    page.alpha_composite(decal, (x, y))

    f_big = font(int(4.0 * PPM))
    f_mid = font(int(2.4 * PPM))
    f_small = font(int(2.0 * PPM))
    d.text((int(15 * PPM), int(10 * PPM)),
           'FACE DECAL - 1:1 on A4, print at 100% (actual size)', font=f_big, fill=(0, 0, 0))
    d.text((int(15 * PPM), int(16 * PPM)),
           'Tripo/Claude model, 210 mm figure. Face oval %.1f x %.1f mm.' % (CROP_W_MM, CROP_H_MM),
           font=f_mid, fill=(60, 60, 60))
    d.text((x, y + th + int(3 * PPM)),
           'cut on the grey line - white film, apply after a gloss coat',
           font=f_small, fill=(60, 60, 60))

    # 10 x 1 mm caliper bar
    bx, by = int(15 * PPM), y + th + int(12 * PPM)
    for i in range(10):
        d.rectangle([bx + i * PPM, by, bx + (i + 0.92) * PPM, by + 1.0 * PPM],
                    fill=(0, 0, 0, 255) if i % 2 == 0 else (255, 255, 255, 255),
                    outline=(0, 0, 0, 255), width=1)
    d.text((bx, by + int(1.6 * PPM)), '10 x 1 mm - caliper check', font=f_small, fill=(60, 60, 60))

    d.text((int(15 * PPM), by + int(9 * PPM)),
           'Steps: gloss coat the face and let it cure -> slide the decal on -> blot ->',
           font=f_small, fill=(60, 60, 60))
    d.text((int(15 * PPM), by + int(11.6 * PPM)),
           'decal setter, then softener, do not touch wrinkles -> thin mist clear coats.',
           font=f_small, fill=(60, 60, 60))

    page.convert('RGB').save(OUT_PNG, dpi=(DPI, DPI))
    page.convert('RGB').save(OUT_PDF, 'PDF', resolution=DPI)
    print('WROTE', OUT_PNG)
    print('WROTE', OUT_PDF)
    print('face %.1f x %.1f mm at %.0f dpi (%d x %d px)' % (CROP_W_MM, CROP_H_MM, DPI, tw, th))


if __name__ == '__main__':
    main()
