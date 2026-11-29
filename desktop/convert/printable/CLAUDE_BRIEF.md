# Brief: 3D-print Alice Shimada — head, hair, pose, props

You are taking over an in-progress project. Read this whole file before doing
anything; it contains measured facts that cost many builds to find, and it is
written so that a **fresh session with no prior context can act on it**.

## Mission

Produce a 210 mm tall FDM-printable figurine (split into parts, printed on an
Anycubic Kobra 4, 0.20 mm layers) that replicates the **Kotobukiya 1/7 Alice
Shimada (2017)**:

- she hugs **Boko**, a tan teddy bear with bandage wraps and a stitched eye patch
- **pink flame backdrop** panel with maroon border and bear line art
- **green grass base** with a tan bear-head relief lying on it
- stripe stockings, black shoes, black pinafore over a white blouse
- face carried by **waterslide decals**, not geometry

Likeness is the acceptance criterion. "Watertight" is not.

## Reference images (study these first)

`assets/print/ref/kotobukiya/kotobukiya_alice_shimada01..09.jpg`

- 01–03: front / three-quarter front. Use for: fringe shape, eye placement,
  arm-to-Boko relationship, skirt tiers.
- 04–06: right side and rear three-quarter. Use for: hair mass, twin-tail
  flow, skirt volume, how the backdrop sits behind her.
- 07: full back. Use for: the back hair locks and their wavy points.
- 08–09: face close-ups. Use for: eye shape, brow, mouth, blush, the headband
  and the two temple ribbons.

There is also `assets/print/ref/PVC9961-1.jpg` (same figure, different angle).

## What already exists and works (do not rebuild)

Repo: `D:\AliceShimadaBot`. All print output is in `assets/print/<tag>/` and is
**gitignored**; only code and docs are committed.

Current build **v30**:

| part | status |
|---|---|
| head | slices 28m 56s / 5.21 g — but shape is poor (see Rework 1) |
| hair | slices 1h 10m 40s / 13.66 g — but shape is poor (see Rework 1) |
| torso | slices 1h 42m 49s / 22.21 g |
| legs | slices 38m 27s / 5.30 g |
| skirt | slices 2h 36m 30s / 54.52 g |
| base | slices 1h 20m / 50.87 g |
| backdrop | slices 31m 44s / 16.57 g (print the `_flat` copy face-down) |

Working pipeline: `build.ps1 -Tag vNN` runs figure + props + validation + render
+ manifest in one go. Face decal sheet at 1:1 already exists
(`make_face_decals.py` → `assets/print/face_1to1_600dpi.pdf`), with eye art
sized 7.13 × 5.60 mm and verified to land within ~0.2 mm of the lens centres at
x ±6.26, z 182.85.

## Rework 1 — head and hair (highest priority)

**The head is the weak point and it is a source problem, not a resolution
problem.** The VRM's face is a flat-ish plane with decal patches plugged into
its openings; it was never a sculpt. Measured: at a 0.3 mm voxel the patch rims
survive as raised rings around each eye, which reads *more* doll-like, not less.
A face-skin-only Laplacian helps a little. The eyelid ridge saturates at
~0.35 mm regardless of request.

So: **build a proper head.** Options, in order of expected quality:

1. Sculpt the head yourself in Blender (start from the existing skull for the
   cranium, ~28 mm wide face), with real eyelids, nose bridge, philtrum, lips,
   jaw and chin, then subtract nothing for the eyes — the decal sits on a lens
   dome. Keep the face **flat-chested anime proportions**: eyes are large, the
   nose is a small bump, the mouth is a shallow line.
2. Take a head from a properly sculpted anime base mesh (CC0 / permissive), then
   fit it to the existing neck and hair cap.
3. If you must reuse the VRM head: keep it at 0.3 mm voxel but smooth the skin
   region hard and *replace* the lens patch with a single smooth dome you place
   yourself; the patch rim must not survive.

**Hair must be rebuilt as solid clumps** (this already works mechanically —
`make_hair.py` — but the shape is wrong). Current faults, from the reference:
bangs read as 4 identical triangular teeth under a brim; the twin-tail reads as
a wire loop; side locks are thin blades that cut into the blouse.

