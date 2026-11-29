# Research digest: what the evidence says about this build

Collected before handing the head/hair rework to another model. Each item is a
source plus the concrete change it implies for **this** project. Numbers here
are from the sources, not from our own builds; our own measurements live in
BUILD.md.

## 1. FDM has a hard detail floor near 0.5 mm — the face cannot be geometry

Multiple independent sources agree:

- practical detail floor **~0.5 mm** on a 0.4 mm nozzle; minimum wall ~0.8 mm
  (two passes); features under 0.5 mm "soften or disappear"
  ([3dprinting.com](https://3dprinting.com/fdm-vs-resin-3d-printing),
  [Dreaming3D](https://dreaming3d.net/blogs/news/why-resin-printers-see-what-fdm-printers-simply-cannot))
- resin reaches 14–25 µm pixels and 0.02–0.05 mm layers; "eyelids, the
  philtrum… measured in fractions of a millimetre" are resin territory
  ([Fins Studio](https://www.finsstudio.com/blog/resin-printers-detailed-miniatures-figurines))
- but at **75 mm and up, painted FDM is competitive with resin** for display
  figures ([PrintForgeIL](https://printforgeil.com/en/blogs/guides/fdm-vs-resin-miniatures))

Our own measurement agrees: at a 0.5 mm voxel a raised eyelid ridge saturates at
0.35 mm, and at 0.3 mm the source's patch seams appear. So:

**Decision (unchanged, now externally supported):** the face is carried by
**waterslide decals**, not geometry. The head needs correct *proportions*
(skull, jaw, brow, nose, lips as broad forms) — not eyelid-grade detail.

## 2. Print settings for the head should differ from the body

Sources recommend 0.1–0.12 mm layers for figurine detail and warn that 0.2 mm
"will look blocky" on faces; tree/organic supports and **orienting the face away
from supports** are the two biggest wins
([Printables figure guide](https://www.printables.com/model/1147449-cute-anime-style-chibi-girl-3d-model-for-3d-printi),
[Sovol](https://www.sovol3d.com/blogs/news/fdm-3d-printing-for-miniatures-how-to-preserve-small-details),
[MakerNote](https://3dstarter.com/en/howto/figure-printing-guide)).

**Change:** our slices so far are all 0.20 mm, which is fine for skirt/base but
wrong for the head. The head should be sliced at **0.08–0.12 mm** with the
**face pointing up/away** so supports land on the back of the skull (hidden by
hair), not on the cheeks. That is a slicer change, not a modelling change.

## 3. Hair: bundles, not strands — and thin tips are the failure mode

- "Hair, fur and surface texture are the least FDM-friendly features… **chunky
  hair masses, swept locks and bold, deep texture read far better than
  individual strands**" ([Sovol](https://www.sovol3d.com/blogs/news/fdm-3d-printing-for-miniatures-how-to-preserve-small-details))
- research on printable hair reconstructs **closed-manifold surfaces from
  strand bundles**, because individual strands "do not meet the physical
  reproduction constraint of a manifold surface"
  ([Disney Research](https://la.disneyresearch.com/wp-content/uploads/Project_StylizedHairCaptureSIGGRAPH14_paper1.pdf),
  [Chen et al. 2022](https://iccvm.org/2022/papers/s8-3.pdf))
- minimum free-end tip **0.6 mm**; long unsupported strands need more
  ([FacFox](https://facfox.com/docs/kb/guide-minimum-feature-thickness-for-small-3d-printed-figurines))

**Change:** our hem locks taper to 0.35–0.4 mm, i.e. below the fragile-tip
threshold. Tips must be **≥0.6 mm**, and locks should be **wider masses with few
grooves**, not many thin strands. This validates the clump approach and sets a
number we were violating.

## 4. Waterslide decals: gloss coat *first*, then setter/softener

The consistent procedure across modelling guides:

1. **Gloss clear coat the surface and let it cure** — without it decals do not
   adhere well and "silvering" (milky air under the film) appears
2. soak 5–30 s, slide onto the part, blot the water out from the centre
3. **decal setter** (Micro Set / Mr Mark Setter), then **softener**
   (Micro Sol / Mr Mark Softer) to pull the film into curvature
4. if it wrinkles, **do not touch it** — it flattens as it dries
5. seal with 2–3 **thin mist coats**; inkjet decals must be clear-coated
   *before* wetting or the ink runs
   ([Those Gundam Guys](https://thosegundamguys.org/working-with-water-slide-decals),
   [JonBius](https://jonbius.com/2018/07/20/basic-modeling-skills-applying-waterslide-decals/),
   [Bedlam](https://www.bedlamcreations.com/support/waterslide-decal-application-instructions))

**Change:** add a **gloss coat stage before decals** to the finish plan — this
was missing. It also means the head should be printed/painted smooth and glossy
where the eyes go, which is another reason the lens area must not be a rough
0.5 mm stair-step.

## 5. Scale: 1/7 of Alice is ~200–210 mm, so our size is right

Kotobukiya's Alice line is **1/7** (the 2017 dress figure, and the later
Wonderland Colour recolour, [Kotobukiya](https://www.kotobukiya.co.jp/en/product/detail/p4934054784912),
[OtakuStudy](https://www.otakustudy.com/figures/2020/03/girls-und-panzer-shimada-alice-1-7-wonderland-color-ver)).
At 1/7 a ~1.45 m character is ~207 mm.

**Change:** none to the 210 mm height — it is a faithful 1/7 and slightly
larger than a strict 1/7 of the 1.376 m model, which helps printability.

## Net effect on the plan

| item | before | after research |
|---|---|---|
| face detail | hope geometry helps | decals + broad correct forms only; stop chasing eyelid geometry |
| head slicing | 0.20 mm like everything | **0.08–0.12 mm**, face oriented away from supports |
| hair | many tapered locks | fewer, wider masses; **tips ≥0.6 mm** |
| finishing | decals on painted face | **gloss coat → decal setter → softener → thin mist seal** |
| height | 210 mm (assumed) | confirmed: 1/7 Kotobukiya is ~200–210 mm |
