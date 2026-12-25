# De Vigilantie · museum model

## State on 2026-12-25 (read this first; the sections below are from 23 December)

The script, `vigilantie-wip.blend`, the textures and `vigilantie.glb` belong together again (7.3 MB, light baked at 160 samples).

New since the last commit: gratings, bars and light dots of the main hatch, forecastle ladder and rail, lying people in the tween deck,
stern end of the tween deck, sacks 03 and 14, lit bow wall with its own lamp, light dots on the barrels, sharper wood grain.
Parts with their own lamp are baked separately (`APART` and `DEMPER` in `build_vigilantie.py`); otherwise that light is missing in the browser.

Checked: compared with the photo in the browser in 21 tiles, one bake before this one. This GLB loads in `schip.html` without console errors
(window 1024 px wide); the screenshot was taken during the fade from photo to model, so the final view on the page still has to be looked at.

Still to do:
1. Look at this GLB once more in the photo framing and from all sides (bulkhead at the end of the quarterdeck: were the light speckles removed?).
2. Check `schip.html` and `docent-schip.html` at 1280 px and 390 px, including the deck buttons, zoom, rotate and photo mode.
3. Optional: final bake with more samples: `bak_lichtkaart(4096, 320)`, `bak_hoekpunten(384, 1)`, `schrijf_glb(...)`.
4. `vigilantie-preview.png` and `.webp` still show the previous model: make them again (2000x800 and 1200x480).
5. `CREDITS.md` still says that no photo pixels are used. That is no longer true: the textures come from our own photo. Also credit MPFB / MakeHuman (CC0).
6. Rewrite the sections below.

Known differences from the photo: the "do not touch" sign is left out on purpose; the second view of the seated person left of the main mast and one
rail post are missing (seam in the panorama photo); the background of the tween deck is lighter; shirts have softer folds; the finest grain is softer;
some shadow edges at the stern cabin differ slightly.

## Work in progress on `model-opus` (23 December 2026)

This branch rebuilds the model to match the museum photograph. It is **not finished**. The website still shows the previous model: [vigilantie.glb](vigilantie.glb), both previews and `js/ship-model.js` are unchanged since `6206cbc`, and everything from "Built and verified" down describes that model.

State of the new scene: 118 objects, 710,108 triangles, all ten anchors present, saved in [vigilantie-wip.blend](vigilantie-wip.blend). [build_vigilantie.py](build_vigilantie.py) uses [foto_maten.py](foto_maten.py) (measurements and camera positions), [figuren.py](figuren.py) and [personen.py](personen.py) (figures and their poses) and the textures made by [make_textures.py](make_textures.py). The new builder does not export a GLB yet.

| Stage | State |
| --- | --- |
| 1. Materials | Done, committed |
| 2. Hull | Done, committed |
| 3. Hold | Done, committed; a few sizes and colours still differ |
| 4. Figures | Placed and posed; corrections below are open |
| 5. Details | Built; colours and shapes below are open |
| 6. Light | Lamps placed from the shadows measured in the photograph; brightness not balanced |
| Final rounds, export, page checks, push | Not started |

### The 15 biggest differences at the start, and where they stand

1. Perspective nearly orthographic: solved in the scene, the web viewer still has to follow.
2. One uniform pink wood: replaced by wood cut from the photograph.
3. Bow an angular block: rebuilt with three laminations.
4. Stern one block with laths: rebuilt from separate parts.
5. Barrels smooth and orange: rebuilt. The upright barrel still needs a closed dark red lid, and the bow barrels are too small.
6. Sacks like stone: rebuilt as rolled cloth. The one in the stern hold is still too short and too dark.
7. Main-deck figures stiff, white cloth: replaced, with pink cloth and children.
8. Tween-deck people too far back and too light: moved to the front edge. Skin and hair are still too light.
9. Quarterdeck flat with a high bulwark: now rises aft. Its edge is still too light.
10. Cabins flat: rebuilt. Shadow notches are missing, and a dark corner post and a raised block behind the bench should go.
11. Forecastle too narrow: rebuilt.
12. Capstan, wheel and windlass coarse: rebuilt. The capstan cap should be a flat disc with a low dome.
13. Guns a ball with a box: rebuilt. Barrels, plank and ports still have the wrong colours.
14. Posts and beam ends all alike: rebuilt.
15. Light flat: measured lamps are in. The balance is still wrong.

### Still open

