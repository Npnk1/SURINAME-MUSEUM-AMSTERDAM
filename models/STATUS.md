# De Vigilantie · museum model

State on 26 December 2026: finished on branch `model-opus`. The website shows the model from [vigilantie.glb](vigilantie.glb) (7.2 MB). It was rebuilt from our own photograph of the museum model, seen from the angle of that photograph, and it can be turned around.

## Files

| File | What it is |
| --- | --- |
| [build_vigilantie.py](build_vigilantie.py) | Builds everything in Blender, bakes the light and writes the GLB |
| [foto_maten.py](foto_maten.py) | Measurements traced from the photograph, and the camera positions. No Blender needed |
| [figuren.py](figuren.py) | Makes the figures: body, pose, clothing, hair, simplification |
| [personen.py](personen.py) | Who stands, sits or lies where, traced per figure, plus painted light on some figures (`LICHT`) |
| [kleuren.json](kleuren.json) | Wood colour per part, measured by laying the render next to the photograph |
| [lichtstippen.json](lichtstippen.json) | Specks of light that fall through the gratings, traced from the photograph |
| [make_textures.py](make_textures.py) and [textures/](textures) | Four textures cut from the photograph, and the script that makes them |
| [vigilantie-wip.blend](vigilantie-wip.blend) | The scene as Blender file, before the light is baked. It looks for its images in `textures/` next to it |
| [vigilantie.glb](vigilantie.glb) | What the website loads |
| [vigilantie-preview.png](vigilantie-preview.png), [vigilantie-preview.webp](vigilantie-preview.webp) | Preview (2000 × 800) and loading image of the website (1200 × 480) |
| [CREDITS.md](CREDITS.md) | Sources and licences |
| `vigilantie.blend`, `wood_table_diff_1k.jpg` | Belong to the previous version, no longer used |

The viewer is `js/ship-model.js`. Its camera and light were rewritten for this model. The pages themselves were not changed.

## What is in it

- 115 meshes, 732,929 triangles, 20 materials, five images. The ten anchors are Vlag, Kajuit, Bovendek, Reis, AanDek, Verzet, Tussendek, Scheiding, Ruim and Schip.
- 94 figures: 19 enslaved people on the main deck, 61 in the tween deck and 14 crew. This follows what can be seen in the photograph. It is not a historical count.
- 39 barrels in front, a row of barrels behind them and 16 cloth rolls and sacks.
- The flag and the stand are kept from the earlier version. They are not in the photograph.

## How it works

- **Coordinates.** X is the length (stern negative, bow positive), Y the depth into the hull, Z the height. The open side lies at Y = 0. A point (U, V) in the photograph of 8400 × 2800 pixels is X = (U − 4200) / 315 and Z = (2507.4 − V) / 315 at the open side. In three.js: x = X, y = Z, z = −Y.
- **Camera.** The photograph is a panorama made from two standpoints, joined behind the main mast (U 3374). The viewer copies both: right of the seam from X = −1.52, left of it from X = −6.83, ten units in front of the open side. As soon as the visitor turns the ship, both flow into one normal camera.
- **Wood.** `snede.png` holds the visible front faces at their place in the photograph. `planken.png`, `rond.png` and `details.png` hold seamless planks, unrolled barrels and masts, cloth and the lion for all other sides. People, the sign and hard shadows were removed, and the light in the photograph was evened out.
- **Light.** Blender bakes the museum lamps into one light map for the wood and into the vertex colours for the figures and the lion. The browser only adds the shine, because that moves with the viewer. Dark grain and grooves interrupt it (`nerf` in the material). `DEELGLANS` in the builder sets the shine per part, `MATGLANS` per group of figures. The three `Weerschijn_Boeg` lamps are on only while baking: they stand in for the bright planks that mirror in the varnished deck beside the bowsprit, which the browser does not calculate.
- **Figures.** Painted skin is dark with sharp highlights in the photograph. `verfdiepte()` adds that depth at export. This and the painted light from `personen.py` exist only in the GLB, not in Blender's own render.

## Rebuilding

Blender 5.3 with MPFB 2.0.18 is needed. The script empties the open scene first, so use an empty file. Run from the repository root, with the absolute path filled in:

