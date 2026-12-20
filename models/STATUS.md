# De Vigilantie – 3D model: status

Last update: 2026-12-20. Round 2 was stopped part-way on request. Everything in this folder is
the **v2** state, built by `build_vigilantie.py` in Blender 5.3.1 through the Blender MCP.

## Files

| File | What it is |
| --- | --- |
| `build_vigilantie.py` | Builds the whole scene from scratch (about 2 s). Source of truth. |
| `vigilantie.blend` | The scene built by the script (0.6 MB, wood texture packed in). |
| `vigilantie.glb` | Export for the browser: 1.84 MB, 119 nodes, 36 meshes, 24 materials, 1 shared JPEG texture (172 KB). No baked AO yet. |
| `vigilantie-preview.png` | 2000×667 EEVEE render from the same angle as `img/vigilantie.jpg`. |

Rebuild in Blender (Scripting tab or the MCP):

```python
p = r'...\models\build_vigilantie.py'
G = {'__name__': '__main__', '__file__': p, 'DO_EXPORT': False}
exec(open(p, encoding='utf-8').read(), G)
G['render_preview'](r'...\models\vigilantie-preview.png')
G['export_glb'](r'...\models\vigilantie.glb')
```

`DO_EXPORT: True` also runs `bake_ao()` before the export. That function is **not tested yet**
(see below), so this round the preview and the glb were made without it.

## Round 2: what is done

1. **Hull shape** – new parametric hull: sheer line rises toward bow and stern, rounded and
   overhanging stern counter, bow that curves up from the keel into the stem, round bilge with
   deadrise (the bottom is no longer flat). Keel, stem and sternpost follow the hull outline as one
   piece. The hull colour bands (light / tween deck / hold) line up with the decks.
2. **Look**
   - Procedural wood texture (planks, grain, seams, knots), made with numpy in the script. One
     tileable 1024² JPEG is shared by hull, decks, walls, beams, keel, barrels and stand; each
     material tints it. Checked in the glb: the tint is exported as `baseColorFactor`, so the
     browser shows the same colours.
   - Warm museum lights (three area lights, warm white) and EEVEE with soft shadows.
   - Separate, darker wood materials for the tween deck and the hold (decks and hull inside).
   - glb is 1.84 MB, under the 5 MB target.
3. **Figurehead** – the ball lion is replaced by a calm, seated, carved lion (smooth body, lobed
   mane, tail) on a small pedestal on the head of the bow.
4. **Figures** – all people use one material (`Figuur_Hout`, light carved wood); no colour
   difference between crew and slaafgemaakten. The difference is only pose and place: crew stand
   with hands behind the back on the decks; the tot slaaf gemaakte mensen lie in clear rows on the
   two platforms of the tween deck (two per bay, head toward the hull side), not in a pile.

## Round 2: what is left

- **Compare-and-fix rounds with the photo: 0 of the planned 2–3 done.** The v2 build was only
  checked as a whole (it builds without errors and renders); no detail tuning yet.
- **Lighting is still too bright and flat.** The tween deck and hold do not yet read as darker
  and deeper than the decks above, although the darker materials are there. Needs lower light
  inside the hull and/or stronger contact shadows.
- **AO bake for the glb** – `bake_ao()` (Cycles AO into a vertex colour `AO`, exported as
  `COLOR_0`) is written but never run. Test it, then check that the glb viewer uses `COLOR_0`
  and that the size stays under 5 MB.
- **Figurehead** – not checked up close. From the photo angle it still reads as a red-and-gold
  blob; the shape and maybe the colours (painted vs. plain carved wood) need a review.
- **Lying rows in the tween deck** are hard to see from the photo angle: small, partly behind
  the posts, and washed out by the light. Check the spacing and visibility after the lighting fix.
- **Group in the waist** (standing and sitting figures on the upper deck between the masts) has
  not been reviewed against the photo for this round.
- **Bow details** – the head (galjoen) bracket under the figurehead still looks boxy, and the
  step in the sheer line at the end of the quarterdeck is abrupt.
- **Final report** of what still differs from `img/vigilantie.jpg` (after the rounds above).
