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

Measured on the model at 210 mm (not assumed): each eye decal is
**7.39 × 6.86 mm**. The eye art lives only in the texture, so it has to be
applied after printing.

`make_eye_decals.py` writes a 1:1 sheet at a chosen dpi from the model's own
`Face008_EyeL/EyeR` textures, with a 10 mm scale bar:

```powershell
python desktop/convert/printable/make_eye_decals.py `
  "assets/models/Alice VRM/Alice_original.vrm" assets/print/eyes_1to1_600dpi.png `
  --height 210 --dpi 600
```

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

### Insert material

| Material | Thickness | Notes |
|---|---|---|
| waterslide decal film | ~0.02 mm | recommended: conforms, no visible edge, no socket needed |
| 80 gsm paper | ~0.10 mm | needs a 0.15 mm socket + glue; edge shows, hard to cut at 7 mm |
| photo paper | ~0.20 mm | too thick for a subtle socket |

Printer: laser if available; inkjet decal paper needs a clear coat before
wetting, or the ink runs.

### Eyelashes

At a 7 mm eye, a lash is 0.2–0.3 mm — below reliable FDM. Better:
print a **0.4 mm upper-lid ridge** (survives, gives the eyelid a real edge) and
put the lash line in the decal artwork. A printed lash will either vanish or
come out as a stringy fringe.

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
