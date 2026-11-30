# TerraBlender 5.3 — Présentation Technique & Catalogue des Nœuds

## 1. Présentation Technique

**TerraBlender** est un fork natif C++ de **Blender 5.3** intégrant un moteur de génération, de simulation physique et de texturing de terrains inspiré de **Terra** directement dans les **Geometry Nodes** (`Add > Terra`).

### Architecture du Moteur (`node_geo_terra_common.hh/cc`)
- **Grille Heightfield 2D (`TerraGrid2D`)** : détection automatique O(1) des topologies régulières `XMajor` (`create_grid_mesh`) et `YMajor` jusqu'à `4096×4096`, avec repli par rasterisation bilinéaire pour les maillages irréguliers.
- **Opérateurs différentiels & rééchantillonnage** :
  - Stencils isotropes de **Horn $3\times 3$** pour les pentes et gradients.
  - Interpolation **bicubique Catmull-Rom** pour les déformations sans crénelage (`Warp`, `Swirl`).
  - Flou gaussien séparable parallèle $O(N \cdot R)$.
  - Bruits analytiques à dérivées exactes (`perlin_noise_2d_deriv`, `ridged_multifractal_2d`, `fbm_2d`, `voronoi_2d`).
- **Champs universels (`TerraGridFieldInput` & `TerraColorGridFieldInput`)** : les sorties `Field` (`Float` et `Color`) s'évaluent de façon transparente sur n'importe quelle géométrie en aval (sommets, faces, nuages de points, instances).
- **Attributs automatiques pour le Shader Editor** : chaque nœud écrit des attributs nommés sur le domaine `Point` (`terra_height`, `terra_color`, `terra_wear`, `terra_river`, `terra_snow`, etc.) directement exploitables dans Cycles et EEVEE via le nœud `Attribute`.
- **Parallélisme** : exécution multithreadée via `blender::threading::parallel_for`.

---

## 2. Catalogue des 33 Nœuds (`Terra`)

### A. Primitives (9 nœuds) — `node_geo_terra_primitives.cc` / `node_geo_terra_extras.cc`
Toutes les primitives supportent les résolutions jusqu'à **4096×4096** ainsi que **`Offset X` / `Offset Y`** pour positionner chaque relief avant combinaison.

