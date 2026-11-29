# Canonical build — what was made, with what, and what it printed

> **The finer head is a dead end for the face — measured three ways.** v26
> (0.5 mm head), v30 (0.3 mm + face smoothing) and v32 (v30 + a measured 1.39 mm
> nose bump) were compared at the same angle with the decals composited. The
> 0.3 mm head exposes the source's lens-patch rims and the nose bump turns the
> mid-face into a hard ridge, so v32 reads more like a prosthetic than v26.
> **v26 is the best face base we have.**
>
> v31 (Claude's first attempt) is worse still — dragged eye patches, one eye
> hollowed, protruding lip. It and v32 both slice at 0.10 mm, so this is a
> likeness verdict, not a printability one. See `HANDOFF_v31.md`.
>
> **CURRENT: v35** (`assets/print/v35/`, `manifest.json` beside the parts).
> Slice-verified: head, torso, legs, skirt, base, backdrop, **hair**.
>
> v35 head is the best face base so far and the first **watertight** one:
> 11.4 cm3, 46,936 tris, 0 non-manifold. The mouth patch bulge is gone and the
> eyes are flattened over a 6.1 x 5.6 mm ellipse - the decal's own footprint -
> with **no raised lid or lash geometry**. Eyelid, lash line and smile are
> paint/decal work, by request. Residual: a soft fold where the flattened disc
> meets the cheek.
>
> Head slice at 0.10 mm: 56m 43s / 5.40 g / 380 layers.
>
> Boko is **cancelled** (no source model). Hair is being rebuilt externally
> (`HAIR_SCOPE.md`). v31/v32 are kept only as measured failures - see
> `HANDOFF_v31.md` - and the 0.3 mm head must not be used as the face base.
>
> Face decal sheet: `make_face_decals.py` → `assets/print/face_1to1_600dpi.pdf`.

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
| socket depth | **0** (v19) | 0.02 mm film needs no seat; see the face section |
| face patches | eye/mouth/highlight kept | they plug openings in the face skin |
| hair | 1.1 mm cards, separate part | fused hair hides the face |
| skirt | rebuilt, 3 tiers, 1.5 mm | source frill cannot be voxelised |
| props | base + backdrop in the same tag | socket cut from that tag's legs.stl |

## Parts

| Part | Size (mm) | Notes |
|---|---|---|
| head | 37.5 x 29.5 x 38.1 | eye lens + mouth patch kept; **watertight in v19** |
| hair | 46.1 x 41.2 x 60.0 | separate piece, glue on; **does not slice** |
| torso | 56.6 x 90.0 x 111.6 | includes the raised thigh |
| legs | 55.9 x 98.2 x 56.8 | seam under the skirt hem |
| skirt | 119.4 x 119.4 x 85.6 | prints as its own piece |
| base | 149.8 x 143.2 x 4.0 | grass plate, toe socket, backdrop slot |
| backdrop | 144.0 x 108.2 x 3.0 | flame panel; `_flat.stl` for printing |

## The face is patches, not a surface

The single most important fact about the head. The VRM face has **8,088
boundary edges**, and the eye and mouth openings are bordered by materials
13+9/10 and 13+3: the eye lenses, mouth and skin highlight are **separate
patches that plug holes in the face skin**. Dropping them as "decals" left
holes, `close_mesh` capped them flat, and the 0.9 mm socket carve dished the eye
area deeper — the printed head was a skull: two empty sockets and a mouth pit.

v19 keeps 3/9/10/11, carves nothing, and the eye closes with its **lens bulge**
(7.13 x 6.53 x 2.85 mm) for the waterslide decal to sit on. Head went from 3
non-manifold edges to watertight. Compare
`assets/print/renders_v18/face_compare.png`.

Still wrong on the face: the bangs are card geometry cutting across it, the nose
is a thin fin, and there is no brow/mouth line (they are paint or decal).

## Real sliced numbers (Anycubic Slicer Next 2.0.0.7, Kobra 4, 0.20 mm)

Sliced through `anycubic_mcp.slicer.slice_models` so the errors are structured
rather than parsed from console text. v19 re-sliced after the face change:

| Part | Time | Filament | Layers | Status |
|---|---|---|---|---|
| head | 28m 56s | 5.21 g | 191 | slices (v30: 0.3 mm head + face smoothing) |
| torso | 1h 42m 49s | 22.21 g | 558 | slices |
| legs | 38m 27s | 5.30 g | 284 | slices |
| skirt | 2h 36m 30s | 54.52 g | 424 | slices at **1.0 mm voxel solid** |
| hair | 1h 10m 40s | 13.66 g | 374 | slices at the 0.3 mm head anchor (12.93 g at 0.5 mm) |
| base | 1h 20m | 50.87 g | 20 | slices |
| backdrop | 31m 44s | 16.57 g | 15 | slices **only face-down** (`_flat`) |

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
| hair as closed clumps + solidified skull cap, voxel union 0.45 (v20) | **slices**, watertight, 1h 7m 47s / 12.93 g / 373 layers |
| nose region Laplacian, 8 iters factor 0.6 (v21) | **fails**: protrusion 20.69 → 20.97 mm (up), head volume 11.4 → 7.1 cm³, 2 valence-36 zipper edges. A Laplacian can invert a thin wedge (tip past its base) and self-intersect the face shell |
| nose clamp to bump, cheek-plane base, unsaturated weight (v22) | safe (volume 11.4, watertight) but partial: 20.69 → 19.29 mm; tip weight < 1 and cap base recessed |
| nose clamp, local-plane base + saturated weight (v23) | safe, 20.69 → 19.01 mm; blade → softer ridge (see `face_nose_compare.png`). **Accepted**; region overlaps inner eye lens so finer isolation unreliable — defer to paint |

Eliminated one at a time by a control: thickness, size, position, part count,
non-manifold edge count, and hollow-vs-solid. A falsified rule is recorded here
so it is not proposed again:

> ~~solid + <=4 non-manifold edges slices~~ — the cleaned hair had **0**
> non-manifold edges and still failed. The rule is wrong.

The only reliable statement: solid chunks with enough thickness slice; hair-card
geometry does not, in any form tried. **That is a representation problem, not a
repair problem** — the hair needs rebuilding as a few solid clumps, not cleaning.

**Confirmed in v20:** the clump rebuild slices. The rule that survived every
control is therefore about *representation*, and the clump form satisfies it:
closed swept solids (elliptical rings lofted along guide curves, n-gon caps)
plus a cap copied from the head's own surface and solidified 2 mm, all unioned
by one 0.45 mm voxel remesh. Watertight, 165,780 tris, 17.8 cm³.

## Hair as solid clumps (v20, `make_hair.py`)

Shape taken from the Kotobukiya reference photos (9 angles, incl. back and
closeups): skull-hugging cap + headband arc, 4 pointed bang locks, 2 chin-length
side locks, wide back mass with grooves and 6 long wavy hem locks, one
ribbon-tied twin-tail on her left (+X) with a sub-strand, temple ribbons.

| element | count | placement rule (measured, print mm) |
|---|---|---|
| cap | 1 | head faces outside a curved face window (hairline z = 200 − 0.015 x²), solidified 2 mm plain offset |
| headband | 1 | arc at skull top + 2.4 (above the cap outer surface, else buried) |
| bangs | 4 | centre pair tips z 192.8 (eye box is z 172..192, \|x\| < 10); outer pair \|x\| > 10 below 192; proud of cap outer, overlapping at the hairline |
| side locks | 2 | anchored at measured side surface, chin length z 170 |
| back mass + grooves | 1 + 3 | convex blow-out in +Y/+X; first rings inside the cap so it emerges on a curve |
| hem locks | 6 | 15-21 mm, S-curved, varying length (reference locks are long, not cones) |
| twin-tail + sub | 2 | knot at measured +X side surface; S-curve out/down, tip flick |
| ribbons | 2 | knot + 2 fanned wings + hanging tail, ≥1.5 mm thick |

Anchors come from `front_y / side_x / top_z` measured on the exported head, so
the hair fits this build's posed (slightly yawed) skull exactly. Every solid's
bbox is logged before the union; a 183 mm-wide "hair" in the first build was one
solidify miter spike, found that way.

Acceptance met: slices (1h 7m 47s / 12.93 g / 373 layers), watertight, front
render shows both eyes, matched-scale silhouette comparison against reference
03/05/07 in `assets/print/renders_hair_clumps/sil_compare_final.png`.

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

### No socket. Settled in v19.

The head is voxel-remeshed at 0.5 mm, so any indent shallower than ~0.5 mm is
erased, and a deeper one is a crater. Since the eyes are 0.02 mm waterslide
film, the socket was pure damage: `carve_face` now defaults to depth 0 and is
skipped entirely at 0.

The eye does not need a seat because the **lens geometry is kept** (material
9/10) — the printed face already has the eyeball bulge, and the film conforms to
it. See "The face is patches, not a surface".

| Approach | Depth | Verdict |
|---|---|---|
| carve before remesh | 0.9 mm | **dead** — printed a skull; removed in v19 |
| carve after remesh | 0.25 mm | only if a thick insert (paper/disc) is ever used |
| no socket, film on the lens | 0 | **what v19 does** |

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

### Eyelid ridge: capped at ~0.35 mm by the voxel (measured)

`add_eyelid_ridge` raises a ridge along the upper arc of each lens, outward
only, so a flat decal has a lid edge to sit under instead of reading as a
sticker. Request vs. what the exported head actually shows (front-surface
probes on the upper lid arc, v23 baseline):

| build | request | measured relief (R / L) |
|---|---|---|
| v24 | 0.7 mm | 0.33 / 0.10 mm |
| v25 | 1.0 mm | 0.34 / 0.17 mm |

Doubling the request barely moved the result: at a 0.5 mm voxel a raised edge
saturates at **~0.35 mm**. That is the ceiling, not the design — asking for
more only fattens the lid. Lens seats are untouched (0.00 mm change at both
lens midpoints), so the decal still conforms.

### Mouth: the "muzzle" was the patch, and clamping fixed it

Measured on v24's head, the lower face bulged **3.4 mm at x = 0 relative to
the cheeks 4 mm away** (front y −14.25 vs ≈ −10.9) with a 2 mm groove at
z 176. That is material 3's own curvature — the 20.5 mm patch that plugs the
mouth opening — and in the preview it read as a muzzle.

`smooth_mouth` clamps it back to a shallow lip over a measured cheek plane,
backward only:

| build | mouth bulge | head topology | slice |
|---|---|---|---|
| v25 | 17.80 mm (unchanged) | watertight | 29m 6s / 5.34 g |
| v26 | **14.38 mm** | 2 non-manifold edges | **29m 0s / 5.28 g** |

v26's flatter lower face is visibly closer to the reference
(`assets/print/face_v25_vs_v26.png`). It loses watertightness but **slices**,
and the precedent holds: torso and skirt are also non-watertight and slice.

### Decal placement is verified, not assumed

`compose_face_decals.py` pastes the real 1:1 art onto an orthographic head
render at a known mm/px, then draws the measured 7.02 × 6.40 mm lens ellipse
over it. Measured result: both art centres land within **~0.2 mm** of the lens
centres at x ±6.26, z 182.85 (`assets/print/face_decals_v26.png`). The art
appears wider than the ellipse at mid-height only because it is an almond,
not an ellipse.

### Eyelashes

At a 7 mm eye, a lash is 0.2–0.3 mm — below reliable FDM. Better:
print a **0.4 mm upper-lid ridge** (survives, gives the eyelid a real edge) and
put the lash line in the decal artwork. A printed lash will either vanish or
come out as a stringy fringe. The anime art already carries the lash line, so
no lash geometry is needed for the decal route.

## Props: base and backdrop (v1)

Built by `make_props.py` in the same print frame as the figure, so they
assemble without offsets.

### The figure faces −Y

Verified by rendering the head from both sides: from **+Y you see the back of
the skull**. The build log's "front sign = +1" line refers to native model
space before the pose bake, not print space. The first backdrop was therefore
built at y = −66 and stood **in front of her face**.

```
blender -b --python make_props.py -- --out assets/print/props_v1
```

### Dimensions, measured

| | value | from |
|---|---|---|
| toe contact | 7 × 9 mm, x −12.3..−5.8, y −6.8..0.6 | v17 legs, z < −1 |
| skirt back | y +57.1 | v17 skirt |
| kicked shoe | y up to +72.7, z 13..54 | v17 legs, x > 20 |
| base | 149.8 × 143.2 × 4.0 mm | rounded rect + 1.2 mm edge ripple |
| panel | 144 × 108.2 × 3.0 mm | 72 mm half-width blank + 3 bowed tongues |

The panel sits at y 76..79: 18.9 mm behind the skirt but only **3.3 mm clear of
the kicked shoe**, which is what pushes it back. At 124 mm wide it was narrower
than the 119 mm skirt and the flames vanished behind the hem — 144 mm makes them
show on both sides, as in the reference.

### The shoe sinks 1.5 mm into a fitted pocket

With the grass line at the shoe's lowest vertex the pocket can never be
entered: the figure balances on the tip of a curved sole, a knife-edge contact.
The grass line is therefore at z = −1.58 (1.5 mm above the sole) and the pocket
is the shoe's own cross-section there (33-point hull, +0.5 mm for glue), cut
down to the sole's lowest point.

### Stability with the base (slicer masses, not estimates)

| part | g | com z |
|---|---|---|
| head + torso + legs | 32.6 | — |
| skirt | 54.5 | 94.7 |
| base | 50.9 | −3.6 |
| backdrop | 16.6 | 27.9 |

Assembly COM ≈ **(0.6, 11.3, 58.4) mm**. The base's footprint is x ±75,
y −63..+83, so the tipping margin is ≥ 72 mm in every direction. The figure no
longer tips: the base alone is heavier than the whole body.

### Sliced

| part | layer | time | filament | layers |
|---|---|---|---|---|
| base | 0.20 | 1h 20m | 50.87 g | 20 |
| backdrop | 0.20 | 31m 44s | 16.57 g | 15 |

`backdrop_flat.stl` is rotated to print face-down. Upright it sliced at 541
layers — 108 mm of 3 mm-wide wall on a bed-slinger — and would have been the
worst part in the set.

### Rejected, with the reason

| attempt | result |
|---|---|
| raised line art as tubes, boolean-unioned onto the panel | a tube tangent to the face is **silently dropped** by EXACT (775 polys instead of ~5000); sinking it 0.2 mm gave a 400-edge non-manifold mess |
| smooth Catmull-Rom silhouette | self-intersects **36 times** at the notches; the 300-point concave n-gon cap then fails to tessellate (615 open edges) |
| chamfered front edge via 2D inset | the miter normal points *outward* at the flame tips; the inset loop reached z = −2.3 instead of inside, leaving 114 open edges |
| `tessellate_polygon` caps | drops faces on a 300-point outline with near-duplicate vertices; single n-gon caps build clean |

The line art (bear outlines, maroon border) is therefore **decal/paint work**,
the same decision as the face: the panel is a clean plate and the art is ink.

## Colour: what 4 filaments actually buy

`render_colors.py` renders the printable parts with per-material colours (and
Z-banded stripes on the legs) so the colour plan can be judged on the real
geometry, not on the VRM:

```
blender -b --python render_colors.py -- --dir assets/print/v18 --out out/
```

### Measured cost of multi-colour on one plate

Same four parts, same profile, 4 extruders, parts arranged side by side:

| | filament | time (sport) |
|---|---|---|
| single colour, per part | **87.1 g** | ~5h 30m |
| 4 colours, one plate | **358.9 g** | 22h 27m |

Per extruder: 33.4 / 115.5 / 48.1 / 161.9 g for parts that are 5–54 g each.
That is **4.1× the filament in purge**, because every layer containing more than
one colour flushes three nozzles. The multi-extruder `time_normal` field parses
as "44s" and is unusable; the silent/sport fields are 1d 18h / 22h 27m.

### Two ways of avoiding the purge, both rejected by the slicer

| attempt | result |
|---|---|
| print the parts in assembly position (stacked) | `gcode path conflicts found between torso.stl and head.stl` — the parts touch at z = 165.3 |
| Z-banded copies of one part stacked at the same XY | `gcode path conflicts between band_high.stl and band_low.stl` even with a 5 mm gap |

So per-Z-band colour cannot be done by splitting a part into stacked objects.
It needs per-face/per-part assignment inside a single mesh (3MF), which
`slice_models` does not expose — it assigns one extruder per input file.

### What 4 colours give without any pipeline change

| area | how |
|---|---|
| skirt | separate part, black — 4 extruders not even needed |
| hair | separate part, blonde (geometry still fails to slice) |
| base | separate part, green |
| backdrop | separate part, pink |
| bodice + bow, shoes, stocking stripes, face | **still paint/decal**, because those regions are fused into the torso and legs |

The mockup makes the limit visible: the torso prints as one white lump with
white hands, because blouse + pinafore + skin are a single solid after the
voxel remesh. Splitting the body by garment is the prerequisite for printing
those regions, and it is a geometry job (each region needs its own closed
solid), not a slicer setting.

### The hair, in colour

Grey Workbench renders hid this; colour does not. The card structure reads as
torn foil across the back of the head. Another reason the hair has to be
rebuilt as solid clumps rather than repaired.

## External evidence (RESEARCH.md)

`RESEARCH.md` collects what outside sources say, with links, and what it changes
here. Three findings that matter:

- FDM's detail floor is **~0.5 mm** on a 0.4 mm nozzle; resin reaches 0.02 mm.
  Our measured 0.35 mm ridge ceiling is that floor, not a bug. The face is ink.
- Figurine faces want **0.08–0.12 mm layers** with the face oriented away from
  supports; every slice so far has been 0.20 mm, which is right for the skirt
  and wrong for the head.
- **Free tips need ≥0.6 mm**; our hem locks taper to 0.35 mm and will chip.

Also confirmed: Kotobukiya's Alice is **1/7**, so 210 mm is a faithful size.
Decal work needs a **gloss coat under the decal** or it silvers.

## Head resolution: tested, slices, and is NOT the fix (v27-v30)

Hypothesis: the face is bad because the whole body was voxelled at 0.5 mm, and
0.5 mm is ~7 % of the 28 mm face. Test: cut the head from the **un-remeshed**
surface and voxel it at 0.3 mm, body unchanged.

| build | head | result |
|---|---|---|
| v27 | 0.3 via boolean cut | **broken**: z 129.9..203.5 (73.6 mm), 46 non-manifold — an EXACT boolean on the 8k-boundary source did not cut |
| v29 | 0.3 via plane bisect + rim fill | slices: 28m 56s / 5.21 g, 142k tris, 48 non-manifold |
| v30 | v29 + face-skin smoothing | slices: 28m 56s / 5.21 g, 40 non-manifold |

What the finer voxel actually did (see `assets/print/face_three_way.png`):

- it holds more relief (lid +0.35 mm vs 0.5 mm) — the hypothesis was right about
  resolution;
- it also **exposes the source's construction**: a raised rim around each lens
  patch and a jagged mouth patch. The 0.5 mm voxel had been hiding those seams
  by blurring them.

So a finer head reads *more* like a doll, not more like the figure: this VRM's
face is a flat-ish plane with decal patches glued into its openings, not a
sculpt. Smoothing the face skin (materials 4/13, front only, patches untouched)
recovers part of the difference, but the lens rim survives.

**Rule: do not spend more builds on head resolution.** At 0.3 mm the source's
own patch construction is the limit, and 40 non-manifold edges are the cost.
The next real lever is ink and paint (the decal sheet), or a genuinely sculpted
head, not a smaller voxel.

## The chest "black gouges" are grooves, not holes (measured, v23)

The torso renders with black ragged marks over the blouse. Three tests, in
order, ruled out the alarming explanations:

| test | result | conclusion |
|---|---|---|
| emission shader, black world (no light) | solid silhouette, no through-holes; only 2 thin slits at the collar seam | not holes |
| flat ambient world, `visible_shadow=False` | marks remain, light grey | not shadows |
| colour backfaces red via Geometry node | 0 backfacing pixels in the front view | not flipped normals |

They are the **pinafore strap channels**: material 21 carries bodice +
suspenders, and after the voxel union the straps sit in ragged ~1 mm grooves
instead of reading as crisp raised bands. Cosmetically it is a modelling
weakness (the channels wobble), not a print defect — and once painted black the
grooves sit exactly where the reference's straps are.

Fix if wanted: rebuild the straps as separate raised solids (like the skirt
tiers), not as relief in the fused body.

## Preview renders (what it will look like) vs QC renders (is it sane)

`render_parts.py` is deliberately harsh: Workbench, single colour, **flat**
shading. On a 0.5 mm voxel remesh flat shading shows every quad, so a
print-quality surface reads as shattered glass. That is a renderer artefact.

`render_preview.py` is the presentable view: Cycles CPU, smooth-by-angle 40 deg,
the 4-filament palette, three-point area lights. Use it to judge likeness; use
`render_parts.py` to judge geometry.

```
blender -b --python render_preview.py -- --dir assets/print/v23 --out assets/print/preview_v23
```

Trap: `render_colors.PALETTE` is consumed through `diffuse_color`, which only
Workbench honours. Cycles needs the Principled node's **Base Color** — skipping
that renders everything default white (first preview came out grey).

## Handoff: what to build next, in order

Goal is the Kotobukiya 1/7 Alice Shimada (2017). Reference photo at
`assets/print/ref/PVC9961-1.jpg` (downloaded, not committed; re-fetch from
`https://otakuhq.com/archive/PVC9961-1.jpg`). Every item below is a **new build
tag**; never edit a tag in place.

### 1. Hair as solid clumps — DONE in v20 (`make_hair.py`)

Slices, watertight, eyes visible, silhouette compared. See "Hair as solid
clumps" above. Remaining likeness work on the hair is paint (blonde, black
band/ribbons), not geometry.

