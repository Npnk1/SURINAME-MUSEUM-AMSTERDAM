# De Vigilantie · sources and licences

## Reference and textures

- The model follows our own photograph of the museum model of De Vigilantie (1778) in the Suriname Museum Amsterdam. The measurements, poses and colours were taken from it.
- The textures in [textures/](textures), and therefore the images inside `vigilantie.glb`, contain pixels from that photograph: cleaned pieces of wood, cloth and the figurehead. People, the "do not touch" sign and hard shadows were removed. The full photograph of 8400 pixels is not in the repository.
- The museum model itself is the work of its maker. Whether the photograph and this 3D version may be used outside the school project has not been checked with the museum.

## Human figures

- [MakeHuman Plugin for Blender (MPFB)](https://static.makehumancommunity.org/mpfb.html) 2.0.18 by Joel Palmius and contributors. The installed add-on is licensed under GPL-3.0-or-later. The website does not load or distribute the add-on.
- The [MakeHuman core assets](https://static.makehumancommunity.org/mpfb/faq/is_it_really_free.html) used for the bodies are [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/). The release notice in MPFB’s `data/3dobjs/base.obj` credits Data Collection AB, Joel Palmius and Jonas Hauquier, September 2020. The game engine weights in `data/rigs/standard/weights.game_engine.json` specify CC0.
- The builder applies the bundled shape targets, poses the game engine rig, removes helper geometry, adds clothing and hair of its own, then reduces the meshes. Every figure has its own pose, traced from the photograph. The figures illustrate the arrangement visible on the museum model. Their number and poses should not be read as a passenger manifest or a record of identifiable individuals.

## Everything else

The hull, fittings, lion, cargo, flag and stand are built in `build_vigilantie.py`.

`wood_table_diff_1k.jpg` ([Wood Table by Dimitrios Savva](https://polyhaven.com/a/wood_table), [CC0 via Poly Haven](https://polyhaven.com/license)) and `vigilantie.blend` belong to the previous version of the model and are no longer used.
