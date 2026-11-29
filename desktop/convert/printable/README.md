# Alice 1/7 printable figure — build plan

Target: the Kotobukiya 1/7 Alice Shimada (Girls und Panzer der Film, 2017),
listed at **210 mm** overall. Personal-use print, not for redistribution of the
sculpt. The VRM we own declares `licenseName: CC0` / `allowedUserName: Everyone`
in its own metadata, so deriving a figure from it is clean.

## What the source already gives us

Measured on `Alice_original.vrm`:

| | |
|---|---|
| height | 1.376 m (model units) |
| triangles | 41,084 |
| vertices | 32,127 |
| material groups | 23 |
| disconnected shells | **7,631** (Euler check: 32127 − 65670 + 41084 = 7,541) |
| open boundary edges | 8,088 (12.3 %) |
| non-manifold edges (>2 faces) | 0 |
| single-sided materials | 23 / 23 |

The 7,631 shells are hair cards, frill quads, decal patches and degenerate
scraps. This matters more than any other number: **the model is not a body with
clothes on it, it is a cloud of surfaces that happen to overlap.** There is no
"select the skirt" — there is only "select 900 fragments".

## The outfit is already correct

The VRM is the same character in the same costume as the reference sculpt:

| Reference | Source material | Verdict |
|---|---|---|
| white blouse + peter-pan collar | 20 `arisu_cm3d2_02` | reuse |
| black bow tie | 20 | reuse |
| suspenders + buckles | 21 `arisu_cm3d2_01` | reuse (+1.5 mm strap offset already applied) |
| tiered black skirt | 21 | reuse, 2 tiers vs 3 in the reference |
| B/W striped thigh-highs | 16,17 `arisu_cm3d2_03` | reuse |
| black mary-janes | 22 `Dress_cmo_001_z4_shoe` | reuse |
| blonde hair, headband | 7,8 | reuse geometry, rebuild as solid |
| face | 4/13 (shell) + 3,9,10,11 (patches) | keep shell AND patches (they plug openings); 12 brows decal |

## Material keep/drop for a solid print

Drop, with reason:

| Material | What it is | Why it goes |
|---|---|---|
| 1, 2 | bust alpha overlays | 2-D decals, exactly the coplanar class of bug we fixed on the straps |
| 3, 9, 10, 11 | eye L/R, skin highlight, mouth | **KEPT in v19** - they plug openings in the face skin; dropping them printed a skull |
| 12 | eyebrows | flat overlay; painted/decal |
| 6 | `nip_02` | decal |
| 14, 15 | `kupa2`, `kupa2_1` | surface decal layer |
| 18, 19 | pants, bra | interior geometry nobody will see; only adds remesh noise |

Keep: **0** body skin, **4** face shell, **13** head skin, **5** dress trim,
**7/8** hair, **16/17** stockings, **20** blouse, **21** pinafore, **22** shoes.

Do **not** drop 13 (`Face008_SkinAlpha`). Despite the name it is head skin, not
a liner overlay: dropping it leaves only the front face patch and the printed
head is a hollow mask (41 cm² of surface around 2 cm³ of volume).

## Solidification route

Per-shell Solidify is not viable at 7,631 shells: it produces thousands of
coincident inner walls, which is the strap z-fight at scale. Instead:

1. Drop the materials above.
2. Join everything into one object.
3. **Voxel remesh at 0.35 mm**, then Decimate to ~600 k tris.
   At the print scale below, 0.35 mm voxels are *finer than a 0.4 mm nozzle can
   resolve*, so the remesh costs no visible detail — the "remesh looks blobby"
   advice applies to 1 mm+ voxels, not this.
4. Smooth (Corrective Smooth) on the face only, 2 iterations.
5. **No socket (v19).** Keep the eye-lens and mouth patches so the face closes
   with its own curvature; the waterslide film sits on the lens bulge. A carve
   under the 0.5 mm voxel is a crater, not a seat.
6. Bisect into parts (below). Blender `bmesh.ops.bisect_plane` + fill.

Hair: remeshing cards does **not** work (see BUILD.md, 7 forms fail to slice).
Build solid clumps instead.

## Voxel size: 0.50 mm, on evidence

Measured with `check_printability.py` (ray-cast wall thickness) and
`check_parts.py`, same code and cut plane:

| | 0.35 mm | 0.50 mm |
|---|---|---|
| torso non-manifold edges | 192 | 34 |
| head non-manifold edges | 17 | 9 |
| legs | 8 | 0 (watertight) |
| torso polygons | 937 k | 335 k |
| torso surface area | 331 cm² | 259 cm² |
| **torso median thickness** | **0.28 mm** | **2.27 mm** |
| torso surface < 0.45 mm | 53.6 % | 26.3 % |

Same 99 cm³ of volume. The extra 72 cm² of surface at 0.35 is fringe noise, and
a 0.28 mm median wall is thinner than one extrusion line. 0.50 mm is the
default.

## The skirt is rebuilt, not remeshed

Even at 0.50 mm the source frill voxelises into a frayed hem with detached
fragments: the layers are thin and closer together than any printable voxel, so
no voxel size turns them into a solid. Median wall thickness was 0.28 mm at
0.35 mm and 26 % of the torso surface was still under 0.45 mm at 0.50.

