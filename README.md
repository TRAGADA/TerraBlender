# TerraBlender — Custom Blender 5.3 Build with Native C++ Terra Nodes

Ce projet contient :
1. **La documentation mathématique, physique et algorithmique complète** des nœuds principaux de Terra :
   - [`docs/TERRA_NODES_EQUATIONS_AND_LOGIC.md`](docs/TERRA_NODES_EQUATIONS_AND_LOGIC.md)
2. **Le code source C++ natif intégré à Blender 5.3 (`Geometry Nodes > Terra`)** :
   - Moteur Heightfield 2D partagé, stencils isotropes de Horn $3\times 3$, interpolation bicubique Catmull-Rom, flou gaussien séparable, bruits analytiques à dérivées exactes et `TerraGridFieldInput` :
     - [`blender/source/blender/nodes/geometry/nodes/node_geo_terra_common.hh`](blender/source/blender/nodes/geometry/nodes/node_geo_terra_common.hh)
     - [`blender/source/blender/nodes/geometry/nodes/node_geo_terra_common.cc`](blender/source/blender/nodes/geometry/nodes/node_geo_terra_common.cc)
   - **19 Nœuds Terra répartis en 5 familles** :
     - **Primitives** (`node_geo_terra_primitives.cc`) : `Terra Mountain`, `Terra Tectonic Plates`, `Terra Dunes`, `Terra Canyon`, `Terra Crater`
     - **Erosion & Simulation** (`node_geo_terra_erosion.cc`) : `Terra Erosion2` (Shallow-Water + Droplets + Hybrid Coupled, Rock Softness, Downcutting, Inhibition), `Terra Thermal` (Talus D8 conservatif), `Terra Rivers` (Priority-Flood + Freeman MFD), `Terra Snow` (Avalanche + Fonte solaire), `Terra Coast`
     - **LookDev** (`node_geo_terra_lookdev.cc`) : `Terra Terrace`, `Terra Stratify` (3D Strike & Dip + sortie `Hardness`), `Terra Alluvium`
     - **Adjustments** (`node_geo_terra_adjustments.cc`) : `Terra Combine` (11 modes), `Terra Warp` (Vector, Curl, Directional), `Terra Filter` (Blur, Sharpen, Autolevel, Equalize, Smooth Clamp, Schlick Bias/Gain, Gamma, Invert)
     - **Derive & Texturing** (`node_geo_terra_derive.cc`) : `Terra Slope & Altitude`, `Terra Curvature & Protrusion`, `Terra TextureBase & Soil` (Soil Creep + 12-Ray Horizon AO)
3. **L'exécutable Windows autonome de Blender 5.3** :
   - `build_windows_x64_vc17_Release/bin/blender.exe`
4. **La scène de démonstration prête à l'emploi & la suite de tests automatisés** :
   - Scène `.blend` complète : `Terra_Showcase_Terrain.blend`
   - Rendu de validation : `terra_showcase_render.png`
   - Tests automatisés : `tests/verify_terra_nodes.py`

## Exécuter les tests automatisés

```powershell
.\build_windows_x64_vc17_Release\bin\blender.exe --background --factory-startup --python .\tests\verify_terra_nodes.py
```

## Attributs automatiques pour le Shader Editor (Cycles / EEVEE)

En plus des prises `Field` sur chaque nœud Geometry Nodes, les maillages générés exposent directement des attributs nommés utilisables avec le nœud `Attribute` du Shader Editor :
- `terra_height`, `terra_ridge`, `terra_fault`, `terra_crest`, `terra_gorge`, `terra_rim`, `terra_ejecta`
- `terra_wear`, `terra_deposits`, `terra_flow`, `terra_water`, `terra_talus`, `terra_river`, `terra_bank`
- `terra_snow`, `terra_snow_depth`, `terra_water_depth`, `terra_shore`, `terra_beach`
- `terra_terrace_flat`, `terra_terrace_riser`, `terra_strata`, `terra_hardness`, `terra_alluvium`, `terra_warp`
- `terra_slope`, `terra_aspect`, `terra_altitude`, `terra_convexity`, `terra_concavity`, `terra_protrusion`
- `terra_texture_base`, `terra_soil`, `terra_ao`, `terra_exposure`