```sh
blender --background --python-expr "import bpy; bpy.ops.preferences.addon_enable(module='bl_ext.blender_org.mpfb'); p=r'<absolute path>/models/build_vigilantie.py'; exec(open(p, encoding='utf-8').read(), {'__name__': '__main__', '__file__': p, 'DO_EXPORT': 'alles'})"
```

- `'alles'` builds, saves `vigilantie-wip.blend`, bakes the light and writes `vigilantie.glb`. The whole run takes about 5 minutes on a laptop RTX 5060.
- `True` only builds and saves the Blender file. Without `DO_EXPORT` it only builds.
- The textures have to be made again only if the cut-outs change. This needs `img/Vigilantie-8400.png`, which is not in the repository: `"<Blender>/5.3/python/bin/python.exe" models/make_textures.py [snede] [planken] [rond] [details]`

## Checked

- The delivered `vigilantie.glb` and `vigilantie-wip.blend` come straight from the command above, run with these scripts in a clean background Blender, without errors.
- `schip.html` and `docent-schip.html` at 1280 × 900 and 390 × 844: the model loads, no console messages, no sideways scrolling. All ten labels, the deck buttons, zooming, photo mode and reset work on both pages. Turning was tried on `schip.html`.
- Compared with the photograph over the whole ship and in close-ups, in more than thirty rounds. The outline overlaps for 98.9%. Cut into squares of 200 × 200 photo pixels, the average colour differs by 4 out of 255 in the middle square and by less than 9 in nine out of ten squares. Only the squares with the left-out sign differ by more than 15. The rest of the differences sit in very dark areas and along shadow edges.
- Drawing one frame takes 3 to 4 ms at the size of the lesson page on a laptop RTX 5060.
- **Not checked:** a real phone, a computer without a separate graphics card, and browsers other than Chromium.

## The 15 biggest differences at the start

All of these are solved; smaller remains are in the next section.

1. Perspective almost without depth: now the two standpoints of the panorama.
2. One uniform pink wood: now pine and cedar from the photograph, different per plank.
3. Bow an angular block: now three flowing laminated layers with a dark foot.
4. Stern one block with laths: now loose parts, a rudder with its notch, the black seam and filler pieces.
5. Barrels smooth, orange and stacked too high: now strong grain, thin burnt lines, double rims and varnish.
6. Sacks like stone: now rolled linen with folds.
7. Main-deck figures stiff, in white cloth: now each pose traced, pink cloths, children included.
8. People in the tween deck too far back and too light: now with their heads at the front edge, dark and glossy.
9. Quarterdeck flat with a high bulwark: now rising aft, with its edge at eye height.
10. Cabins with flat walls: now slanted panels, bench, panelled door, ladder shadow and bulkhead.
11. Forecastle too narrow: now its slanted front wall, ladder and rail.
12. Capstan, wheel and windlass coarse: now turned wood with tapering bars and a slender trestle.
13. Guns a ball on a box: now carriages on a plank, open ports and the round hatch cover.
14. All posts and beam ends alike: now two dark posts, light beam ends, bevelled edges and open slots above the keel.
15. Light flat: now a warm museum spot with hard shadows and a dark tween deck and hold.

## What still differs from the photograph

- The "do not touch" sign is left out on purpose.
- At the join of the panorama the photograph shows a person and a rail post twice. The model shows them once.
- The background of the tween deck is slightly lighter, on purpose, so that the people stay visible. The barrels at the back of the hold are a little more visible too.
- The finest wood grain is softer. Some knots and nail holes on the cabin walls are missing.
- Shadow edges are a little softer in the browser. The step in the shadow in the stern cabin, the light in the bow and the crossed stripes behind the rack are simpler. On the forecastle the shadows of the crew's arms are a little shorter, and the shadow of the mast lies slightly further to the right.
- The crew's shirts have softer folds. Highlights on the people in the tween deck are a little weaker.
- Close up, some of the people lying in the tween deck lie a little flatter than in the photograph, and a few knees and feet are in a slightly different place. One arm of a crew member is a little shorter.
- The upper door panel, the blocks right of the main mast and the top of the stem differ slightly.
- The lion's face and everything on the closed side of the hull are our own design, because the photograph does not show them.
