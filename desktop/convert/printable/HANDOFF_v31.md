# Handoff: v31 head from Claude Desktop (measured by OpenCode, not self-reported)

Session: Claude Desktop + mcp-for-blender, working in `assets/print/work/head_v2.blend`.
Stopped by the 5-hour usage limit mid-task, then account switching was required.

## What was produced

| file | what |
|---|---|
| `assets/print/work/head_v2.blend` | Claude's working file (25.6 MB), saved 15:42 |
| `assets/print/work/head_v2_3q.png` | its own 3/4 render |
| `assets/print/v31/head.stl` | exported head, 142,328 tris |
| `assets/print/head_v31_front.png` | OpenCode's orthographic front render |
| `assets/print/face_decals_v31.png` | that render with the real 1:1 decals composited |

`head_v2` is a duplicate of the v30 head (71,362 verts). Bounding box **39.49 x 29.57 x 38.18 mm**,
i.e. unchanged within 0.01 mm, so **the existing hair cap still seats**.

## What Claude reported doing

- Blockout by bounded displacement: chin -15.5 mm, mouth dip -0.6 mm, nose 1.4 mm proud, brow +0.8 mm.
- First attempt **tore the mesh** (normal-based weighting stretched edges to 2.5 mm); it restored
  from `head` and redid it with position-only weights.
- The source mouth area (a 2-4 mm dent with a raised rim) forced it to "project that skin onto a
  smooth plane".
- It knew the collapse left **~426 flipped triangles** and planned to fix them in the smoothing pass.

## What the measurements say (independent)

| check | result |
|---|---|
| `check_parts.py` | 142,328 tris, **11.5 cm3**, 0 open edges, **50 non-manifold** (valence 4/6/8/10/16, and 13 edges at valence 36) |
| slice, 0.10 mm layers | **OK** - 56m 19s, 5.36 g, 381 layers |
| decal alignment | eyes land inside the lens outlines at x +-6.26, z 182.85 |

So it **is printable, and the decal placement still works**. That is the good news.

## Why it is still a regression

`face_decals_v31.png` shows the face reading worse than v30:

- **the eye area is two deep sockets with raised rims** - the exact failure mode documented from
  v18 ("dropping the patches and carving printed a skull"). It was told not to create sockets.
- **the mouth is a protruding muzzle**, not a shallow line.
- the jaw/chin mass is heavy, and the neck junction is ragged at the cut.

**Correction (a later session checked vertex by vertex):** the thin strands at the
temples and the headband arc are present in the **v30 head as well**, so they are
the source model's temple ribbons/headband, not damage introduced here. An earlier
draft of this note claimed otherwise and was wrong.

That session also measured the actual shift: `head_v2` pushed the whole mid-face
forward 1-4 mm, with the nose ~3.5 mm proud, not the 1.4 mm reported by the session
that built it. Almost nothing outside the eye and mouth area changed.

v30's head was a smooth face with convex lens bulges; that is the correct *base* even though its
detail was blobby. v31 trades blobbiness for features in the wrong direction.

## Next step, one thing

**Revert the base to v30's head** (`assets/print/v30/head.stl`) and treat v31 as an experiment, not
a candidate. If Claude continues, the instruction must be explicit and negative:

> The eye area must stay a smooth CONVEX dome - never a socket, never a raised rim around the lens.
> The mouth must be a shallow line, no protruding lip mass. No strands or antennae anywhere.
> If a projection tears or collapses triangles, revert and use the Laplacian on skin vertices only
> (`smooth_face()` in `build_figure.py`, 6 iterations, factor 0.5, lens and mouth patches untouched).

## Resuming

1. Blender open on `assets/print/work/head_v2.blend` (or v30's scene for the revert), socket 9876.
2. Claude Desktop with the `blender` and `filesystem` MCP servers (config in
   `%LOCALAPPDATA%\Claude-Data\claude_pzs8sxrjxfjjc\claude_desktop_config.json`).
3. One line: "Read D:\AliceShimadaBot\desktop\convert\printable\CLAUDE_BRIEF.md and this handoff,
   then continue from head_v2.blend. Do not create eye sockets."

Operational notes: the bridge stalls if a Blender call runs long on the main thread - keep calls
under ~15 s, avoid viewport captures on the 150k-tri scene, and save before any heavy pass.

## Outcome (after v32)

A later session produced head_v3 = v30 head + a 1.39 mm Gaussian nose bump
(3,697 verts, 0 flipped triangles, longest edge 0.543 -> 0.578 mm, bbox
unchanged) and exported it as ssets/print/v32/head.stl.

Measurements: check_parts 142,328 tris, 11.2 cm3, 40 non-manifold; slice at
0.10 mm **OK** (56m 27s, 5.28 g, 381 layers).

**Verdict: the finer head is the wrong direction.** Comparing v26 (0.5 mm head),
v30 (0.3 mm + face smoothing) and v32 (v30 + nose) at one angle with the decals
composited (ssets/print/face_v26_vs_v32.png), the 0.3 mm head shows the
source's lens-patch rims and the nose bump becomes a hard mid-face ridge. v26
reads like skin; v32 reads like a prosthetic.

So: v26's head is the face base. Further head progress needs a real sculpt, not
another displacement pass.