Structure to hit (from photos 03, 07, 08, 09):

- crown cap hugging the skull + black headband arc
- **4–5 bang locks of different lengths**, overlapping at the hairline so no
  gaps show, tips between brow and lash line, with a soft curve rather than a
  cone
- 2 side locks, chin length, in front of the ears, **clear of the shoulders**
- wide back mass with 3 groove ridges and 6 long wavy pointed hem locks
  (15–21 mm), blown toward +X/+Y
- one ribbon-tied twin-tail on her left (+X) as a **flattened, wide ribbon
  volume**, not a tube, plus a thinner sub-strand
- small ribbons at both temples

Hard constraints found by measurement (see also RESEARCH.md):

- the figure faces **−Y**; "behind her" is +Y; her left is +X
- bangs must stay out of the eye box (x ±10, z 172..192 in front) or they cut
  the face
- hair features must be ≥1.5 mm thick and **proud of the cap's outer surface**
  (a 2 mm cap shell buried the headband and the bangs when they were placed at
  skin level)
- **free tips ≥0.6 mm** — 0.35 mm tips chip during support removal; our current
  hem locks taper below the threshold
- **few wide masses beat many thin strands** on FDM: chunky swept locks and a
  few deep grooves read, individual strands do not
- never use `use_even_offset` when solidifying a patch with a jagged rim: the
  miter spiked a vertex to x = −140

Acceptance: `hair.stl` slices; front render shows both eyes; silhouette
compared at matched scale against photos 03/05/07.

**Slicing the head is not the same as slicing the body.** Evidence in
RESEARCH.md: figurine faces want 0.08–0.12 mm layers (0.2 mm reads blocky) and
the face should be **oriented away from supports**, so contacts land on the back
of the skull where hair hides them. The head has only been sliced at 0.20 mm so
far; treat a head slice at 0.10 mm as the real acceptance test.

## Rework 2 — pose

Current pose is `skip`: arms hanging with open palms at the hips, which reads as
clawed hands and loses the whole composition. The reference has:

