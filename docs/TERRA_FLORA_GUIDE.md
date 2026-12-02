# Terra Flora & Scientific Ecology — Guide Technique (Branche `terra-flora`)

> **11 nouveaux nœuds natifs C++ Geometry Nodes** pour la génération procédurale de végétation (qualité close-up & multi-LOD), le scattering écologique scientifiquement fondé, et la **synchronisation complète d'échelle 1:1 (1 unité Blender = 1 mètre)** avec un socket universel **`Scale Factor`** sur l'ensemble des 27 nœuds dimensionnels Terra / Flora / Ecology.

---

## 1. Convention d'Échelle 1:1 & Socket Universel `Scale Factor`

Tous les générateurs de terrain, de plantes et de scattering fonctionnent désormais par défaut en **vrais mètres 1:1** :

| Famille de nœuds | Valeurs par défaut 1:1 | Contrôle global |
| :--- | :--- | :--- |
| **Terrains Terra** (`Mountain`, `Plates`, `Dunes`, `Canyon`, `Crater`, `Volcano`, `Island`, `Voronoi`, `fBm`, `Horizon Extend`) | Tuile **`500 m × 500 m`**, reliefs `35 m – 160 m` | **`Scale Factor = 1.0`** (`0.001 – 100.0`) |
| **Érosion (`Terra Erosion2`)** | Normalisation interne sans dimension (100 % invariant de 10 m à 5 km) | Automatique depuis la géométrie d'entrée |
| **Écologie (`Terra Ecology Map`, `Terra Eco Scatter`)** | `Elevation Span (m) = 0.0` (auto 1:1 depuis `Z / Scale Factor`), `Min Spacing = 5.0 m`, `Crown Radius = 4.5 m` | **`Scale Factor = 1.0`** |
| **Plantes (`Terra Flora Plant` + 8 nœuds modulaires)** | `Height = 0.0` (auto 1:1 par espèce : `0.18 m` à `28 m`), rayons & organes réels | **`Scale Factor = 1.0`** |
| **Assets & Scatter Terra** (`Rock`, `Tree`, `Bush`, `Terra Scatter`, `Micro Details`, `Canopy Displace`) | `Tree Height = 14 m`, `Hero Radius = 250 m`, `Min Distance = 5.0 m` | **`Scale Factor = 1.0`** |

> **Astuce Workflow** : Créez un seul nœud **`Value`** (ex. `0.05` pour travailler en maquette 1:20 ou `1.0` pour le monde réel 1:1) et branchez-le sur le socket **`Scale Factor`** de tous vos nœuds Terra, Flora et Ecology. Les terrains, arbres, feuilles, distances de scatter, vents, TWI (FD8), températures adiabatiques et atténuations de Beer-Lambert restent mathématiquement invariants et synchronisés !

---

## 2. Architecture : Le Squelette Botanique (`BotanicalSkeleton`)

Tous les nœuds Flora partagent une représentation pivot native sur `CurvesGeometry` (inspectable dans le viewport et 100 % compatible avec les nœuds Curve de Blender) enrichie d'attributs typés :

| Domaine | Attribut | Type | Rôle |
| :--- | :--- | :--- | :--- |
| `Curve` | `flora_parent_id` | `int32` | Indice de la spline parente (`-1` pour les tiges primaires) |
| `Curve` | `flora_attach_u` | `float` | Facteur d'attache normalisé `[0..1]` sur la spline parente |
| `Curve` | `flora_order` | `int32` | Ordre hiérarchique (`0` tronc, `1` charpentières, `2` secondaires, `3+` rameaux) |
| `Curve` | `flora_age` | `float` | Âge physiologique `[0..1]` |
| `Curve` | `flora_hash` | `int32` | Hash déterministe par branche (phase de vent, variation shader) |
| `Point` | `radius` | `float` | Rayon vasculaire natif Blender (calculé par la loi de Da Vinci) |
| `Point` | `flora_arc_len` | `float` | Longueur d'arc cumulée en mètres |
| `Point` | `flora_u` | `float` | Paramètre normalisé `[0..1]` le long de la branche |
| `Point` | `flora_rmf_normal` | `float3` | Repère à Rotation Minimale (Wang et al. 2008, Double Reflection) |
| `Point` | `flora_light` | `float` | Irradiance locale `[0..1]` (voxelisation d'ombre 3D) |
| `Point` (Mesh) | `flora_bark_crevice` | `float` | Profondeur des fissures d'écorce 3D `[0..1]` (prêt pour les shaders d'écorce) |
| `Point` (Leaf) | `flora_leaf_vein`, `flora_leaf_edge`, `flora_is_foliage` | `float` | Masques nervures / bords / feuillage pour shaders botaniques et vent |

