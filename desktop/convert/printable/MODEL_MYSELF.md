# Modelling it yourself — scene guide

Open `assets/print/work/alice_clean.blend` in Blender 5.2. Units are
millimetres (1 Blender unit = 1 mm), so what you measure is what prints.
The figure faces **−Y**; her left is **+X**.

Rebuild the scene any time with:

```
blender -b --factory-startup --python desktop/convert/printable/make_clean_scene.py
```

## What is in the file

| collection | contents | notes |
|---|---|---|
| **Figure** | `head`, `torso`, `legs`, `skirt` | `head` is v35: watertight, flat face panel, decal-ready |
| **Hair** | `hair` | current clumps — slices, but the shape is the weakest part |
| **Props** | `base`, `backdrop` | |
| **Guides** | eye almonds, midline, mouth line, eye box | do not print these |
| **Reference** | 3 photos | front visible behind the figure; back and side hidden |

Camera `cam` is orthographic and framed for the figure; F12 renders. Two area
lights are set up. `N` opens the sidebar if you need names and dimensions.

## The guides are measurements, not decoration

- **Blue almonds** (7.13 × 5.60 mm at x ±6.26, z 182.85) are the 1:1 eye decals'
  footprint. The film must sit inside them; the printed face should be flat
  there so the decal does not bridge a rim.
- **Red midline** is the symmetry plane. **Red mouth line** is at z 177.2, 4.2 mm
  wide — the decal smile goes there, so the surface stays flat.
- **Red box** (x ±10, z 172–192) is the eye clearance volume: **bangs must stay
  out of it** or they cut the face.

## Rules that decide whether it prints

These are all measured on this project, not conventions:

1. **Nothing under ~0.5 mm survives.** The print path voxel-remeshes at 0.5 mm
   (0.3 mm for the head only), so sub-voxel relief disappears and a raised edge
   saturates near 0.35 mm. Fine detail belongs in paint and decals.
2. **No features thinner than 0.6 mm**, especially free tips — they snap during
   support removal.
3. **Every part must be a closed solid.** Open shells print as a thin wall or
   fail outright. Hair cards never slice; this was tried seven times.
4. **Voxel remesh is what makes it printable.** Anime meshes are thousands of
   overlapping shells; one remesh at 0.45–0.5 mm unifies them. Decimate after.
5. **Tools must intersect, never touch**: an EXACT boolean whose tool is exactly
   tangent is silently dropped.
6. **No `use_even_offset`** when solidifying a jagged rim — the miter spikes
   vertices across the scene (it produced a 183 mm wide "hair" once).
7. **Do not carve eye sockets.** A 0.5 mm-era carve under the skin prints as a
   crater; two attempts produced a skull look.
8. **The face is decal-carried.** Eye lenses, mouth and brows are ink. Geometry
   only needs correct broad forms: brow, jaw, chin, a small nose, flat eye and
   mouth panels.

## Workflow that will not waste a build

1. Duplicate the part you are changing (`Shift+D`), rename it, leave the original
   hidden as a fallback.
2. Sculpt or remesh. Keep it a closed solid.
3. Export just that part as binary STL.
4. Verify before trusting it:
   - `python desktop/convert/printable/check_parts.py <dir>` — 0 open edges
   - a real slice (ask me; it needs the Anycubic env var)
   - front render to confirm the eyes are visible and the decals still land

## Where things are

| what | path |
|---|---|
| current build | `assets/print/v35/` |
| export a new tag to | `assets/print/v36/` or later — never edit a tag in place |
| references | `assets/print/ref/kotobukiya/` |
| decal sheet (1:1) | `assets/print/face_1to1_600dpi.pdf` |
| full test history | `desktop/convert/printable/BUILD.md` |
| measured traps | `desktop/convert/printable/SKILL.md` |

## What I would work on first

1. **Hair** — the fringe reads as four triangular teeth, the twin-tail as a wire,
   and the back mass as a sail. It is the largest visual mass on the figure.
2. **Hands** — open claws in the current pose.
3. **Backdrop silhouette** — currently a plain pink sail; the reference is a
   flame/bear outline panel.

The head is as good as this source geometry goes: further gains need a sculpt,
which is exactly what you would be doing here.