### 2. Face finishing — sheet DONE, nose in v21

Bangs clear of the eyes (v20). The **face decal sheet** exists:
`make_face_decals.py` → `assets/print/face_1to1_600dpi.png/.pdf` with eyes
(anime art), brows (VRM ink sized through its UV span: 6.34 × 0.60 mm), a drawn
smile (the VRM mouth texture is an opaque atlas, not ink) and reference-style
diagonal blush strokes. Same cut line / caliper bar / A4-absolute-size approach.

Face geometry is now done: lid ridge (v25, ~0.35 mm ceiling), mouth clamp (v26,
muzzle 17.80 → 14.38 mm), nose clamp (v23) — all measured, all slicing. What is
left on the face is applying the decal.

Nose: `--smooth-nose` (v23, accepted). v21's region Laplacian was falsified
(inverted the wedge, zippered the head); v22/v23 clamp the fin back to a gaussian
bump over a measured face plane — backward-only, bounded, cannot invert. v23
turns the blade into a softer ridge (`assets/print/face_nose_compare.png`).
Caveat: the nose band overlaps the inner-lower eye lens, so automated isolation
is unreliable at 0.5 mm; any further nose refinement is paint/decal work, not
another geometry pass.

### 3. Boko, hugged

Biggest likeness gap. Requires an arm pose first: both upper arms down/forward,
forearms up and inward so the hands meet in front of the chest (the current
`skip` pose has open palms at the hips). Then a bear ~45 mm in the crook of the
arms with bandage wraps, stitched eye patch and a paw pad.

