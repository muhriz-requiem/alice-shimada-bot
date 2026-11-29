---
name: printable-figure
description: Convert a rigged VRM/MMD character model into watertight 3D-print parts for FDM, including material pruning, scale/feature maths, remesh, part splitting and slicer validation. Use when asked to 3D print an avatar, turn a VRM into an STL, or make a garage-kit-style figurine.
---

# Printable figure from a VRM

Turns a game/anime character mesh into parts an FDM slicer will accept.
Nothing here is specific to one character; the material indices are.

## Environment

| Thing | Value |
|---|---|
| Blender | `D:\Apps\Blender-5.2.5\blender.exe` (portable, no install) |
| VRM addon | `bl_ext.blender_org.vrm`, from `extensions.blender.org` |
| Slicer | Anycubic Slicer Next 2.0.0.7, `C:\Users\<user>\AnycubicSlicerNext\AnycubicSlicerNext.exe` |

Two Blender 5.x traps that cost an hour if unknown:

1. Extensions will not download until online access is enabled:
   `bpy.context.preferences.system.use_online_access = True` then
   `bpy.ops.wm.save_userpref()`.
2. `--factory-startup` **drops extensions**, so `import_scene.vrm` is missing.
   Enable the addon by module name inside the script instead.

## Hard rules

- **Work in millimetres as Blender units.** A slicer reads STL as 1 unit = 1 mm.
  Exporting a 0.21 m object produces a 0.2 mm print. This is the classic failure.
- **Voxel size must be below nozzle resolution**, i.e. ≤ 0.4 mm. At 0.35 mm on a
  210 mm figure the remesh costs no visible detail. "Remesh looks blobby" only
  applies at 1 mm+.
- **Remesh is what makes the model printable.** Anime models are clouds of
  thousands of overlapping surface shells (Alice: 7,631 of them, confirmed by
  Euler: V − E + F). Solidify-per-shell is a trap; it multiplies coincident
  walls.
- **Close every boundary loop before remeshing.** Voxel remesh fills interiors
  only for closed input. On open edges — skirt hems, hair cards, the neck join —
  it extrudes a voxel-thin wall instead of a solid, and you get a hollow shell
  that looks correct in a render but measures 2 cm³ where 20 cm³ is expected.
  `mesh.fill_holes(sides=0)` + `normals_make_consistent` first. Always log
  `Mesh.calc_volume()`; a suspiciously small volume is the tell.
- **Cap cuts with a boolean intersect against a box, not bisect+hole-fill.**
  `bisect_plane` + `holes_fill` leaves 4-face edges. A boolean leaves sub-voxel
  cracks, so re-voxel the finished part — that is the only step that reliably
  yields zero open edges.
- **Polygons ≠ triangles.** Voxel remesh emits quads, so an STL will have ~2×
  the object's polygon count. Do not read that as duplicated geometry.

## Pipeline

```powershell
python desktop/convert/printable/check_parts.py assets/print/parts   # before/after
& 'D:\Apps\Blender-5.2.5\blender.exe' -b --python `
    desktop/convert/printable/build_figure.py -- `
    --vrm "assets/models/Alice VRM/Alice_original.vrm" `
    --out assets/print/parts --height 210 --voxel 0.35
