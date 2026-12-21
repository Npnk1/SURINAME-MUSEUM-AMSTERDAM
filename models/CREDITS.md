# De Vigilantie · sources and licences

## Human figures

- [MakeHuman Plugin for Blender (MPFB)](https://static.makehumancommunity.org/mpfb.html) 2.0.18 by Joel Palmius and contributors. The installed add-on is licensed under GPL-3.0-or-later. The website does not load or distribute the add-on.
- The [MakeHuman core assets](https://static.makehumancommunity.org/mpfb/faq/is_it_really_free.html) used for the adult figures are [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/). The release notice in MPFB’s `data/3dobjs/base.obj` credits Data Collection AB, Joel Palmius and Jonas Hauquier, September 2020. The game engine weights in `data/rigs/standard/weights.game_engine.json` specify CC0.
- The builder applies the bundled shape targets, poses the game engine rig, removes helper geometry, adds painted clothing and cloth geometry, then reduces the meshes. Repeated poses use linked geometry. The figures illustrate the arrangement visible on the model. Their number and poses should not be read as a passenger manifest or a record of identifiable individuals.

## Reference and remaining assets

The project photograph `img/vigilantie.jpg` supplies the view and visible proportions. The builder uses the photograph locally for comparisons only. The generated assets contain no pixels from it. Rights to the photograph remain with its rights holder.

The hull, fittings, carved lion, cargo, flag and display base are built in `build_vigilantie.py`.

The shared wood material uses [Wood Table by Dimitrios Savva](https://polyhaven.com/a/wood_table), [CC0 via Poly Haven](https://polyhaven.com/license). The original 1K diffuse map is `wood_table_diff_1k.jpg`. The builder compresses the tonal range, recolours the grain and packs a single texture for reuse.
