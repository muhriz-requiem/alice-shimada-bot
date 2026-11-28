# desktop/convert — reproducible VRM build

Ports the SFW model patch pipeline into the repo so the deployed avatar
(`assets/models/Alice VRM/Alice.vrm`) can be rebuilt from the untouched
source (`Alice_original.vrm`).

## Files

- `patch_vrm.py` — offline GLB patcher (skin weights, alpha blend, eye
  compositing). Parameterized via env vars (see below).
- `check_patched.py` — verification of the patched VRM
  (`MATE_VRM_CHECK`, default `Alice_patched.vrm`).
- `build_vrm.py` — entry point: runs patcher then checker.

## Usage

```bash
# defaults point at the existing inputs
python desktop/convert/build_vrm.py
```

Override inputs/outputs via env vars:

```bash
set MATE_VRM_SRC=D:\AliceShimadaBot\assets\models\Alice VRM\Alice_original.vrm
set MATE_VRM_DST=D:\path\to\Alice_patched.vrm
set MATE_VRM_IMGS=D:\path\to\imgs
python desktop/convert\patch_vrm.py
```

## Deploy

After a successful build + check, deploy to the engine with the bridge
(no engine restart needed):

```bash
python -c "from desktop.mate_bridge import MateBridge; \
b = MateBridge(port=8495); b.connect(); \
print(b.load(r'assets\models\Alice VRM\Alice.vrm'))"
```

## Weight split in the deployed Alice.vrm (2026-11-26, final)

The engine remaps helper-bone weights (arm twists, AH bust helpers, yure
chains) with its **own per-vertex logic at load time** — it renders the
torso, head and arms correctly with the model's native weights. Baking
those helpers onto humanoid bones (any variant of the patch) changed the
bust/blouse layer alignment: the lace overlay shifted onto the suspender
straps. The deployed file therefore uses a height split:

```
y >= 0.72 m (waist up) : NATIVE weights from Alice_original.vrm
y <  0.72 m (hips/legs): patched weights (hips<->thigh split, leg field)
```

`merge_weights.py` builds this deploy from three inputs (native-weights
file, patched file, current deploy for textures/eye composites) and is the
final build step. Because the upper body intentionally keeps native helper
weights, `check_patched.py`'s "non-humanoid ratio" is no longer a
deployment gate.

## Strap z-fight fix (2026-11-26, final visual fix)

The suspender/bodice layer (material 21, `arisu_cm3d2_01.png`) and the
blouse layer (material 20) share identical vertex positions — the
converter emitted separate vertices at exactly the same coordinates, so
the GPU z-fought between the black strap and the white blouse, producing
static white patches with black dots. `patch_strap_offset.py` pushes every
strap-layer vertex (y > 0.84 m) outward along its normal by 1.5 mm
(min gap 0.00 mm -> 1.50 mm); median gap unchanged, so nothing else moves.
`merge_weights.py` runs before it in the build order.

## Shared-skin rule and helper-bone mapping (2026-11-26 arm-fix)

PMX2VRMConverter emits ONE shared skin: every primitive points at the same
POSITION/JOINTS_0/WEIGHTS_0 accessors. The historical per-material cloth
passes (copy-from-skin bands, the strap prim's `no_arm` strip) assume
per-prim vertex buffers — on a shared array each pass rewrites the whole
body and the last writer wins; the strap pass's arm-strip rule dumped every
arm-chain weight onto hips (this rig's humanoid has no `chest` bone), which
was the stretched-forearm defect. `patch_vrm.py` now detects the shared
accessor and runs the pass-0 pipeline only.

Helper bones (arm twists, AH breast helpers, yure chains, toe/foot D-bones)
are mapped **per bone, to their first humanoid ancestor**, never per vertex.
This is lossless for the engine: helper bones are not animated and inherit
their humanoid parent's world transform plus a static rest offset, so a
weight on a helper is equivalent to a weight on that ancestor. Per-bone
mapping keeps every co-located layer (sleeve vs bare arm, shirt vs strap)
on the same bone, so nothing shears apart when a joint bends. Only detached
rigs with no humanoid ancestor fall back to a bone-position nearest pick
with the torso/leg/shoulder zone rules.

## Notes

- `Alice_original.vrm` is an external input, stored next to the deploy
  (`assets/models/Alice VRM/`), not in git (`*.vrm` is ignored).
- The deployed `Alice.vrm` carries embedded eye-composite textures (the
  white-sclera fix) whose source PNGs were lost in the Nov 22 purge. A
  fresh `patch_vrm.py` run skips the composites when `imgs/` is missing,
  so the current deploy was produced by splicing the fixed weight
  accessors into the previous build (offsets match; see
  `check_patched.py` for validation). Restoring `imgs/` makes full
  rebuilds equivalent again.
- The patcher edits skin weights directly in the GLB; no Blender round-trip.

## Printable figure (separate pipeline)

`desktop/convert/printable/` turns the *same* source model into 3D-print
parts for the Kobra 4 — a different output, not part of the avatar deploy:

- `README.md` — target, material keep/drop list, scale maths, part split,
  print settings.
- `build_figure.py` — headless Blender: import VRM, drop the 13 decal and
  interior materials, scale to 210 mm, voxel remesh (this is what unifies
  the model's 7,631 disconnected shells), decimate, bisect into parts,
  export watertight STL.
- `check_parts.py` — pure-Python STL validator (manifold edges, volume).

Blender is a portable install at `D:\Apps\Blender-5.2.5` with the `vrm`
extension from `extensions.blender.org`. Output goes to `assets/print/`
(gitignored).