---

## 3. Les 18 Espèces Botaniques Scientifiques (`Terra Flora Plant`)

Lorsque `Height = 0.0`, chaque espèce adopte automatiquement sa hauteur réelle moyenne (1:1 en mètres) issue de la synthèse écophysiologique :

| # | Espèce | Nom scientifique | Hauteur auto 1:1 | Architecture / Phyllotaxie | Étage / Niche écologique |
| :-: | :--- | :--- | :-: | :--- | :--- |
| 1 | **Oak** | *Quercus* | 18 m | Sympodial + Space Colonization + contreforts | Collinéen / tempéré |
| 2 | **European Beech** | *Fagus sylvatica* | 24 m | Tronc lisse argenté, houppier planophile ($k \approx 0.85$) | Collinéen / montagnard ombragé |
| 3 | **Sycamore Maple** | *Acer pseudoplatanus* | 19 m | Phyllotaxie **Décussée** (90°), feuilles palmées 5 lobes | Montagnard fertile |
| 4 | **Alpine Spruce** | *Picea abies* | 26 m | Verticilles coniques défléchis (décharge neige) | Subalpin / boréal |
| 5 | **Silver Fir** | *Abies alba* | 28 m | Couronne tabulaire (« nid de cigogne »), rameaux pectinés | Montagnard humide / ubac |
| 6 | **European Larch** | *Larix decidua* | 22 m | Conifère caduc aéré, rameaux pendants | Subalpin lumineux (adret) |
| 7 | **Scots Pine** | *Pinus sylvestris* | 18 m | Tronc dégagé + couronne parasol haute | Sec / oligotrophe / grès |
| 8 | **Swiss Stone Pine** | *Pinus cembra* | 14 m | Port candélabre trapu à branches ascendantes | Haut subalpin / limite forêt |
| 9 | **Krummholz Dwarf Pine** | *Pinus mugo* | 2.2 m | Cépée prostrée sculptée par le vent (flagging) | Zone de combat / treeline Körner |
| 10 | **Weeping Birch** | *Betula pendula* | 15 m | Cépée élancée, rameaux fins pleureurs ($1/r^4$) | Pionnier héliophile / clairières |
| 11 | **Weeping Willow** | *Salix babylonica* | 14 m | Charpentières arquées + longs rideaux pendants | Ripisylve / hygrophile (TWI élevé) |
| 12 | **Lombardy Poplar / Cypress** | *Populus nigra* / *Cupressus* | 22 m | Port fastigié colonnaire en flamme | Vallées alluviales / méditerranéen |
| 13 | **Feather Palm** | *Arecaceae* | 12 m | Stipe courbé annelé + rosette terminale pennée | Littoral / subtropical |
| 14 | **Alpine Shrub** | *Rhododendron* / *Buxus* | 1.4 m | Cépée dense multi-tiges | Landes subalpines / sous-bois |
| 15 | **Woodland Fern** | *Dryopteris* | 0.95 m | Rosette de frondes arquées + pennes distiques | Sous-bois sciaphile (Beer-Lambert) |
| 16 | **Meadow Grass Tuft** | *Carex* / Poacées | 0.55 m | Touffe parabolique de rubans pliés | Pelouses alpines / prairies |
| 17 | **Alpine Cushion Plant** | *Silene acaulis* | 0.18 m | Coussin hémisphérique dense à fleurettes 5 pétales | Étage nival (> 2900 m) |
| 18 | **Climbing Ivy** | *Hedera helix* | 5.0 m | Space Colonization adhésif (`Surface Climb` BVH) | Parois, rochers, troncs |

---

## 4. Catalogue des 9 Nœuds Flora (`Shift+A > Terra > 7. Flora (Procedural Plants)`)

