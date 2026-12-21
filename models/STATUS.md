# De Vigilantie · museum model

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
