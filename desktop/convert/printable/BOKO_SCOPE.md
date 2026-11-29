> **CANCELLED** - the user dropped Boko on 2026-11-29: too much work with no source model.
> Kept for reference only; do not action.

# Scope: Boko (the teddy bear) â€” for Claude Desktop + Blender

## Why this is the next task

Boko changes the silhouette of the whole piece more than any face tweak. The
reference has her hugging a bandaged teddy against her chest with both arms; our
figure currently has open palms at the hips and no bear. Adding a convincing
Boko plus a cradling pose is the single biggest likeness gain left.

**Claude's job: model Boko.** The pose is NOT part of this task â€” it is a
pipeline change (`poses.py` + rebuild) done separately, because the figure's
geometry is baked to STLs.

## Reference

`assets/print/ref/kotobukiya/kotobukiya_alice_shimada01.jpg` (front),
`03` (three-quarter), `08` and `09` (close-ups of the bear).

What Boko is: a tan teddy bear, about 45 mm at 1:7, held upright against her
chest. Bandage wraps over the head and one paw, a stitched patch over one eye,
a single button eye on the other side, a round muzzle with a small stitched
mouth, two round ears, stubby arms and legs, stitched seams and a paw pad.

## Placement and size (measured targets, in the print frame)

The figure faces **âˆ’Y**, her left is **+X**, 1 unit = 1 mm.

| quantity | target |
|---|---|
| bear height (ears to feet) | **44-48 mm** |
| bounding box | fits inside x âˆ’24..+24, y âˆ’60..âˆ’18, z 116..168 |
| centre | roughly x 0, y âˆ’38, z 142 |
| orientation | upright, back against the chest, facing âˆ’Y (same way she faces) |
| arms | raised slightly, as if being held under the armpits |

Hard rules:

- **Closed solid.** One watertight mesh, no open shells, no non-manifold fans.
- **No feature thinner than 0.8 mm**, including ears, stitches and bandage edges.
  Trim or omit anything finer; it will not print and will snap.
- **Separate part.** Do not merge it into the torso. It will be printed and glued.
- It may overlap the torso by up to 1 mm where it touches the chest (glue
  surface), but must not visibly sink into the blouse.
- Do not modify, hide or delete the figure meshes. Add Boko as a new object.

## Deliverables

1. `assets/print/work/boko.blend` saved after each successful step.
2. `assets/print/v33/boko.stl` exported at the end.
3. A short report: bounding box, vertex/triangle count, the smallest feature
   you deliberately kept, and what you simplified versus the reference.

## Acceptance (the person verifying will run these)

- `check_parts.py`: 0 open edges, and non-manifold edges low enough to slice.
- Slice at 0.20 mm: must pass.
- Bounding box inside the limits above.
- Silhouette compared against reference 08 at matched scale.

## How to work in this session

- Scene: `assets/print/work/body_only.blend` (torso present so you can see the
  chest you are fitting against; ~200k tris).
- Keep every Blender call short â€” a few seconds. No operators over the whole
  scene, no voxel remesh of the figure, no viewport captures (they stall the
  bridge on this scene size).
- Save after each successful step, before attempting the next.
- If a call takes more than ~15 seconds, stop, save, and report.
- Do not export or slice the figure itself; only Boko.

## Out of scope this turn

Head, hair, pose, backdrop, base relief, garment split. One task only.

