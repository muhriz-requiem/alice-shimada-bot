# Scope: hair rebuild — for Claude Desktop + Blender

## Why

Hair is the largest visual mass on the figure and the weakest part of the model.
The current hair (`make_hair.py`, v20+) slices, but reads wrong against the
reference: four identical triangular "teeth" as a fringe, side locks like thin
blades, a back mass like a sail, and a twin-tail like a wire loop.

Everything else about the head is being handled elsewhere. This task is hair
only.

## Inputs

- Scene: `assets/print/work/hair_work.blend` — the current head plus torso, so
  you can see the skull to fit against and the shoulders to stay clear of.
- Reference: `assets/print/ref/kotobukiya/` photos 01, 03, 07, 08, 09.
  Use 03 and 08/09 for the fringe and side locks, 07 (full back) for the back
  mass and hem, 01 for the overall silhouette.
- The existing clump generator, for reference only: `make_hair.py`. Do not try
  to run it; model in Blender instead.

## What the hair is

1. **Crown cap** hugging the skull, with a **black headband arc** over the top.
2. **4–5 bang locks** of different lengths, overlapping at the hairline so no
   gaps show, tips between the brow and the lash line, each with a soft curve
   rather than a cone.
3. **2 side locks**, chin length, in front of the ears, clear of the shoulders.
4. **Wide back mass** covering the nape, with 3 groove ridges and **6 long wavy
   hem locks** (15–21 mm) blown toward +X/+Y.
5. **One ribbon-tied twin-tail on her left (+X)**, a flattened wide ribbon
   volume with an S-curve, plus one thinner sub-strand.
6. **Small ribbons at both temples.**

## Hard constraints (all measured, not stylistic)

- **The figure faces −Y**, her left is **+X**, 1 unit = 1 mm.
- **Bangs must stay out of the eye box**: x ±10 mm, z 172..192 mm in front. Any
  lock inside that box cuts the face.
- **Nothing thinner than 1.5 mm** in the body of a lock; **free tips ≥ 0.6 mm**
  (thinner chips off during support removal).
- **Proud of the skull**: the cap's inner surface should sit 1.5–2 mm off the
  head, and the headband must sit on the cap's OUTER surface or it disappears
  inside it.
- **No hair cards.** Zero-thickness shells do not slice; the whole thing must be
  one or a few closed solids. Join them and use ONE voxel remesh at 0.45–0.5 mm.
- **Do not use `use_even_offset`** when solidifying anything with a jagged rim;
  the miter spikes vertices across the scene.
- Do not modify the head or torso objects.

## Deliverables

1. `assets/print/work/hair.blend` saved after each successful step.
2. `assets/print/v36/hair.stl` at the end — a single closed mesh.
3. A report: bounding box, triangle count, the smallest tip thickness you kept,
   and how many separate solids you started from.

## Acceptance (someone else runs these)

- `check_parts.py`: 0 open edges, low non-manifold count.
- **Slice at 0.20 mm must pass.** This is the gate the old cards failed seven
  times.
- Front render shows both eyes clear of hair.
- Matched-scale silhouette against reference 03 and 07.

## How to work

- Keep every call short (a few seconds). No connected-component sweeps over the
  whole scene, no operators on the torso, no viewport captures.
- Save after each successful step, before attempting the next.
- If a call takes more than ~15 s, stop, save and report rather than retrying.