- **Figures below deck:** skin about 20% darker, hair and boots much darker; hip cloth of lying people narrower and tight at the waist, bodies thicker; the rows at the back almost lost in the dark; heads missing behind the hatch bars and near the main mast; corrected poses for `rij_1`, `rij_5` to `rij_7`, `knieen_op`, `boeg_boven`, `boeg_onder`, `fokke_staand`, `man_paal` and `man_staand`.
- **Figures in general:** `vrouw_schot` leans too little, seated people have cloths that are too wide, and it is not checked whether feet pass through the hull. About 560,000 triangles must go down to 350,000 to 400,000.
- **Light:** the waist and the tween deck are too bright and orange, and the bow berths are fully lit where the photograph shows two narrow wedges. The foremast throws a straight shadow on the forecastle bulwark where the photograph shows a round arch. Only the bow was compared with the photograph after the last lamp change; the cabins, waist and middle of the tween deck were not.
- **Details:** rails too dark, mast collars too yellow and too much like rope, bowsprit foot too shiny and without its notch, lion too bulky, gun carriages and hatch cover too yellow.
- **Rotated views** have not been reviewed.
- **Viewer and export:** bake the light, export under 10 MB, adapt camera and light in `js/ship-model.js`, make new previews, check `schip.html` and `docent-schip.html` at 1280 px and 390 px.
- **[CREDITS.md](CREDITS.md)** still says that no photo pixels are used. That is no longer true for the new textures.

The current scene is [vigilantie-wip.blend](vigilantie-wip.blend). The original `vigilantie.blend` remains unchanged. The recovery checkpoint at `1a3989b` combined the existing builder and the surviving lion and cargo drafts. The most recent Blender autosave had contained only the startup objects.

## Built and verified

- [build_vigilantie.py](build_vigilantie.py) builds the scene with Blender 5.3.1 and MPFB 2.0.18. Asset sources and licences are recorded in [CREDITS.md](CREDITS.md).
- The section follows the project photograph. Changes include the curved stem and stern, mast rake and collars, painted lion, cabin partitions, hatch gratings, stairs, chains, gun ports, 88 barrels and 14 cloth bundles. The flag and base are retained.
- Ten shared adult MPFB poses have 2,317–3,449 triangles each. There are 60 reclining people on the tween deck, 18 seated or standing enslaved adults on the main deck and 11 crew. These are estimates for the model. The photograph cannot establish a historical count.
- [vigilantie.glb](vigilantie.glb) is 814,728 bytes with Draco, baked ambient occlusion, 46 meshes, 235 nodes and one shared image. The viewer batches repeated geometry. The ten named anchors are Vlag, Kajuit, Bovendek, Reis, AanDek, Verzet, Tussendek, Scheiding, Ruim and Schip.
- The [full preview](vigilantie-preview.png) measures 2,000 × 800. The [loading poster](vigilantie-preview.webp) measures 1,200 × 480. The extra vertical margin fits the display base.
- Both lesson pages passed local Chrome checks at 1,280 × 900 and 390 × 844. A full-motion run covered the overview, all ten hotspots, the three deck selections and the photograph on both pages. No console errors or warnings were recorded. Keyboard navigation, occlusion, reduced motion, scrolling, touch rotation, pinch, context loss and the no-WebGL fallback were also exercised.
- Chrome on a laptop RTX 5060 submitted over 60 frames per second in the measured camera flight, return and orbit. The 95th percentile frame interval was 3.7 ms. The model stopped rendering when idle. Phone testing used Chrome emulation on this GPU. Physical phone performance is unverified.

## Rebuilding and comparing

Open a disposable scene with MPFB enabled and Draco available. Running the builder clears the active scene. Keep `wood_table_diff_1k.jpg` beside the script. From the repository root, an export can be run with the following command using a Blender executable on the path.

```sh
blender --background --python-expr "import runpy; runpy.run_path('models/build_vigilantie.py', init_globals={'DO_EXPORT': True})"
```

The export saves the editable WIP before baking. Running the script with the default `DO_EXPORT=False` builds an editable scene without writing the export. For a comparison in Blender’s Python console, use the local reference at `img/vigilantie.jpg` or pass its location via `photo_path`.

```python
import runpy
scene = runpy.run_path(r"<absolute path to models/build_vigilantie.py>")
scene["compare_with_photo"](r"<absolute output path>.png", w=2000)
```

## Photo review and limits

Seven comparisons after the baseline covered camera and hull, fittings, poses, surface finish, the bow and stern profiles, keel continuity, and the final placement check. The last check tested each person against other people and 33 structural or fitting meshes, moving the test geometry up 0.001 units to exclude floor contact. It found no intersections in that set.

At the cut plane, 75 pixels correspond to one model unit. The camera is 27 units from that plane. Deck heights and apparent proportions follow the picture. The lesson text retains its historical measurements. The flag and stand are intentional additions to this particular reference view. The modern museum notice is omitted. Finer carving, painted details, some body poses and hidden construction remain approximate.