Acceptance: bear is a closed solid that slices; no self-intersection with the
torso; hands actually touch the bear (it is a separate glue-on part).

### 4. Bear-head relief on the base

Tan insert, ~40 mm: head disc, 2 ears, snout, dark eye patch, 3 stitch dashes,
bandage band. Base gets a 1 mm pocket so the insert registers and can be printed
in a second colour. Acceptance: both slice; the insert drops into the pocket
flush.

### 5. Backdrop art

1:1 A4 decal: maroon border following the panel silhouette and the two bear
outlines, over the pink field. The panel geometry is done; this is ink.

### 6. Garment split (only if 4-colour printing is wanted)

The torso is blouse + pinafore + skin as one solid, and the legs are stockings +
shoes. Splitting them by garment is a geometry job (each region needs a closed
solid), not a slicer setting. Without it, 4 colours only buy the four big
separate parts (skirt, hair, base, backdrop).

## Known open issues

1. **Hair does not slice** — see handoff item 1.
2. Non-manifold edges are 0–11 per part. head/legs are watertight in v19; torso,
   skirt and hair are not, and all still slice except hair.
3. Silhouette has never been compared to the reference numerically; likeness is
   eyeballed only.
4. **Boko is not modelled**, and the arms are posed for open palms, not hugging.
5. **Backdrop art is not done**; the panel is geometry only.
6. The base is 50.9 g — heavier than the entire body (32.6 g) because a 4 mm
   plate at 3 walls is mostly solid. 3 mm would save ~15 g at the cost of 1 mm
   of socket depth.
7. No brow or mouth line on the printed face; both must come from the decal.
8. **Multi-colour needs the garment split** — measured at 4.1× filament for
   interleaved colours on one plate.
