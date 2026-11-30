# Lessons, not failures

Recorded at the user's request on 2026-11-30, when the model source changed from
"rebuild Alice from the VRM" to "Tripo/Claude model, see it through to print".

The VRM route did not produce a figure we wanted. It did produce a set of
**measured facts** that are still in use, and they are why the new model can be
turned into a print quickly instead of re-learning everything.

## What each attempt proved

| attempt | what it proved |
|---|---|
| Solidify the hair cards | Card geometry does not survive this slicer in **7 forms** (1.1/0.6 mm, single card, fused 0.3/0.6/1.0, legacy remesh, cleaned with 0 open edges). Thickness, size, position, part count and manifoldness were each eliminated by a control. Hair must be **closed clumps**. |
| Drop the eye/mouth decal materials | They are not decals: they are **patches plugging holes** in the face skin. Dropping them and carving a socket printed a skull. Keep 3/9/10/11; carve nothing. |
| Carve a 0.9 mm eye socket | Under a 0.5 mm voxel that is a **crater**, not a seat. 0.02 mm film needs no seat. |
| Fix the nose with a Laplacian | It **inverted the wedge**: protrusion rose 20.69 → 20.97 mm and head volume fell 11.4 → 7.1 cm³. Thin features need a bounded, backward-only clamp. |
| Rebuild the head at 0.3 mm | Holds more relief (lid +0.35 mm) but **exposes the source's patch rims**, which reads more doll-like, not less. Finer is not better when the source is not a sculpt. |
| Flatten the face with a 30-iteration Laplacian | Head volume 11.4 → **5.6 cm³** (the face caved in) and 90 non-manifold edges. A Laplacian shrinks toward neighbours; it cannot flatten a pad without pulling the panel in. |
| Flatten with a plane fit + hard rim | Mouth fixed, but **ragged folds** at the rim and the chin over-flattened (4.5 mm) because the mouth mark is the 20 mm patch, not the lips. |
| Flatten with a plane fit + smoothstep rim, lip-sized | Works: **watertight** head, 11.4 cm³, flat mouth, eyes flattened over the decal footprint, no raised geometry. Slices at 0.10 mm. |
| Drive Claude Desktop with windows-mcp | Technically possible, **practically bad and likely against Anthropic's ToS** (Consumer §3.7). Two bridge stalls, lost sessions, a screenshot per reply. The sanctioned route is `claude -p`, which needs Pro/Max or an API key. |

## What transfers to the new model

1. **Voxel remesh is the printability step**, at 0.45–0.5 mm, one pass, after
   closing or thickening the input.
2. **Detail below ~0.5 mm is paint, not geometry** — and a raised edge saturates
   near 0.35 mm. This is why the face is decal-carried.
3. **Free tips need ≥0.6 mm**, or supports snap them.
4. **Slice before believing anything.** Two of the most confident "done" states
   in this project were rejected by the slicer, and one broken model (no head)
   sliced happily at 4h 52m — so the render and the slice are both required.
5. **Never edit a build tag in place**; one tag per change, with a manifest.
6. **Measure, then state the prediction**; when it fails, write the falsified
   rule down so it is not proposed again.
7. **A tangent boolean is silently dropped**; tools must intersect.
8. **No `use_even_offset`** on a jagged rim.

## Where the new source is better, and where it is worse

Better: the pose, Boko, the twin-tail, the ruffled tiers and the base all exist
and are correct, because the model was reconstructed from the reference photos
rather than assembled from a VRM whose hair was cards and whose face was paint.

Worse, for printing:

- it is **one fused mesh**, 39k tris, with **1,085 non-manifold edges** and
  **32 shells**;
- its head/face/hair are **single-sided surfaces** (zero thickness), so a plain
  remesh yields a hollow bowl — it needs Solidify before remeshing;
- the backdrop is a thin plate with ragged edges;
- nothing about it is sized, oriented or split for a printer.

That last list is exactly the part the project already knows how to solve.
