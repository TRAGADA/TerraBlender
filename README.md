# TerraBlender — Custom Blender 5.3 with 33 Native C++ Terrain Geometry Nodes

![TerraBlender Showcase](terra_showcase_render.png)

**TerraBlender** is a custom C++ fork of **Blender 5.3** that brings a high-performance procedural terrain generation, physical erosion, biome colorization, and intelligent scattering engine directly into **Geometry Nodes** (`Add > Terra`).

Every node operates on a shared 2D heightfield & color engine (`node_geo_terra_common.hh/cc`) with multithreaded C++ execution (`parallel_for`), isotropic $3\times 3$ Horn stencils, Catmull-Rom bicubic resampling, Nyquist-band-limited analytical noise, and universal `Field` outputs.

---

## Key Features

- **33 Native C++ Geometry Nodes** organized into 6 categories under `Add > Terra`
- **Up to 4096×4096 Resolution**: Automatic $O(1)$ regular lattice detection (`XMajor` / `YMajor`) preserving full vertex density and smooth normals, with seamless world-XY resampling for irregular meshes
- **Positionable Primitives**: `Offset X` / `Offset Y` on terrain primitives so you can compose multiple mountains, volcanoes, craters, or islands before combining
- **Physical Simulation Solvers**: Coupled Shallow-Water + Lagrangian droplet hydraulic erosion (`Terra Erosion2`), conservative D8 talus relaxation (`Terra Thermal`), Priority-Flood + MFD rivers (`Terra Rivers`), Glen's Law glaciers with U-valley carving (`Terra Glacier`), limestone dissolution (`Terra Karst`), snow avalanches, and coastal wave platforms
- **Terra BiomeMap**: Satellite-calibrated geological colorizer with 12 physical biomes (Alpine, Arid Desert, Canyon Sandstone, Volcanic Basalt, Boreal Taiga, Tropical Rainforest, Arctic Tundra, Badlands Clay, Coastal Karst, Glacial Ice, Mars Regolith, Lunar Highlands), multi-octave jitter, Schlick bias, and HSV grading
- **Smart Terrain Scatter**: Spatial-hashing minimum spacing, `Exclude Mask`, automatic avoidance of rivers/water/shore/snow (`terra_river`, `terra_water`, `terra_snow`), `Height/Slope Falloff`, `Random Density`, `Scale Mask`, and `Join Terrain`
- **Automatic Shader Editor Attributes**: All generated meshes expose `terra_*` point attributes directly usable in Cycles and EEVEE via the `Attribute` node

---

## Node Catalogue (33 Nodes)

| Category | Nodes |
| :--- | :--- |
| **Primitives (9)** | `Terra Mountain`, `Terra Tectonic Plates`, `Terra Dunes`, `Terra Canyon`, `Terra Crater`, `Terra Volcano`, `Terra Island`, `Terra Voronoi`, `Terra fBm Noise` |
| **Erosion & Physics (7)** | `Terra Erosion2`, `Terra Thermal`, `Terra Rivers`, `Terra Snow`, `Terra Coast`, `Terra Glacier`, `Terra Karst` |
| **LookDev & Color (5)** | `Terra Terrace`, `Terra Stratify`, `Terra Alluvium`, `Terra Fold`, `Terra BiomeMap` |
| **Adjustments (4)** | `Terra Combine` (11 modes), `Terra Warp` (Vector / Curl / Directional), `Terra Swirl` (Rankine Vortex), `Terra Filter` (8 modes) |
| **Derive & Masks (3)** | `Terra Slope & Altitude`, `Terra Curvature & Protrusion`, `Terra TextureBase & Soil` (Soil Creep + 12-Ray Horizon AO) |
| **Scatter & Details (5)** | `Terra Rock Generator`, `Terra Tree Generator`, `Terra Bush & Grass`, `Terra Scatter`, `Terra Micro Details` |

For full mathematical equations, node parameters, and outputs, see:
- [`docs/TERRA_BLENDER_GUIDE.md`](docs/TERRA_BLENDER_GUIDE.md)
- [`docs/TERRA_NODES_EQUATIONS_AND_LOGIC.md`](docs/TERRA_NODES_EQUATIONS_AND_LOGIC.md)

---

## Automatic Shader Editor Attributes

Plug an `Attribute` node in the Shader Editor using any of these `Point` domain attributes:
- **Height & Relief**: `terra_height`, `terra_ridge`, `terra_fault`, `terra_crest`, `terra_gorge`, `terra_rim`, `terra_ejecta`, `terra_lava`, `terra_land`, `terra_shelf`
- **Erosion & Hydrology**: `terra_wear`, `terra_deposits`, `terra_flow`, `terra_water`, `terra_talus`, `terra_river`, `terra_bank`, `terra_water_depth`, `terra_shore`, `terra_beach`
- **Snow, Glacier & Karst**: `terra_snow`, `terra_snow_depth`, `terra_ice`, `terra_moraine`, `terra_sinkhole`, `terra_dissolution`
- **LookDev & Color**: `terra_color` (RGBA from `Terra BiomeMap`), `terra_terrace_flat`, `terra_terrace_riser`, `terra_strata`, `terra_hardness`, `terra_alluvium`, `terra_fold`, `terra_warp`
- **Derive & Scatter**: `terra_slope`, `terra_aspect`, `terra_altitude`, `terra_convexity`, `terra_concavity`, `terra_protrusion`, `terra_texture_base`, `terra_soil`, `terra_ao`, `terra_exposure`, `terra_scatter_mask`

---

## Building from Patch & Running Tests

1. Clone Blender 5.3 (`1496fcf636a`) and apply [`patches/terra-v3.0.patch`](patches/terra-v3.0.patch):
   ```bash
   git apply patches/terra-v3.0.patch
   ```
2. Build Blender (`ninja install` via `build_v2.bat` on Windows).
3. Run the automated verification suites:
   ```powershell
   .\build_windows_x64_vc17_Release\bin\blender.exe --background --factory-startup --python .\tests\verify_terra_nodes.py
   .\build_windows_x64_vc17_Release\bin\blender.exe --background --factory-startup --python .\tests\verify_terra_v2.py
   .\build_windows_x64_vc17_Release\bin\blender.exe --background --factory-startup --python .\tests\verify_terra_v3.py
   ```
4. Open [`Terra_Showcase_Terrain.blend`](Terra_Showcase_Terrain.blend) to explore the full node graph and Cycles render setup.