- both upper arms down and slightly forward
- forearms up and inward, hands meeting in front of the chest, cradling Boko
- one leg straight and standing, the other kicked back and bent (the shoe is up
  behind her, which is why the base's kicked region matters)

Implement as a named pose in `poses.py` (world-direction bone aiming, applied
and baked in native units **before** scaling). Do not scale before applying the
armature — that throws vertices ~45 mm.

## Rework 3 — Boko

~45 mm teddy bear in the crook of the arms: rounded body, head with muzzle, 2
ears, 2 arms, 2 legs, bandage wraps (raised bands), a stitched eye patch, and a
paw pad. Closed solid, separate glue-on part. Acceptance: slices; does not
self-intersect the torso; the hands actually touch it.

## Rework 4 — props

- **Base**: currently a plain rounded plate with an edge ripple. Needs a grass
  texture read (subtle tufts or a sculpted grass lip) and a **1 mm pocket** for a
  tan bear-head insert (head disc, 2 ears, snout, dark eye patch, 3 stitch
  dashes, bandage band). Both must slice; insert drops in flush.
- **Backdrop**: geometry only, and it currently reads as a plain pink sail. The
  reference silhouette is a **flame/bear outline panel** with a maroon border
  and bear line art. Rebuild the outline (prism unions, not one spline — a
  Catmull-Rom through the notches self-intersects 36× and the cap fails), then
  produce art as a 1:1 A4 decal.

## Do-not-retry list (each cost a full build to falsify)

1. **Hair cards do not slice** in any form: solid cards 1.1/0.6 mm, single card,
   fused 0.3/0.6/1.0, legacy remesh, or after a clean with 0 open and 0
   non-manifold edges. Rebuild as closed clumps.
2. **Do not drop materials 3, 9, 10, 11** (mouth, eye lenses, highlight). They
   are patches that *plug holes* in the face skin; dropping them + carving a
   socket printed a skull.
3. **Do not carve eye sockets.** A 0.9 mm carve under a 0.5 mm voxel is a
   crater; 0.02 mm film needs no seat.
4. **Do not use a Laplacian to fix a thin fin.** On the nose it inverted the
   wedge: protrusion went 20.69 → 20.97 mm and head volume collapsed 11.4 → 7.1
   cm³. Use a bounded backward-only clamp instead.
5. **Do not EXACT-boolean a tool that is tangent** to a surface; it is silently
   dropped. Tools must intersect.
6. **Do not boolean-cut the un-remeshed source** to separate parts — it has ~8k
   boundary edges and the cut does not take (a "head" came out 73.6 mm tall with
   torso attached). Bisect by plane + fill the rim instead.
7. **Sub-voxel features are erased.** At 0.5 mm nothing under ~0.5 mm survives;
   a raised edge saturates near 0.35 mm.
8. **A 1.0 mm voxel skirt slices; 0.4 mm and the thin shell do not.**

## Environment

| thing | value |
|---|---|
| Blender | `D:\Apps\Blender-5.2.5\blender.exe` (portable, addons in `%APPDATA%\Blender Foundation\Blender\5.2\scripts\addons`) |
| slicer | Anycubic Slicer Next 2.0.0.7, `C:\Users\muhri\AnycubicSlicerNext\AnycubicSlicerNext.exe` |
| source model | `assets/models/Alice VRM/Alice_original.vrm` (never commit it) |
| build | `powershell -ExecutionPolicy Bypass -File desktop/convert/printable/build.ps1 -Tag vNN` |
| preview | `blender -b --python desktop/convert/printable/render_preview.py -- --dir assets/print/vNN --out out/` |

Slice through the MCP/slicer helper, never by parsing console text:

```python
from anycubic_mcp.presets import PresetStore
from anycubic_mcp.slicer import slice_models
store = PresetStore()
res = slice_models(store, models=[src], printer=None, process=None,
                   filaments=None, overrides=None, output_dir=out, output_name=None,
                   plate=0, arrange=True, orient=False, scale=None,
                   rotate_z=None, copies=None, use_project_settings=False,
                   timeout=2400)
print(res['plates'][0].get('time_normal'), res['plates'][0].get('filament_g'))
```

A failed slice raises `exit_code -100 "found slicing or export error"`.

## Rules

- **One new tag per change.** Never edit a build folder in place.
- **Slice before claiming done.** Mesh statistics cannot see what the slicer
  rejects; `check_parts.py` watertight is necessary, not sufficient.
- State the prediction before the build, then check it; if it fails, write the
  falsified rule into `BUILD.md` so it is never proposed again.
- Print in millimetres as Blender units (1 unit = 1 mm) or the part prints 0.2 mm.
- Never commit `*.vrm` / `*.glb` / `*.pmx`, `AliceVoiceExtraction/`, `_legacy/`,
  `assets/print/`, or real Discord IDs.

## Finishing the face (do not skip the gloss coat)

Decals need a **gloss clear coat under them**, cured, or they adhere poorly and
"silver" (milky air trapped under the film). Procedure, from the modelling
guides in RESEARCH.md:

1. prime + paint the face, then **gloss clear coat the eye area and let it cure**
2. cut the decal on its grey line; soak 5–30 s; slide into place
3. blot water out from the centre with a cotton bud
4. **decal setter** (Micro Set), then **softener** (Micro Sol) — if it wrinkles,
   do not touch it, it flattens as it dries
5. seal with 2–3 **thin mist coats** of clear

## Where to look for detail

- `desktop/convert/printable/RESEARCH.md` — external evidence and what it changes
- `desktop/convert/printable/BUILD.md` — every measurement, with reasons
- `desktop/convert/printable/SKILL.md` — the trap tables
- `desktop/convert/printable/build_figure.py` — the pipeline you will edit
- `desktop/convert/printable/make_hair.py` — clump hair generator
- `desktop/convert/printable/make_props.py` — base + backdrop
- `desktop/convert/printable/make_face_decals.py` — 1:1 decal sheet
