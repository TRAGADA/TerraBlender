# TerraBlender — Custom Blender 5.3 with 38 Native C++ Terrain & Shader Nodes

![TerraBlender Showcase](terra_demo_render.png)

**TerraBlender** is a custom C++ fork of **Blender 5.3** that brings a high-performance procedural terrain generation, physical erosion, water/fluid simulation, biome colorization, and intelligent scattering engine directly into **Geometry Nodes** (`Add > Terra`) and the **Shader Editor** (`Add > Input > Terra Attributes`).

Every node operates on a shared 2D heightfield & color engine (`node_geo_terra_common.hh/cc`) with multithreaded C++ execution (`parallel_for`), isotropic $3\times 3$ Horn stencils, Catmull-Rom bicubic resampling, Nyquist-band-limited analytical noise, and universal `Field` outputs.

---

## Key Features

- **38 Native C++ Nodes** (37 Geometry Nodes under `Add > Terra` + 1 Shader Editor Node under `Add > Input > Terra Attributes`)
- **Up to 4096×4096 Resolution**: Automatic $O(1)$ regular lattice detection (`XMajor` / `YMajor`) preserving full vertex density and smooth normals, with seamless world-XY resampling for irregular meshes
- **Positionable Primitives**: `Offset X` / `Offset Y` on terrain primitives so you can compose multiple mountains, volcanoes, craters, or islands before combining
- **Physical Simulation & Water**: Coupled Shallow-Water + Lagrangian droplet hydraulic erosion (`Terra Erosion2`), conservative D8 talus relaxation (`Terra Thermal`), Priority-Flood + MFD rivers (`Terra Rivers`), unified `Terra Water` (sea/lake/basin fill, `Fluid Map`, Beer-Lambert depth absorption, foam, and **12 Water Color Presets**), Glen's Law glaciers (`Terra Glacier`), limestone dissolution (`Terra Karst`), snow avalanches, and coastal wave platforms
- **Terra BiomeMap (32 Presets)**: Satellite-calibrated geological & sci-fi colorizer with 32 presets (Alpine x3, Desert x4, Canyon/Badlands x4, Volcanic x3, Forest/Taiga x4, Arctic/Glacial x3, Coastal/Karst x3, Planetary & Alien x8), multi-octave jitter, Schlick bias, and HSV grading
- **Smart Scatter & Canopy Displace**: `Terra Scatter` (spatial hashing, `Exclude Mask`, automatic avoidance of rivers/water/fluid/snow, `Height/Slope Falloff`, `Random Density`, `Scale Mask`) + `Terra Canopy Displace` ("fake scatter" displacing dense forest canopies directly on the mesh following the exact same rules!)
- **Native Shader Editor Node (`Terra Attributes`)**: Single node in Cycles & EEVEE exposing 18 `terra_*` outputs (`Color`, `Water Color`, `Height`, `Slope`, `Wear`, `Deposits`, `Flow`, `River`, `Fluid Map`, `Water Depth`, `Snow`, `Canopy`, `AO`, `Soil`, `Landslide`, `Landslide Scar`, `Landslide Debris`, `Inflate`) without needing 18 separate `Attribute` nodes

---

## Node Catalogue (38 Nodes)

| Category | Nodes |
| :--- | :--- |
| **1. Create (Primitives) (9)** | `Terra Mountain`, `Terra Volcano`, `Terra Island`, `Terra Canyon`, `Terra Crater`, `Terra Dunes`, `Terra Tectonic Plates`, `Terra fBm Noise`, `Terra Voronoi` |
| **2. Shape & Combine (9)** | `Terra Combine` (11 modes), `Terra Filter` (8 modes), `Terra Warp`, `Terra Swirl` (Rankine Vortex), `Terra Inflate` (Eikonal / Morphological), `Terra Terrace`, `Terra Stratify`, `Terra Fold`, `Terra Micro Details` |
| **3. Erosion & Simulation (6)** | `Terra Erosion2`, `Terra Thermal`, `Terra Landslide` (Mohr-Coulomb Macro + Micro), `Terra Alluvium`, `Terra Glacier`, `Terra Karst` |
| **4. Water & Snow (4)** | `Terra Water` (Fluid Map + 12 Water Presets), `Terra Rivers`, `Terra Coast`, `Terra Snow` |
| **5. Masks & Color (4)** | `Terra BiomeMap` (32 presets), `Terra Slope & Altitude`, `Terra Curvature & Protrusion`, `Terra TextureBase & Soil` |
| **6. Scatter & Foliage (5)** | `Terra Scatter`, `Terra Canopy Displace`, `Terra Tree Generator`, `Terra Bush & Grass`, `Terra Rock Generator` |
| **Shader Editor (1)** | `Terra Attributes` (Cycles & EEVEE direct 18-socket attribute reader) |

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

1. Clone Blender 5.3 (`1496fcf636a`) and apply [`patches/terra-v5.0.patch`](patches/terra-v5.0.patch):
   ```bash
   git apply patches/terra-v5.0.patch
   ```
2. Build Blender (`ninja install` via `build_v2.bat` on Windows).
3. Run the automated verification suites:
   ```powershell
   .\build_windows_x64_vc17_Release\bin\blender.exe --background --factory-startup --python .\tests\verify_terra_nodes.py
   .\build_windows_x64_vc17_Release\bin\blender.exe --background --factory-startup --python .\tests\verify_terra_v2.py
   .\build_windows_x64_vc17_Release\bin\blender.exe --background --factory-startup --python .\tests\verify_terra_v3.py
   .\build_windows_x64_vc17_Release\bin\blender.exe --background --factory-startup --python .\tests\verify_terra_v4.py
   ```
4. Open [`Terra_Showcase_Terrain.blend`](Terra_Showcase_Terrain.blend) to explore the full node graph and Cycles render setup.
