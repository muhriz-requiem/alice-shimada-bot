# Canonical build — what was made, with what, and what it printed

`build.ps1` produces `assets/print/<tag>/` plus a `manifest.json` in that folder
recording every parameter. Do not edit a build in place; bump the tag.

```powershell
powershell -ExecutionPolicy Bypass -File desktop/convert/printable/build.ps1 -Tag v16
```

## Canonical parameters

| Parameter | Value | Why |
|---|---|---|
| height | 210 mm | Kotobukiya's listed size; 1:6.55 for a 1.376 m model |
| voxel | 0.50 mm | 0.35 gave a 0.28 mm median wall |
| pose | `skip` | world-space aiming, native units, baked before scaling |
| flat chest | on | bust to 9 mm protrusion, rest pose |
| socket depth | 0.90 mm | **must exceed the 0.5 mm voxel or it is smoothed away** |
| hair | 1.1 mm cards, separate part | fused hair hides the face |
| skirt | rebuilt, 3 tiers, 1.5 mm | source frill cannot be voxelised |

## Parts

| Part | Size (mm) | Notes |
|---|---|---|
| head | 37.5 x 29.5 x 38.1 | bald skull; sockets carved |
| hair | 46.1 x 41.2 x 60.0 | separate piece, glue on |
| torso | 56.6 x 90.0 x 111.6 | includes the raised thigh |
| legs | 55.9 x 98.2 x 56.8 | seam under the skirt hem |
| skirt | 119.4 x 119.4 x 85.6 | prints as its own piece |

## Real sliced numbers (Anycubic Slicer Next 2.0.0.7, Kobra 4, 0.20 mm)

Sliced through `anycubic_mcp.slicer.slice_models` so the errors are structured
rather than parsed from console text.

| Part | Time | Filament | Layers | Status |
|---|---|---|---|---|
| head | 28m 19s | 5.11 g | 191 | slices |
| torso | 1h 42m | 22.21 g | 558 | slices |
| legs | 38m 27s | 5.30 g | 284 | slices |
| skirt | 2h 36m | 54.52 g | 424 | slices at **1.0 mm voxel solid** |
| hair | - | - | - | **fails to slice in 7 forms** (representation problem) |

The estimated total from `check_parts.py` (~112 g) was ~3x the real 33 g for the
three solid parts, plus 54 g for a solid skirt. Trust the slicer, not the model.

## Sliceability findings (measured, not inferred)

| Object | Result |
|---|---|
| head / torso / legs (solid chunks) | slice |
| solid skirt, 1.0 mm voxel (4 non-manifold) | slices |
| solid skirt, 0.4 mm voxel (20 non-manifold) | fails |
| skirt thin shell (1.5 mm walls) | fails |
| 1.5 mm and 0.8 mm flat plates | slice |
| hair: solid cards 1.1 / 0.6 mm, single card, fused 0.3 / 0.6 / 1.0, legacy remesh | all fail |
| hair after the print3d clean operator (**0 non-manifold, watertight**) | **still fails** |

Eliminated one at a time by a control: thickness, size, position, part count,
non-manifold edge count, and hollow-vs-solid. A falsified rule is recorded here
so it is not proposed again:

> ~~solid + <=4 non-manifold edges slices~~ — the cleaned hair had **0**
> non-manifold edges and still failed. The rule is wrong.

The only reliable statement: solid chunks with enough thickness slice; hair-card
geometry does not, in any form tried. **That is a representation problem, not a
repair problem** — the hair needs rebuilding as a few solid clumps, not cleaning.

## Eyes: what the numbers say

Measured on the model at 210 mm (not assumed): each eye lens is
**7.13 × 6.53 mm** (X × Y). The extra 2.85 mm in Z is the *bulge* of the curved
lens, not height — an earlier 7.39 × 6.86 came from projecting that curved
patch with PCA, which inflates both axes. VRM is Y-up; use X and Y.

### Use the anime art, not the VRM texture

The VRM eye material is a full brown iris with **no sclera and no lashes** —
verified by dumping `Face008_EyeL/EyeR` (256², iris only) and the face texture
(`Face008_Skin` has eyelid shading and blush, nothing white). A decal from the
model's own art therefore prints as brown discs with no whites.