So the skirt is deleted from the mesh (material 21 below z = 120 mm; above that
is the bodice and suspenders, left untouched) and generated as **three
overlapping conical tiers with a sinusoidal hem**, 1.5 mm wall, exported as its
own part. It is not remeshed, so the ruffle survives.

## Scale

Kotobukiya lists 210 mm. Our model is 1.376 m, so the printable factor is

```
210 / 1376 = 0.1526  (≈ 1:6.55)
```

At that scale: 1 mm of model = 0.153 mm of print. A 3 mm strap → 0.46 mm
(borderline but printable); the 1.5 mm lace ruffle → 0.23 mm (**gone** — must be
thickened to ≥ 3 mm in model space before remeshing).

## Balance: the figure needs its base

Measured on the posed parts:

```
contact patch (lowest 1.5 mm)  x -12.3..-5.8  y -6.8..0.6   centre (-9.1, -2.9)
combined COM                   (1.0, 0.4, 112.4)
```

The COM sits **~7 mm outside the planted foot** in +X, so the bare figure tips to
her left. This is exactly why the Kotobukiya original ships with a stand. Glued
to a base it is stable, because the assembly is judged by its combined COM:

```
base disc Ø90 mm, 4 mm thick, ~27 g at z = 2
combined xy = (111 x 1.0 + 27 x 0) / 138 = 0.8 mm   -> inside a 45 mm radius
```

So: base disc Ø90–100 mm, 4 mm thick, foot glued at (-9, -3). No support post is
needed. The reference's rear backdrop also helps by adding mass behind.

## Part split

Cut planes are measured on the **imported** mesh, in print-space Z, because the
VRM importer re-poses the rig: arms come out horizontal at z 151–166 mm and the
neck is a pinch at z 167–172 mm. Raw-glTF landmarks do not apply.

| # | Part | Z range (mm) | Notes |
|---|---|---|---|
| 1 | head + hair | 167.9 – 206.7 | 0.12 mm layers; ~23 cm³ |
| 2 | torso + arms (no skirt) | 54.5 – 167.9 | 164 mm wide at the arms |
| 3 | legs + shoes | -3.3 – 54.5 | 0.16 mm layers |
| 4 | skirt (rebuilt) | 60 – 132 | 3 solid tiers, 1.5 mm wall, printed **black**, no supports |
| 5 | teddy bear | new mesh | separate print |
| 6 | base disc | new mesh | green grass oval |
| 7 | backdrop | new mesh | flat 2 mm pink bear-flame panel |

Everything glues except the backdrop, which slots into the base. The skirt is a
separate part because it prints cleanly as its own shell and is a different
colour — exactly how a garage kit does it.

## Colour (print + paint)

- Figure: **light-grey PLA** — best base for filler primer + acrylic.
- Skirt, shoes, bow tie: black PLA, printed separately, no paint needed.
- Hair: light grey, painted blonde afterwards (blonde PLA is too saturated to
  shade).
- **Stockings: print as their own parts and swap filament by Z.** The stripes
  are horizontal, so 8 bands = 8 swaps, perfectly crisp, no masking and no
  airbrush. This is the one place a single-extruder Kobra 4 beats a painted
  finish.
- Face: primer → skin base coat → waterslide eye decals → matte clear.

## Printer settings (Kobra 4, 0.4 nozzle, 260×260×260)

| Setting | Figure | Backdrop/base |
|---|---|---|
| layer | 0.16 mm (head 0.12) | 0.20 mm |
| walls | 3 | 2 |
| infill | 15 % gyroid | 15 % |
| supports | tree, touching buildplate only | none |
| outer wall speed | 60–80 mm/s | 120 mm/s |

Bed-slinger caveat: a 210 mm tall thin part will wobble. Print the torso
standing but slow the outer wall; everything else is short enough not to care.

## Remaining new geometry (not in the VRM)

1. **Teddy bear** — body, head, 4 limbs, ear, bandage wraps, button eye.
2. ~~Base disc~~ — done, `make_props.py`: 149.8 × 143.2 × 4.0 mm rounded
   rectangle with an edge ripple, fitted toe socket, backdrop slot.
3. ~~Backdrop~~ — done: 144 × 108.2 × 3.0 mm flame panel (three bowed tongues),
   sliced at 16.6 g. Line art is decal/paint work, not geometry.
4. **Bear-head relief** on the base front.
5. Pose change A-pose → airborne skip (skirt + hair re-shaped around it).

**The figure faces −Y.** Verified by rendering the head from both sides; the
build log's native-space "front sign" is misleading. "Behind her" is +Y, which
is where the backdrop had to go.

## Next steps

- [ ] Blender 5.2 LTS + VRM addon installed (portable, `D:\Apps\Blender-5.2.5`)
- [ ] `build_figure.py` headless: import → prune → remesh → decimate → split → STL
- [ ] Verify each part with 3D-Print Toolbox (manifold, thin, self-intersect)
- [ ] Slice via `anycubic-slicer-mcp` with `ANYCUBIC_SLICER_EXE` pointed at
      `C:\Users\muhri\AnycubicSlicerNext\AnycubicSlicerNext.exe`
- [ ] Pose pass, then re-split
- [ ] Model bear + base + backdrop