```

Steps inside `build_figure.py`: import → drop decal/interior materials →
scale to target height → voxel remesh → decimate → boolean-split → seal-remesh
→ STL.

## Material pruning

Drop anything that is a decal, a 2-D shading overlay, or hidden interior:
alpha-blended face parts (eyes, brows, mouth, blush, liner), bust shading
overlays, nipple/`kupa` decal layers, and underwear under opaque clothing.
Keep the face *shell*, the body skin, hair, blouse, skirt, stockings, shoes.

Overlays are what caused the strap z-fight on the rendered model; on a print
they would produce coplanar surfaces and wasted remesh noise.

## Scale and feature maths

```
scale = target_height_mm / model_height
model 3 mm feature -> 0.46 mm at 210 mm  (borderline for a 0.4 nozzle)
model 1.5 mm ruffle -> 0.23 mm          (will not print; thicken in model space)
```

Always state the physical feature size, not the model-space size, when judging
whether something will print.

## Validation

`check_parts.py` welds vertices, histograms every edge (every edge must appear
exactly twice), and reports enclosed volume, surface area and an FDM mass
estimate (1.2 mm walls + 15 % gyroid). Non-zero open or >2 edges = do not slice.

## Slicing

Point the slicer MCP at the moved exe:
`ANYCUBIC_SLICER_EXE=C:\Users\<user>\AnycubicSlicerNext\AnycubicSlicerNext.exe`
(the 2.0.0.7 install left `C:\Program Files`).

## Modifier traps (each cost a full rebuild to find)

| Trap | Symptom | Fix |
|---|---|---|
| `Solidify` + `vertex_group` | **every** face duplicated; weight-0 verts become a coincident second surface (doubled face counts, shattered hair, coplanar z-fight) | split the faces into their own object by bmesh, solidify that whole object, join back |
| `mesh.separate(type='SELECTED')` after setting `polygon.select` | grabs the **entire mesh** (polygon flags don't flush to vertices) | do the split with bmesh vertex maps instead |
| Stripping modifiers before posing | `no armature modifier; pose left unbaked` — build looks unposed and nothing errors | clear shape keys early, but keep the armature until the pose is applied |
| Shape keys at armature-apply time | `Modifier cannot be applied to a mesh with shape keys` | `shape_key_clear()` before `modifier_apply` |
| **Hair/eyelash cards carry their shape in the ALPHA channel** | solidifying the cards makes the transparent parts solid, so bangs become a curtain over the face and the figure loses its eyes | sample the base-colour texture alpha per hair face and delete faces below ~0.45 **before** solidify, so the texture outline becomes real geometry |
| **Local space is rotated relative to world** | body edits before `prepare()` used `y < -9 mm` for "front" when front is `+Y` there; the bust flatten silently clamped the **back** instead, and looked plausible | derive the front sign empirically (eye decals vs mesh centroid) and pass it into every body edit; never assume the sign |
| Front-axis assumption | flattening catches the hands once the arms fold in front | do body-shape edits in the **rest pose**, before posing |
| **Scaling the mesh before applying the armature** | armature deforms in bone space; mesh is 152× but bones are native, so a 0.3-unit offset becomes 45 mm (210 mm figure → 313 mm wide, z −43.7). Both builds looked valid. | pose and body-shape edits in **native units**, scale **last**; add a dimension sanity check after remesh |
| Applying a modifier below the armature in the stack | bakes the current pose into the base mesh, so a later armature apply double-deforms | prefer bmesh for geometric edits; never stack a modifier under a live armature |

Always confirm the front axis instead of assuming: compare the eye decal material's
mean depth to the head centre. Here eyes sit at y = -13.7, so front is -Y.

## Geometry traps (each cost a full rebuild to find)

| Trap | What happened | Rule |
|---|---|---|
| front axis | assumed +Y, built the backdrop in front of her face | **the figure faces −Y** — render from ±Y and look before placing anything |
| spline outlines | Catmull-Rom through 32 points self-intersects 36× at the notches; the concave 300-gon cap then fails to tessellate (615 open edges) | build silhouettes from **prism unions**, not one spline; single n-gon caps, never `tessellate_polygon` |
| tangent booleans | a tube centred exactly on a face is **silently dropped** by EXACT (775 polys instead of ~5000); sinking it 0.2 mm gave a 400-edge mess | tools must **intersect** the target, never touch it |
| 2D inset | the miter normal pointed *outward* at sharp tips; the inset loop went to z = −2.3 | verify an inset by **area shrinking**, not by assuming the normal sign |
| face patches | dropping the eye/mouth decal materials left **holes**, capped flat, then carved → skull | the eye lens (9/10), mouth (3) and highlight (11) **plug openings**; keep them |
| socket carve | 0.9 mm carve under a 0.5 mm voxel is a crater | with film decals there is **no socket**; depth 0 |
| thin plate orientation | a 144 × 3 mm panel upright = 541 layers of 3 mm wall | export a `_flat` print copy; keep the assembly copy in the shared frame |
| multi-extruder time | `time_normal` parses as "44s" for 4 filaments | use per-extruder `filament_g` for cost; ignore the time string |
| solidify even-offset on a jagged rim | the miter divides by cos(normal angle); cap-rim corners spiked vertices to x = −140 (183 mm "hair") | thickening an open patch: **plain normal offset**, never `use_even_offset`; the voxel union cleans the rim |
| proud features buried in a shell | headband at skull+0.4 and bangs at surface−1 sat **inside** the 2 mm cap shell and vanished | place proud features relative to the shell **outer** surface; log each solid's bbox before unioning |
| cap rim reads as a brim | a horizontal face-window rim + buried bangs showed a shelf and 4 mm tips | curved hairline (z = f(x)) + bangs proud of the shell and overlapping at the hairline |
| overlay quad ≠ ink | brow quad measures 9.19 mm but its ink is 6.34 mm; the mouth "patch" is a 20.5 mm plug and its texture an opaque atlas | size decals from the **ink pixel box mapped through the UV span**; draw ink the model does not have |

## Judging the result (do this, don't infer from numbers)

Numbers lie in both directions: a mesh can be watertight, closed and still be a
hollow husk, and it can have 194 non-manifold edges and print perfectly.
Three checks, cheapest first:

1. **Blender Workbench render, offscreen.** `render_parts.py` produces
   front/right/back/iso + per-part iso + half-sections in **~22 s for 10
   images**. Use this instead of a GUI screenshot (fragile: window focus, DPI,
   timing) and instead of a numpy rasteriser (**194 s** for one sheet, flat
   grey, no cavity). Workbench needs no lights, GPU or Cycles.
2. **Half-section render.** Boolean away the half facing the camera and render
   the cut face. This is the only cheap way to prove *solid* rather than
   *shell* — the volume number is a claim, the section is evidence.
3. **Slicer layer preview.** The only check for manufacturability. A render
   cannot tell you whether a 0.45 mm ruffle survives a 0.4 mm nozzle.

```powershell
& 'D:\Apps\Blender-5.2.5\blender.exe' -b --python `
  desktop/convert/printable/render_parts.py -- `
  --dir assets/print/parts --out assets/print/renders
```

What the renders caught that the numbers did not: a hollow head (2 cm³ for
41 cm²), a cut plane that sliced through the T-posed arms, and a skirt hem
voxelising into a frayed comb.

## Things that still need doing by hand

- Posing the rig before remesh (apply the armature modifier, then clear it).
- Sculpting eye sockets/lids for a waterslide-decal face.
- Thickening sub-1 mm accessories (ruffles, straps, lace).
- New props (bear, base, backdrop) which do not exist in the source mesh.