| Nœud | Rôle & Logique | Sorties & Attributs |
| :--- | :--- | :--- |
| **Terra Mountain** | Massif alpin par multifractale à crêtes (*ridged multifractal*) amortie par la pente dans les vallées, avec distorsion de domaine et enveloppes (*Isolated Peak*, *Ridge X/Y*, *Continuous*). | `Height`, `Ridge Mask` (`terra_height`, `terra_ridge`) |
| **Terra Tectonic Plates** | Plaques tectoniques Voronoi déformées par fBm avec inclinaison de subduction, crêtes de collision ou fosses de rift le long des failles. | `Height`, `Fault Mask`, `Plate ID` (`terra_fault`) |
| **Terra Dunes** | Dunes éoliennes asymétriques (versant au vent concave + face d'avalanche sous le vent), sinuosité et rides de sable. | `Height`, `Crest Mask`, `Slipface Mask` (`terra_crest`) |
| **Terra Canyon** | Gorges méandriformes creusées dans un plateau avec parois en gradins (*Steps*) et fond plat alluvionnaire. | `Height`, `Gorge Mask`, `Rim Mask` (`terra_gorge`, `terra_rim`) |
| **Terra Crater** | Cratères d'impact simples ou multiples (distribution en loi de puissance), cavité parabolique, bourrelet, pic central et rayons d'éjecta. | `Rim Mask`, `Ejecta Mask`, `Floor Mask` (`terra_rim`, `terra_ejecta`) |
| **Terra Volcano** | Stratovolcan en profil exponentiel $e^{-\alpha (r/R)^p}$, caldeira sommitale parabolique avec bourrelet et coulées/ravines radiales. | `Height`, `Caldera Mask`, `Lava Flow` (`terra_lava`) |
| **Terra Island** | Île volcanique ou atoll corallien avec lagon intérieur, plateau continental et bathymétrie sous-marine progressive. | `Height`, `Land Mask`, `Shelf Mask` (`terra_land`, `terra_shelf`) |
| **Terra Voronoi** | Générateur cellulaire multi-octaves : *F1 (Cells)*, *F2 - F1 (Cracks)*, *Smooth F1 (Hills)*, *Crystals (Basalt)*. | `Height`, `Edges` (`terra_voronoi_edge`) |
| **Terra fBm Noise** | Bruit multi-fractal anti-aliasé (coupure de Nyquist) : *Standard*, *Ridged*, *Billow*, *Swiss Turbulence*. | `Height`, `Ridge` (`terra_ridge`) |

---

### B. Érosion & Simulation Physique (7 nœuds) — `node_geo_terra_erosion.cc`

| Nœud | Équations / Modèle Physique | Sorties & Attributs |
| :--- | :--- | :--- |
| **Terra Erosion2** | Érosion hydraulique couplée (*Shallow-Water* + particules lagrangiennes + mode hybride), avec *Rock Softness* (dureté), *Downcutting* et *Inhibition*. | `Wear`, `Deposits`, `Flow`, `Water` (`terra_wear`, `terra_deposits`, `terra_flow`, `terra_water`) |
| **Terra Thermal** | Relaxation de pente D8 conservative basée sur l'angle de repos (*Talus*) : éboulis et dépôts en pied de falaise. | `Talus Mask`, `Wear` (`terra_talus`, `terra_wear`) |
| **Terra Rivers** | Comblement/brèche des dépressions par *Priority-Flood* et routage hydrologique multi-flux (*Freeman MFD*) pour réseaux fluviaux continus. | `River Mask`, `Flow`, `Water Depth`, `Bank Mask` (`terra_river`, `terra_flow`, `terra_bank`) |
| **Terra Snow** | Accumulation orographique, avalanches au-delà de l'angle critique dans les couloirs et fonte solaire directionnelle. | `Snow Mask`, `Snow Depth`, `Meltwater` (`terra_snow`, `terra_snow_depth`) |
| **Terra Coast** | Érosion littorale par la houle : plateformes d'abrasion marine, falaises côtières et plages de sable dans les baies. | `Water Depth`, `Shoreline Mask`, `Beach Sand`, `Underwater Mask` (`terra_water_depth`, `terra_shore`, `terra_beach`) |
| **Terra Glacier** | *Shallow Ice Approximation (SIA)* & loi de fluage de Glen ($n=3$), abrasion de Hallet creusant des **vallées en U** et dépôt de moraines sous la ligne d'équilibre (ELA). | `Ice Depth`, `U-Valley Wear`, `Moraine` (`terra_ice`, `terra_wear`, `terra_moraine`) |
| **Terra Karst** | Dissolution chimique du calcaire ($\text{CaCO}_3$) le long des réseaux de fractures : formation de dolines/gouffres et cannelures (*karren*). | `Sinkhole Mask`, `Dissolution` (`terra_sinkhole`, `terra_dissolution`) |

---

### C. LookDev & Colorisation (5 nœuds) — `node_geo_terra_lookdev.cc` / `node_geo_terra_extras.cc`

| Nœud | Rôle & Logique | Sorties & Attributs |
| :--- | :--- | :--- |
| **Terra Terrace** | Terrasses géologiques en escalier avec modulation organique et masquage par la pente. | `Flat Mask`, `Riser Mask` (`terra_terrace_flat`, `terra_terrace_riser`) |
| **Terra Stratify** | Strates sédimentaires 3D inclinées (*Strike & Dip*) sculptant les falaises et générant un masque de dureté différentielle (`Hardness`). | `Strata Mask`, `Hardness` (`terra_strata`, `terra_hardness`) |
| **Terra Alluvium** | Décapage des débris en pied de falaise et transport vers l'aval en cônes alluviaux coalescents. | `Alluvium Mask`, `Source Wear` (`terra_alluvium`) |
| **Terra Fold** | Compression tectonique et plissement asymétrique des couches géologiques selon une direction de poussée. | `Fold Mask` (`terra_fold`) |
| **Terra BiomeMap** | Alternative à BiomeMap : colorise un champ scalaire selon **12 biomes satellites calibrés** (8 stops linéaires) avec *Jitter* anti-bandes, *Bias*, *Contrast*, *Hue/Sat/Brightness*. | `Color` (`Color4f` Field + attribut `terra_color`) |

---

### D. Ajustements (4 nœuds) — `node_geo_terra_adjustments.cc`

| Nœud | Rôle & Logique | Sorties |
| :--- | :--- | :--- |
| **Terra Combine** | Combine deux terrains dans l'espace monde XY (indépendant de la résolution) selon 11 modes (*Blend, Add, Subtract, Smooth Max/Min, Multiply, Screen, Overlay, Difference, Divide, Power*). | `Geometry`, `Blend Mask`, `Height` |
| **Terra Warp** | Distorsion spatiale par champs *Vector*, *Curl* (rotationnel sans divergence) ou *Directional* avec rééchantillonnage bicubique Catmull-Rom. | `Geometry`, `Warp Mask` (`terra_warp`) |
| **Terra Swirl** | Torsion rotationnelle par vortex régularisé de Rankine / Lamb-Oseen autour d'un centre (`Offset X/Y`, `Radius`, `Angle`, `Falloff`). | `Geometry`, `Swirl Mask` |
| **Terra Filter** | 8 filtres : *Gaussian Blur*, *Ridge Sharpen*, *Autolevel*, *Equalize (CDF)*, *Smooth Clamp*, *Schlick Bias/Gain*, *Gamma*, *Invert*. | `Geometry`, `Delta Mask` |

---

### E. Dérivation & Masques (3 nœuds) — `node_geo_terra_derive.cc`

| Nœud | Rôle & Logique | Sorties & Attributs |
| :--- | :--- | :--- |
| **Terra Slope & Altitude** | Calcule la pente isotrope (Horn), l'orientation (*Aspect*) et des masques filtrés d'altitude/pente avec courbes douces. | `Slope Mask`, `Altitude Mask`, `Slope Angle`, `Aspect`, `Altitude` (`terra_slope`, `terra_aspect`, `terra_altitude`) |
| **Terra Curvature & Protrusion** | Dérivées secondes (Hessienne) : courbure moyenne, convexité des crêtes, concavité des ravines et proéminence multi-échelle. | `Convexity`, `Concavity`, `Protrusion`, `Curvature`, `Ridge & Valley` (`terra_convexity`, `terra_concavity`, `terra_protrusion`) |
| **Terra TextureBase & Soil** | Synthèse de texture multi-échelle (*Soil Creep* diffusif + **Ambient Occlusion 12 rayons** sur l'horizon + exposition). | `TextureBase`, `Soil`, `AO`, `Exposure`, `Cavity` (`terra_texture_base`, `terra_soil`, `terra_ao`, `terra_exposure`) |

---

### F. Scatter & Micro-Détails (5 nœuds) — `node_geo_terra_scatter.cc`

| Nœud | Rôle & Logique | Sorties & Attributs |
| :--- | :--- | :--- |
| **Terra Rock Generator** | Génère des rochers anguleux fracturés par plans de clivage Voronoi 3D et facettes planes. | `Geometry` (`terra_rock_edge`) |
| **Terra Tree Generator** | Génère des arbres stylisés/réalistes (3 essences : *Mountain Pine*, *Alpine Spruce*, *Dead Snag*) avec racines et feuillage. | `Geometry` (`terra_tree_part`) |
| **Terra Bush & Grass** | Génère des buissons et touffes d'herbe optimisés pour le peuplement dense. | `Geometry` (`terra_foliage_part`) |
| **Terra Scatter** | Dispersion intelligente avec espacement minimal (*spatial hashing*), masques d'inclusion/exclusion (`Density Mask`, `Exclude Mask`), évitement automatique des rivières/lacs/neige (`Avoid Water & Rivers`, `Avoid Snow`), `Height/Slope Falloff`, `Random Density`, `Scale Mask`, `Talus Affinity` et option `Join Terrain`. | `Geometry`, `Instances`, `Scatter Mask` (`terra_scatter_mask`) |
| **Terra Micro Details** | Ajoute des micro-roches et fissures haute fréquence sur les pentes exposées, filtrées par bande passante de Nyquist pour éviter tout artefact de maillage. | `Geometry` |
