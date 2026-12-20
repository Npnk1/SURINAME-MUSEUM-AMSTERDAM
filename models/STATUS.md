# De Vigilantie – 3D model: status

Rebuilt on 2026-12-20 with Blender 5.3.1 through Blender MCP. The default view matches the open side of the museum model. The carvings and their arrangement are illustrative. Their number does not represent the historical passenger count.

## Files

| File | What it is |
| --- | --- |
| `build_vigilantie.py` | Builds the whole scene from scratch (about 2 s). Source of truth. |
| `vigilantie.blend` | The scene built by the script (0.64 MB, wood texture packed in, modifiers still live, no AO). |
| `vigilantie.glb` | Export for the browser: 0.51 MB with Draco compression, 146 nodes, 37 meshes (figures, barrels and sacks are shared instances), 24 materials, 1 shared JPEG wood texture, baked AO as `COLOR_0` on 19 meshes. |
| `vigilantie-preview.png` | 2000×667 EEVEE render from the photo angle, on white. A 1200×400 WebP is saved for the loading screen. |

Rebuild in an empty Blender session with Draco enabled. The script clears the scene.

```python
p = r'...\models\build_vigilantie.py'
exec(open(p, encoding='utf-8').read(), {'__name__': '__main__', '__file__': p, 'DO_EXPORT': True})
```

With `DO_EXPORT: True` the script saves `vigilantie.blend`, renders the preview, bakes AO and writes the glb.
The AO bake applies the modifiers of the hull and decks, so the .blend is saved before it; rebuild with
`DO_EXPORT: False` afterwards if you want to keep working in a clean scene.
`compare_with_photo(path)` puts a render under the museum photo in one image, for the next compare rounds.

## Model details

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
   - AO baked into vertex colours for the browser (distance 0.9 m, values 0.45–1.0).
3. **Figurehead** – The red and gold seated lion has a carved profile with a closed mouth, a layered mane and bevelled edges.
4. **Figures** – Everyone is carved from the same light wood. Two shared reclining poses on two tiers show heads, shoulders, forearms, bent knees and feet in profile. There are 43 reclining figures, 13 people in the waist and 8 crew. The photo has a denser arrangement and painted figures.
5. **Anchors** – The ten empties in the Informatiepunten collection are children of the corresponding meshes. Their names match the hotspot IDs ignoring case. De reis and Verzet mark themes. Their positions do not establish where an event happened.

The flag and display stand are additions to the supplied reference. The tween deck retains 1.4 m of headroom. The hold, stern carving, ladders and gun ports are simplified. The original photograph is used only for comparison. The website's Foto option uses the existing annotated cutout.