1. **`Terra Flora Plant`** (`GeometryNodeTerraFloraPlant`) — Compositeur 1-clic avec les 18 espèces ci-dessus. Sort `Geometry`, `Wood Mesh`, `Foliage` (instances GPU) et `Skeleton`.
2. **`Terra Flora Stem`** (`GeometryNodeTerraFloraStem`) — Génère les tiges primaires d'ordre 0 (*Single Trunk*, *Multi-Stem Coppice*, *Grass / Herb Tuft*, *Rosette*) par intégration RK2 avec tropismes et bruit 3D `BLI_noise`.
3. **`Terra Flora Branch`** (`GeometryNodeTerraFloraBranch`) — Ramification hiérarchique chaînable (`Order Filter = -1` sélectionne automatiquement l'ordre courant maximal). Supporte les 5 phyllotaxies (*Spiral 137.5°*, *Distichous*, *Decussate*, *Whorled*, *Sympodial*) et 7 enveloppes de couronne Weber-Penn.
4. **`Terra Flora Space Colonizer`** (`GeometryNodeTerraFloraSpaceColonizer`) — Algorithme de Runions et al. (2007) accéléré par `KDTreeNew<float3>` et `bke::bvh::Tree`. 3 modes : *Crown Volume*, *Surface Climb*, *Custom Attractor Points*.
5. **`Terra Flora Physics`** (`GeometryNodeTerraFloraPhysics`) — Voxelisation d'ombre 3D & *cladoptose* (Palubicki et al. 2009), **Pipe Model / Loi de Da Vinci** ($r_{\text{parent}}^\alpha = \sum r_i^\alpha$) + empattement racinaire, et flexion de poutre d'**Euler-Bernoulli** ($\propto 1/r^4$) + vent dominant statique.
6. **`Terra Flora Mesher`** (`GeometryNodeTerraFloraMesher`) — Mailleur tubulaire adaptatif par RMF (zéro vrillage Frenet) avec Catmull-Rom Hero LOD, contreforts racinaires cannelés, collets soudés, écorce 3D périodique sans couture, modes *Flat Ribbon* / *Elliptical Frond* et UV `uv_map` sans couture.
7. **`Terra Flora Leaf / Organ`** (`GeometryNodeTerraFloraLeaf`) — Générateur d'organes 3D close-up : *Broadleaf (Serrated)*, *Lobed Oak*, *Palmate Maple/Ivy*, *Compound Pinnate*, *Conifer Needle Shoot* (30–60 aiguilles individuelles), *Grass Blade*, *Flower Blossom*.
8. **`Terra Flora Foliage`** (`GeometryNodeTerraFloraFoliage`) — Distribution phyllotactique phototropique en instancing GPU natif (attributs `flora_leaf_id`, `flora_age`, `flora_hash`, `flora_light`).
9. **`Terra Flora Wind`** (`GeometryNodeTerraFloraWind`) — Solveur harmonique couplé 3 niveaux + rafales Perlin advectées.

---

## 5. Catalogue des 2 Nœuds Écologie Scientifique (`Shift+A > Terra > 8. Ecology (Scientific Scatter)`)

10. **`Terra Ecology Map`** (`GeometryNodeTerraEcology`) — Calcule sur tout terrain Terra (100 % invariant par `Scale Factor`) :
    - **TWI multi-flux FD8** (Beven & Kirkby 1979) : $\text{TWI} = \ln(a / \tan\beta)$ avec seuil de pente sans dimension.
    - **Température locale** : gradient adiabatique ($-0.65^\circ\text{C}/100\text{m}$) + asymétrie solaire **Adret / Ubac**.
    - **Indice d'aridité de Holdridge** : $R_{\text{ETP}} = (58.93 \cdot T_{\text{bio}}) / P_{\text{ann}}$.
    - **Treeline de Körner & Paulsen (2004)** : isotherme $6.4^\circ\text{C}$.
    - **Triangle CSR de Grime (1977)** : `terra_csr_c`, `terra_csr_s`, `terra_csr_r`.
    - **Lithologie & Talus de Carson (1977)** : 5 roches-mères (Granite, Calcaire, Basalte, Grès, Schiste) → `terra_soil_ph`, `terra_fertility`, `terra_talus_instability`.
11. **`Terra Eco Scatter`** (`GeometryNodeTerraEcoScatter`) — Scattering écologique multi-strates :
    - Courbes de réponse gaussiennes (Température, pH, TWI, Insolation, stratégie CSR, Treeline).
    - **Stratification lumineuse de Beer-Lambert** (Monsi & Saeki 1953) : $I(z) = I_0 e^{-k \cdot \text{LAI}(z)}$ via `Overstory Canopy` / `Canopy Points`.
    - Compétition spatiale asymétrique (hash grid Poisson) + nanification *Krummholz* (`Stress Stunting`) + sélection multi-variantes automatique.

---

## 6. Vérification Automatisée

```powershell
.\build_windows_x64_vc17_Release\bin\blender.exe -b --python-exit-code 1 --python tests\verify_terra_flora.py
```
