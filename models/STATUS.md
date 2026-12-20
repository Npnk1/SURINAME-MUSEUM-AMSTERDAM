# De Vigilantie – 3D model: status

Last update: 2026-12-20, end of round 2 (three compare-and-fix rounds against `img/vigilantie.jpg`).
Everything in this folder is built by `build_vigilantie.py` in Blender 5.3.1 through the Blender MCP.

## Files

| File | What it is |
| --- | --- |
| `build_vigilantie.py` | Builds the whole scene from scratch (about 2 s). Source of truth. |
| `vigilantie.blend` | The scene built by the script (0.64 MB, wood texture packed in, modifiers still live, no AO). |
| `vigilantie.glb` | Export for the browser: 2.28 MB, 137 nodes, 36 meshes (figures, barrels and sacks are shared instances), 24 materials, 1 shared JPEG wood texture, baked AO as `COLOR_0` on 19 meshes. |
| `vigilantie-preview.png` | 2000×667 EEVEE render from the photo angle, on white. |

Rebuild in Blender (Scripting tab or the MCP):

```python
p = r'...\models\build_vigilantie.py'
exec(open(p, encoding='utf-8').read(), {'__name__': '__main__', '__file__': p, 'DO_EXPORT': True})
```

With `DO_EXPORT: True` the script saves `vigilantie.blend`, renders the preview, bakes AO and writes the glb.
The AO bake applies the modifiers of the hull and decks, so the .blend is saved before it; rebuild with
`DO_EXPORT: False` afterwards if you want to keep working in a clean scene.
`compare_with_photo(path)` puts a render under the museum photo in one image, for the next compare rounds.

## Round 2: done

1. **Hull shape**
   - Bow: a round quarter-circle from the keel up into the stem (radius about 2.2 m, measured on the
     photo), with the stem raking a little forward above it.
   - Stern: a straight raked sternpost that turns slightly round at the top, like the photo; rounded in plan.
   - Sheer: rises toward the stern (high taffrail, raised bulwark along the quarterdeck) and a little
     toward the bow. Round bilge with deadrise, so the bottom is not flat.
   - Decks, sheer and mast heights lowered to the photo's proportions. The tween deck keeps its
     real 1.4 m free height (Z: hold 0.35, tween deck 1.85, main deck 3.35, forecastle 4.75, quarterdeck 5.0).
   - Bowsprit and masts placed from the photo (main mast −1.56, foremast 6.9, bowsprit 40° up).
2. **Look**
   - Procedural wood texture (planks, grain, seams, knots): one tileable 1024² JPEG shared by hull, decks,
     walls, beams, keel, barrels and stand, tinted per material (exported as `baseColorFactor`).
   - Warmer amber/honey colours like the museum model; glossier, darker barrels and masts.
   - Lighting: two warm, steep key lights so each deck shades the level under it (the tween deck and
     hold get darker toward the back), a weak fill, and a narrow low light at tween-deck height so the
     figures stay readable. EEVEE raytracing / fast GI give soft shadows and AO in the render.
   - AO baked into vertex colours for the browser (distance 0.9 m, values 0.45–1.0). glb 2.28 MB.
3. **Figurehead** – the ball lion is gone. A calm, seated, carved lion (heavy hindquarters, front legs
   straight down, head forward, red with a gold mane) sits on a slim knee against the stem, under the
   bowsprit, leaning with the stem.
4. **Figures** – everyone uses one material (`Figuur_Hout`, light carved wood). The difference is only
   pose and place: crew stand upright with hands behind the back on the quarterdeck and forecastle;
   the tot slaaf gemaakte mensen stand and sit crowded in the waist and lie in the tween deck.
   Tween deck: two clear rows, heads toward the hull: two per bay between the posts on the lower level,
   one continuous row (0.45 m apart) on the shelf; where the hull gets too narrow toward bow and stern
   the row continues lengthwise along the hull side. 56 slaafgemaakten and 8 crew in total.

## Still different from the photo / left to do

- **Figures are deliberately unpainted.** In the museum model the crew wear white and green and the
  enslaved people are painted dark with white cloths; here everyone is the same light wood (as asked).
- **Fewer people.** The photo's tween deck holds more people, packed tighter and in mixed directions;
  ours has 43 lying figures in regular rows and 13 in the waist (the photo has about 16 there).
- **Tween deck is taller** than on the museum model (1.4 m real height vs about 1.2 m on the model),
  so the main deck and everything above sit about 0.3 m higher relative to the keel.
- **Figurehead** is a simplified seated lion; the museum lion is a painted, rampant lion that reaches up
  to the bowsprit. Ours stands a bit further forward and leaves a gap under the bowsprit, and its knee
  bracket is more visible.
- **Hold** has fewer and smaller barrels (35, two layers) than the tightly packed hold in the photo.
- **Smaller details** that are simplified or missing: stern transom carving, gun-port lids, the ladder
  shapes, the warning sign (left out on purpose).
- **Added on purpose** (not in the photo): Dutch flag on the stern and the dark wooden stand.
- **Not checked in a browser.** The glb (with AO in `COLOR_0`) was only checked in Blender; the site does
  not load it yet. If the AO looks too dark in the viewer, rebake with a higher `lift` in `bake_ao()`.