`assets/../aliceShimadaEyes.png` supplies the sclera, lash line and highlights.
It is a mirrored L/R pair (mirror-diff 21.7 vs 84.0 direct), 233 × 183 px per
eye = **830 dpi at 7.13 mm**, so 600 dpi wastes nothing. Its 1.27:1 aspect
gives **7.13 × 5.60 mm**, sitting inside the 6.53 mm lens with ~0.45 mm of skin
above and below.

```powershell
# preferred: anime art (sclera + lashes + highlights)
python desktop/convert/printable/make_eye_decals.py `
  --art D:\aliceShimadaEyes.png assets/print/eyes_anime_1to1_600dpi.png --dpi 600

# fallback: model's own iris-only art, drawn at the lens size
python desktop/convert/printable/make_eye_decals.py `
  "assets/models/Alice VRM/Alice_original.vrm" `
  assets/print/eyes_vrm_1to1_600dpi.png --height 210 --dpi 600
```

Each run writes a PNG **and an A4 PDF with the sheet at absolute size**. A
PNG's dpi tag is only a hint that most print dialogs ignore, which is exactly
how a 1:1 sheet ends up 3 % off; the PDF page is 210 × 297 mm, so "actual size"
is genuinely 1:1. The 10 × 1 mm bar is there to prove it with calipers.

### Socket depth is constrained by the voxel, not by taste

The head is voxel-remeshed at 0.5 mm, so **any indent shallower than ~0.5 mm is
erased**. This is why the current 0.9 mm carve is too deep to look right.

| Approach | Depth | Verdict |
|---|---|---|
| carve before remesh | 0.9 mm | survives but visibly deep |
| **carve after remesh** | **0.25 mm** | **invisible (0.1 % of height), catches a fine lid shadow** |
| no socket, decal on a smooth face | 0 | what most garage kits do |

Carving after the remesh means moving `carve_face` to run on the head part
after its seal remesh, using face marks recomputed in posed+scaled space. That
is the correct fix and is not implemented yet.

With 0.02 mm waterslide film **no socket is needed at all** — the film follows
the lens curvature. The post-remesh carve is only worth doing if a thicker
insert (paper, a printed disc) is chosen, so it is deferred rather than
blocking.

### Insert material: white film, not clear

| Material | Thickness | Notes |
|---|---|---|
| **white** waterslide film | ~0.02 mm | **recommended**: the sclera is white and the film is already white; conforms to the lens, no socket needed |
| clear waterslide film | ~0.02 mm | **wrong here**: consumer printers cannot print white, so the sclera would be clear and read as skin |
| 80 gsm paper | ~0.10 mm | needs a 0.15 mm socket + glue; edge shows, hard to cut at 7 mm |
| photo paper | ~0.20 mm | too thick for a subtle socket |

A white sclera is invisible against white film, so the sheet draws a **0.08 mm
grey cut line just outside the silhouette**: you cut on the line, which leaves a
<0.1 mm white border that hides the ink edge instead of creating one.

Printer: laser if available; inkjet decal paper needs a clear coat before
wetting, or the ink runs.

### Eyelashes

At a 7 mm eye, a lash is 0.2–0.3 mm — below reliable FDM. Better:
print a **0.4 mm upper-lid ridge** (survives, gives the eyelid a real edge) and
put the lash line in the decal artwork. A printed lash will either vanish or
come out as a stringy fringe. The anime art already carries the lash line, so
no lash geometry is needed for the decal route.

## Known open issues

1. **Hair does not slice.** Solid cards, alpha-trimmed cards, voxel-fused at
   0.3/0.6/1.0 and a single card all return `exit_code -100
   "found slicing or export error"`. A flat 1.5 mm plate and a 0.8 mm plate slice
   fine, so it is not thinness; solid chunks all slice. Needs either a rebuild as
   a few solid clumps, or investigation in the GUI where the error is visible.
2. **Skirt must be a solid.** The thin-shell version fails; the voxel-solid
   version slices at 54.5 g. `make_skirt` should remesh before export.
3. Non-manifold edges are 2-11 per part and are treated as acceptable without a
   decision. The three that slice prove it is tolerable in practice.
4. Silhouette has never been compared to the reference numerically; likeness is
   eyeballed only.
