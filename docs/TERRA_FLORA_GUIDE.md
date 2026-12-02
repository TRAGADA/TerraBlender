# Terra Flora & Scientific Ecology — Guide Technique (Branche `terra-flora`)

> **11 nouveaux nœuds natifs C++ Geometry Nodes** pour la génération procédurale de végétation (qualité close-up & multi-LOD) et le scattering écologique scientifiquement fondé.

---

## 1. Architecture : Le Squelette Botanique (`BotanicalSkeleton`)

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

## 2. Catalogue des 9 Nœuds Flora (`Shift+A > Terra > 7. Flora (Procedural Plants)`)

1. **`Terra Flora Plant`** (`GeometryNodeTerraFloraPlant`) — Compositeur 1-clic avec 8 espèces préconfigurées (*Oak*, *Alpine Spruce*, *Scots Pine*, *Weeping Birch*, *Woodland Fern*, *Meadow Grass Tuft*, *Alpine Shrub*, *Climbing Ivy*). Sort `Geometry`, `Wood Mesh`, `Foliage` (instances GPU) et `Skeleton`.
2. **`Terra Flora Stem`** (`GeometryNodeTerraFloraStem`) — Génère les tiges primaires d'ordre 0 (*Single Trunk*, *Multi-Stem Coppice*, *Grass / Herb Tuft*, *Rosette*) par intégration RK2 avec tropismes et bruit 3D `BLI_noise`.
3. **`Terra Flora Branch`** (`GeometryNodeTerraFloraBranch`) — Ramification hiérarchique chaînable (`Order Filter = -1` sélectionne automatiquement l'ordre courant maximal). Supporte les 5 phyllotaxies (*Spiral 137.5°*, *Distichous*, *Decussate*, *Whorled*, *Sympodial*) et 7 enveloppes de couronne Weber-Penn.
4. **`Terra Flora Space Colonizer`** (`GeometryNodeTerraFloraSpaceColonizer`) — Algorithme de Runions et al. (2007) accéléré par `KDTreeNew<float3>` et `bke::bvh::Tree`. 3 modes : *Crown Volume* (ellipsoïde ou intérieur d'un maillage cible), *Surface Climb* (lierre/racines adhérant à un mur, rocher ou tronc), *Custom Attractor Points*.
5. **`Terra Flora Physics`** (`GeometryNodeTerraFloraPhysics`) —
   - Passe 1 : Voxelisation d'ombre 3D (Palubicki et al. 2009) & élagage naturel (*cladoptose*) des rameaux intérieurs sombres.
   - Passe 2 : Allométrie vasculaire post-ordre **Pipe Model / Loi de Da Vinci** ($r_{\text{parent}}^\alpha = \sum r_i^\alpha$, $\alpha \in [2.0, 2.5]$) + empattement racinaire exponentiel.
   - Passe 3 : Flexion élastique de poutre d'**Euler-Bernoulli** ($\propto 1/r^4$) + vent dominant statique, avec ré-ancrage top-down des branches filles.
6. **`Terra Flora Mesher`** (`GeometryNodeTerraFloraMesher`) — Mailleur tubulaire adaptatif par RMF (zéro vrillage Frenet) avec :
   - Subdivision longitudinale **Catmull-Rom** & boost radial en Hero LOD (`LOD < 0.30`) pour le close-up.
   - Contreforts racinaires cannelés (*root buttress lobes*), soudures de collets (*branch collar blending*) et relief d'écorce 3D périodique sans couture UV.
   - Modes *Flat Ribbon* (graminées) et *Elliptical Frond* (fougères/palmiers).
   - UV continus `uv_map` sur `AttrDomain::Corner` sans couture.
7. **`Terra Flora Leaf / Organ`** (`GeometryNodeTerraFloraLeaf`) — Générateur d'organes botaniques 3D close-up : *Broadleaf (Serrated)*, *Lobed Oak*, *Palmate Maple/Ivy*, *Compound Pinnate*, *Conifer Needle Shoot* (rameau 3D portant 30–60 aiguilles individuelles), *Grass Blade*, *Flower Blossom*.
8. **`Terra Flora Foliage`** (`GeometryNodeTerraFloraFoliage`) — Distribution phyllotactique sur le squelette avec alignement phototropique du limbe vers le ciel (ou normale de surface pour le lierre), instancing GPU natif (avec `flora_leaf_id`, `flora_age`, `flora_hash`, `flora_light`) et option *Realize Geometry*.
9. **`Terra Flora Wind`** (`GeometryNodeTerraFloraWind`) — Solveur harmonique couplé 3 niveaux (balancement lent du tronc, oscillation déphasée des charpentières via `flora_hash`, tremblement haute fréquence des feuilles) + champ de rafales Perlin advecté.

---

## 3. Catalogue des 2 Nœuds Écologie Scientifique (`Shift+A > Terra > 8. Ecology (Scientific Scatter)`)

10. **`Terra Ecology Map`** (`GeometryNodeTerraEcology`) — Calcule sur tout terrain Terra :
    - **TWI multi-flux FD8** (Beven & Kirkby 1979) : $\text{TWI} = \ln(a / \tan\beta)$.
    - **Température locale** : gradient adiabatique ($-0.65^\circ\text{C}/100\text{m}$) + asymétrie solaire **Adret / Ubac**.
    - **Indice d'aridité de Holdridge** : $R_{\text{ETP}} = (58.93 \cdot T_{\text{bio}}) / P_{\text{ann}}$.
    - **Treeline de Körner & Paulsen (2004)** : isotherme $6.4^\circ\text{C}$.
    - **Triangle CSR de Grime (1977)** : `terra_csr_c`, `terra_csr_s`, `terra_csr_r`.
    - **Lithologie & Talus de Carson (1977)** : 5 roches-mères (Granite acide, Calcaire alcalin, Basalte fertile, Grès oligotrophe, Schiste instable) → `terra_soil_ph`, `terra_fertility`, `terra_talus_instability`.
11. **`Terra Eco Scatter`** (`GeometryNodeTerraEcoScatter`) — Scattering écologique multi-strates :
    - Courbes de réponse gaussiennes (Température, pH, TWI, Exposition Adret/Ubac, stratégie CSR, Treeline).
    - **Stratification lumineuse de Beer-Lambert** (Monsi & Saeki 1953) : $I(z) = I_0 e^{-k \cdot \text{LAI}(z)}$ calculée par `KDTreeNew` depuis l'entrée `Overstory Canopy` (alimentée par la sortie `Canopy Points` de la strate supérieure !).
    - Compétition spatiale asymétrique (hash grid Poisson dépendant de l'échelle) + nanification *Krummholz* aux marges écologiques (`Stress Stunting`).
    - Sélection aléatoire automatique multi-variantes si `Plant Geometry` contient plusieurs instances/collections.

---

## 4. Vérification Automatisée

```powershell
.\build_windows_x64_vc17_Release\bin\blender.exe -b --python-exit-code 1 --python tests\verify_terra_flora.py
```
