# Référence Complète des Nœuds Principaux de Terra : Équations, Modèles Physiques et Logique Interne

Ce document compile l'architecture mathématique, les équations aux dérivées partielles (EDP), les schémas numériques discrets et la logique algorithmique interne des nœuds fondamentaux de **Terra (Terra 1.x / Terra 2.0)**, ainsi que leur implémentation native C++ dans notre build custom de **Blender 5.3 (Geometry Nodes)**.

---

## 1. Représentation Fondamentale d'un Terrain (Heightfield)

Dans Terra, tout terrain est modélisé par un champ scalaire 2D régulier (Heightfield) :
$$h : \Omega = [0, L_x] \times [0, L_y] \subset \mathbb{R}^2 \longrightarrow \mathbb{R}$$
discrétisé sur une grille régulière de résolution $N_x \times N_y$ d'espacement spatial $\Delta x = \frac{L_x}{N_x - 1}$ et $\Delta y = \frac{L_y}{N_y - 1}$ :
$$h_{i,j} = h(i\,\Delta x,\, j\,\Delta y), \qquad i \in \{0, \dots, N_x - 1\},\; j \in \{0, \dots, N_y - 1\}.$$

À ce champ d'élévation primaire s'ajoutent des couches physiques secondaires produites par les solveurs :
- $w_{i,j} \ge 0$ : hauteur de la colonne d'eau libre (*Water Depth*),
- $s_{i,j} \ge 0$ : sédiment en suspension dans l'eau (*Suspended Sediment*),
- $d_{i,j} \ge 0$ : dépôts meubles accumulés (*Deposits / Alluvium / Talus*),
- $e_{i,j} \ge 0$ : usure cumulée de la roche mère (*Wear / Bedrock Erosion*),
- $q_{i,j} \ge 0$ : flux hydraulique intégré ou aire de drainage (*Flow*),
- $r_{i,j} \in [0, 1]$ : résistance locale de la roche (*Rock Hardness* ; l'inverse de *Rock Softness*).

### Opérateurs Différentiels Discrets (Stencil de Horn $3\times 3$)
Pour éviter le biais directionnel des différences finies naïves à 4 voisins, les dérivées spatiales premières sont évaluées par l'opérateur isotrope de **Horn (1981)** (pondération de type Sobel normalisée) :
$$\frac{\partial h}{\partial x}\bigg|_{i,j} \approx \frac{(h_{i+1,j+1} + 2h_{i+1,j} + h_{i+1,j-1}) - (h_{i-1,j+1} + 2h_{i-1,j} + h_{i-1,j-1})}{8\,\Delta x}$$
$$\frac{\partial h}{\partial y}\bigg|_{i,j} \approx \frac{(h_{i-1,j+1} + 2h_{i,j+1} + h_{i+1,j+1}) - (h_{i-1,j-1} + 2h_{i,j-1} + h_{i+1,j-1})}{8\,\Delta y}$$

Les dérivées secondes (utilisées pour la courbure et le Laplacien) utilisent les différences centrées d'ordre 2 :
$$h_{xx} = \frac{h_{i+1,j} - 2h_{i,j} + h_{i-1,j}}{\Delta x^2}, \quad h_{yy} = \frac{h_{i,j+1} - 2h_{i,j} + h_{i,j-1}}{\Delta y^2}, \quad h_{xy} = \frac{h_{i+1,j+1} - h_{i+1,j-1} - h_{i-1,j+1} + h_{i-1,j-1}}{4\,\Delta x\,\Delta y}.$$

---

## 2. Famille 1 : Primitives Géologiques (Générateurs)

### 2.1 `Mountain` (Montagne Alpine Hybride à Amortissement de Pente)
**Logique interne :** Une simple somme de bruit de Perlin (fBm) produit des vallées aussi rugueuses que les sommets, ce qui est géologiquement irréaliste. Le nœud `Mountain` de Terra combine trois mécanismes :
1. **Onde porteuse multifractale à crêtes (*Ridged Multifractal*, Musgrave 1989)** : replie la valeur absolue du bruit cohérent $\eta(\mathbf{x}) \in [-1, 1]$ pour créer des arêtes vives :
   $$\psi(\mathbf{x}) = \left(1 - |\eta(\mathbf{x})|\right)^p, \qquad p \ge 1 \text{ (Ridge Sharpness)}.$$
2. **Amortissement d'octave par le gradient cumulé (*Derivative / Slope-Damped fBm*)** : chaque octave $k$ accumule le gradient spatial $\mathbf{g}_k$ et atténue les hautes fréquences dans les zones de forte pente ou à basse altitude :
   $$H_K(\mathbf{x}) = \sum_{k=0}^{K-1} a_k \, \frac{w_k \, \psi(f_k \mathbf{R}_k \mathbf{x} + \boldsymbol{\delta}_k)}{1 + \alpha_{\text{valley}} \|\nabla H_{k-1}(\mathbf{x})\|^2}$$
   où $f_k = f_0 \lambda^k$ ($\lambda$ = *Lacunarity*), $a_k = \text{gain}^k$ (*Roughness*), $\mathbf{R}_k$ est une matrice de rotation irrationnelle inter-octave (éliminant les alignements axiaux de grille), et $w_k = \text{clamp}(H_{k-1} \cdot \text{gain}_{\text{ridge}}, 0, 1)$ concentre le détail rocheux sur les crêtes.
3. **Enveloppe volumétrique (*Bulk / Falloff*)** : module le massif par un profil radial ou axial doux :
   $$E(\mathbf{x}) = \left(\max\left(0,\, 1 - \left\|\frac{\mathbf{x} - \mathbf{x}_0}{R}\right\|^2\right)\right)^{\gamma_{\text{bulk}}}.$$

### 2.2 `Plates` / `Voronoi` (Plaques Tectoniques & Cellules)
**Logique interne :** Partitionne le domaine selon un diagramme de Voronoï déformé par un champ de distorsion (*Domain Warp*) $\tilde{\mathbf{x}} = \mathbf{x} + A_w \mathbf{W}(\mathbf{x})$.
Pour un ensemble de germes stochastiques $\{\mathbf{p}_m\}$ dans une grille de hachage spatial :
$$d_1(\tilde{\mathbf{x}}) = \min_{m} \|\tilde{\mathbf{x}} - \mathbf{p}_m\|, \qquad d_2(\tilde{\mathbf{x}}) = \min_{m \neq m^*} \|\tilde{\mathbf{x}} - \mathbf{p}_m\|.$$
Chaque plaque $m^*$ possède une altitude basale aléatoire $z_{m^*}$ et un vecteur d'inclinaison tectonique (subduction/soulèvement) $\mathbf{t}_{m^*}$ :
$$h_{\text{plate}}(\mathbf{x}) = z_{m^*} + \mathbf{t}_{m^*} \cdot (\tilde{\mathbf{x}} - \mathbf{p}_{m^*}) + \beta_{\text{fault}} \exp\left(-\frac{(d_2 - d_1)^2}{2\sigma_{\text{fault}}^2}\right)$$
où le dernier terme modélise le bourrelet d'orogenèse ou le fossé d'effondrement (*rift*) le long de la faille $d_2 - d_1 \to 0$.

### 2.3 `Dunes` (Dunes Éoliennes Asymétriques)
**Logique interne :** Le transport éolien (saltation et avalanche sur la face sous le vent) engendre un profil asymétrique caractéristique entre le versant au vent (*windward*, pente douce $10^\circ\text{--}15^\circ$) et le versant d'avalanche (*slipface / leeward*, angle de repos du sable sec $\approx 34^\circ$).
Soit $\mathbf{d}_w = (\cos\theta_w, \sin\theta_w)$ la direction du vent dominant, $u_{\parallel} = \mathbf{x} \cdot \mathbf{d}_w$ et $u_{\perp} = \mathbf{x} \cdot \mathbf{d}_w^\perp$. La phase sinueuse des crêtes (avec défauts/bifurcations de type barchane ou transverse) s'écrit :
$$\phi(\mathbf{x}) = \text{frac}\!\left(\frac{u_{\parallel} + A_{\text{sin}} \sin(\omega_\perp u_\perp + \beta\,\eta(\mathbf{x}))}{\Lambda_{\text{dune}}}\right) \in [0, 1).$$
Le profil asymétrique continu paramétré par la position relative de crête $s \in (0.1, 0.9)$ est :
$$P(\phi; s, \gamma) = \begin{cases}
\left[\frac{1}{2}\left(1 - \cos\left(\pi \frac{\phi}{s}\right)\right)\right]^{\gamma} & \text{si } 0 \le \phi < s \quad (\text{versant au vent}), \\
\frac{1}{2}\left(1 + \cos\left(\pi \frac{\phi - s}{1 - s}\right)\right) & \text{si } s \le \phi < 1 \quad (\text{face d'avalanche}).
\end{cases}$$
Des micro-rides haute fréquence (*ripples*) sont superposées uniquement sur le versant au vent ($\phi < s$).

### 2.4 `Canyon` (Gorge Méandreuse & Plateau)
**Logique interne :** Définit l'axe sinueux principal du canyon par une courbe implicite perturbée par fBm multi-échelle :
$$D(\mathbf{x}) = \left| (\mathbf{x} - \mathbf{x}_0)\cdot \mathbf{n}_c + A_1 \eta_1(\mathbf{x}\cdot\mathbf{t}_c) + A_2 \eta_2(\mathbf{x}) \right|.$$
Le profil transversal combine un fond alluvial plat de demi-largeur $w_f$, des parois abruptes en loi de puissance d'exposant $p$ (contrôlant la verticalité des falaises) et des gradins rocheux (*stepped benches*) :
$$C(D) = \frac{\max(0, D - w_f)^p}{\max(0, D - w_f)^p + w_c^p}, \qquad h(\mathbf{x}) = h_{\text{plateau}}(\mathbf{x}) \cdot C(D(\mathbf{x})) + h_{\text{talus}}(D).$$

### 2.5 `Crater` (Cratère d'Impact / Volcanique Multi-Échelle)
**Logique interne :** Pour un cratère de centre $\mathbf{c}_k$ et de rayon de crête $R_k$, soit $\rho = \|\mathbf{x} - \mathbf{c}_k\| / R_k$ (avec perturbation radiale de bruit pour briser la circularité parfaite). Le profil géomorphologique (Melosh 1989) combine trois régimes :
- **Cavité parabolique** ($\rho < 1$) : $P_{\text{cav}}(\rho) = d_c (\rho^2 - 1)$, bornée inférieurement par un plancher plat $z_{\text{floor}}$.
- **Rempart et nappe d'éjectas** ($\rho \ge 1$) : décroissance en loi de puissance $P_{\text{rim}}(\rho) = h_{\text{rim}} \, \rho^{-\alpha_{\text{ej}}} \, e^{-(\rho - 1)/\lambda_{\text{ej}}}$ avec $\alpha_{\text{ej}} \approx 3$.
- **Piton central** (cratères complexes) : $P_{\text{peak}}(\rho) = h_{\text{peak}} \exp(-\rho^2 / \sigma_p^2)$.
La transition en $\rho = 1$ est régularisée par un opérateur `smoothmax`/`smoothmin` polynomial $C^1$ :
$$\text{smin}(a, b; k) = \frac{a + b - \sqrt{(a - b)^2 + k^2}}{2}.$$

---

## 3. Famille 2 : Solveurs d'Érosion & Simulations Physiques

### 3.1 `Erosion` / `Erosion2` (Érosion Hydraulique Couplée)
C'est le cœur de Terra. Terra combine la dynamique des fluides en eau peu profonde (*Shallow-Water Pipe Model*, Mei-Decaudin-Hu 2007 / Št'ava et al. 2008) et l'advection lagrangienne à fort pouvoir d'incision (*Downcutting*, *Rock Softness*, *Inhibition*).

#### A. Équations Physiques Continues (Saint-Venant Réduit + Exner)
1. **Continuité de la colonne d'eau** (précipitation $P$, évaporation $K_e$) :
   $$\frac{\partial w}{\partial t} + \nabla \cdot (w\,\mathbf{v}) = P(\mathbf{x}, t) - K_e \, w.$$
2. **Flux hydrostatique inter-cellules (*Virtual Pipes*)** : entre la cellule $(i,j)$ et ses voisines $n \in \{L, R, T, B\}$ (ou D8), la différence de charge piézométrique totale $H = h + d + w$ accélère le flux sortant $f^{(n)}_{i,j} \ge 0$ :
   $$f^{(n)}_{i,j}(t + \Delta t) = \max\!\left(0,\; f^{(n)}_{i,j}(t) + \Delta t \, \frac{A_{\text{pipe}} \, g}{l_n} \left(H_{i,j} - H_{n}\right)\right).$$
   **Condition de positivité stricte (conservation de la masse d'eau)** : si la somme des flux sortants excède le volume d'eau disponible dans la maille, un facteur d'échelle $K_{\text{scale}}$ est appliqué :
   $$K_{\text{scale}} = \min\!\left(1,\; \frac{w_{i,j} \, \Delta x \, \Delta y}{\Delta t \sum_{n} f^{(n)}_{i,j}}\right), \qquad f^{(n)}_{i,j} \leftarrow K_{\text{scale}} \, f^{(n)}_{i,j}.$$
3. **Champ de vitesse eulérien** :
   $$u_{i,j} = \frac{f^{(L)}_{\text{in}} - f^{(L)}_{\text{out}} + f^{(R)}_{\text{out}} - f^{(R)}_{\text{in}}}{2\,\Delta y \, \bar{w}}, \qquad v_{i,j} = \frac{f^{(B)}_{\text{in}} - f^{(B)}_{\text{out}} + f^{(T)}_{\text{out}} - f^{(T)}_{\text{in}}}{2\,\Delta x \, \bar{w}}.$$
4. **Capacité de transport sédimentaire $C$ (*Downcutting* & *Slope*)** :
   $$C_{i,j} = K_c \, \|\mathbf{v}_{i,j}\|^{\alpha_v} \, \max\!\left(\sin\theta_{\min},\, \sin\theta_{i,j}\right)^{\alpha_s} \, w_{i,j}^{\beta_{\text{dc}}}$$
   où $\theta_{i,j} = \arctan(\|\nabla(h+d)\|)$, et $\beta_{\text{dc}}$ est gouverné par le paramètre **Downcutting** de Terra : un *Downcutting* élevé amplifie la capacité de coupe dans les chenaux concentrés à fort débit ($w^{\beta_{\text{dc}}} \|\mathbf{v}\|^{\alpha_v}$), creusant des ravines fluviales profondes au lieu d'étaler l'érosion en nappe.
5. **Loi d'Érosion / Dépôt (Équation d'Exner avec *Rock Softness* & *Inhibition*)** :
   - **Inhibition du Downcutting ($I_{\text{inh}}$)** : dans Terra, les sédiments déjà déposés $d_{i,j}$ (et la charge actuelle $s_{i,j}$) freinent l'incision verticale du substrat rocheux :
     $$I_{\text{inh}}(d_{i,j}) = \exp\!\left(-\gamma_{\text{inh}} \cdot d_{i,j}\right) \in (0, 1].$$
   - **Dissolution ($C > s$)** : l'eau arrache d'abord les dépôts meubles $d$, puis attaque la roche mère $h$ proportionnellement à **Rock Softness** $\sigma_{\text{soft}} = 1 - r_{i,j}$ :
     $$\Delta_{\text{erode}} = K_s \, \sigma_{\text{soft}} \, I_{\text{inh}}(d_{i,j}) \, (C_{i,j} - s_{i,j}) \, \Delta t.$$
     $$h \leftarrow h - \Delta_{\text{bedrock}}, \quad d \leftarrow d - \Delta_{\text{loose}}, \quad s \leftarrow s + \Delta_{\text{erode}}, \quad e_{\text{wear}} \leftarrow e_{\text{wear}} + \Delta_{\text{bedrock}}.$$
   - **Sédimentation ($C \le s$)** : lorsque la vitesse chute (pied de pente, cône alluvial), l'excédent se dépose :
     $$\Delta_{\text{dep}} = K_d \, (s_{i,j} - C_{i,j}) \, \Delta t, \qquad d \leftarrow d + \Delta_{\text{dep}}, \quad s \leftarrow s - \Delta_{\text{dep}}.$$
6. **Advection semi-lagrangienne du sédiment en suspension** :
   $$s_{i,j}(t + \Delta t) = \mathcal{I}_{\text{bilin}}\!\left(s(t),\; \mathbf{x}_{i,j} - \mathbf{v}_{i,j}\,\Delta t\right)$$
   inconditionnellement stable vis-à-vis de la condition CFL !
7. **Couplage Géomécanique Interne (Stabilisation des berges)** : à chaque sous-pas, un glissement thermique léger empêche la formation de sillons d'un seul pixel de large et élargit naturellement les vallées en « V ».

#### B. Variante Hybride Gouttelettes Lagrangiennes (*Droplet / Stream Erosion*)
En complément du solveur eulérien en nappe, l'approche par gouttelettes à inertie (Beyer 2015 enrichie des lois Terra *Downcutting* & *Inhibition*) intègre la trajectoire sous-pixel $\mathbf{p}^{(k)}$ :
$$\mathbf{d}_{t+1} = \text{normalize}\!\left(\mu_{\text{inertia}} \mathbf{d}_t - (1 - \mu_{\text{inertia}}) \nabla H(\mathbf{p}_t)\right)$$
avec noyau de dépôt/érosion à rayon $R_{\text{brush}}$ distribué bilinéairement, produisant des réseaux dendritiques ultra-fins dès un faible nombre d'itérations. Notre nœud Blender 5.3 supporte **les deux moteurs** (Eulérien Shallow-Water, Lagrangien Droplet, ou Couplé Hybride) !

---

### 3.2 `Thermal` (Érosion Thermique / Éboulis & Talus)
**Logique interne :** Le gel/dégel (*frost wedging*) et la gravité fracturent la roche exposée dès que la pente locale excède l'**angle de repos critique** $\theta_c$ (*Talus Angle*, typiquement $30^\circ\text{--}42^\circ$).
Soit $T_c = \tan\theta_c$. Pour chaque cellule $(i,j)$ et ses 8 voisines $n \in \mathcal{N}_8(i,j)$ à distance $l_n \in \{\Delta x, \sqrt{\Delta x^2 + \Delta y^2}\}$ :
$$m_n = \frac{H_{i,j} - H_n}{l_n} - T_c.$$
Si $\max_{n} m_n > 0$, la hauteur excédentaire maximale $\Delta H_{\max} = \max_{n}(H_{i,j} - H_n - T_c l_n)$ est redistribuée de manière **isotrope et conservative** au prorata des excès positifs :
$$\Delta H_{i,j \to n} = \frac{1}{2} \, c_{\text{rate}} \, \sigma_{\text{soft}}(i,j) \, \Delta H_{\max} \, \frac{\max(0, m_n)}{\sum_{k \in \mathcal{N}_8} \max(0, m_k)}.$$
Le facteur $\le \frac{1}{2}$ garantit la stabilité monotone sans oscillation damier (*checkerboard instability*). La masse retirée du substrat alimente directement la carte `Talus Deposits` $d_{n}$.

---

### 3.3 `Rivers` & `Breach` (Réseau Hydrographique Global & Loi de Puissance Fluviale)
**Logique interne :** Un solveur local s'arrête dans les cuvettes topographiques (*pits / sinks*). Pour tracer des fleuves continus traversant toute la carte :
1. ** comblement / brèche par Priority-Flood (Barnes, Lehman & Mulla 2014)** : une file de priorité (min-heap, complexité $O(N \log N)$) est initialisée avec toutes les cellules de bord du domaine. Chaque cellule extraite $u$ visite ses voisines non marquées $v$ et impose une pente minimale de drainage $\varepsilon > 0$ :
   $$H_{\text{filled}}(v) = \max\!\left(H(v),\; H_{\text{filled}}(u) + \varepsilon \, l_{uv}\right).$$
   Le terrain est ainsi garanti **100 % sans puits local** !
2. **Accumulation de drainage MFD (*Multiple Flow Direction*, Freeman 1991)** : les cellules sont triées par altitude décroissante de $H_{\text{filled}}$. Chaque cellule $(i,j)$ initialise $A_{i,j} = \Delta x \Delta y \cdot P_{i,j}$ (pluie amont) et transfère son aire à toutes ses voisines aval $n$ ($H_{\text{filled}}(n) < H_{\text{filled}}(i,j)$) avec l'exposant de convergence $p \approx 1.1$ :
   $$w_{i,j \to n} = \frac{\left(\frac{H_{\text{filled}}(i,j) - H_{\text{filled}}(n)}{l_n}\right)^p}{\sum_{k \text{ aval}} \left(\frac{H_{\text{filled}}(i,j) - H_{\text{filled}}(k)}{l_k}\right)^p}, \qquad A_n \mathrel{+}= w_{i,j \to n} \, A_{i,j}.$$
3. **Incision fluviale (Loi de Stream Power, Howard & Kerby 1983)** et profil de lit mouillé :
   $$E_{\text{river}} = K_f \, A_{i,j}^m \, S_{i,j}^n, \qquad w_{\text{channel}}(A) = k_w \, A^{\beta_w} \quad (\beta_w \approx 0.5\text{, loi géométrique de Leopold- Maddock}).$$
   Les cellules où $A_{i,j} \ge A_{\text{threshold}}$ reçoivent un creusement de lit parabolique de largeur $w_{\text{channel}}(A)$ et une surface d'eau libre $z_{\text{water}}$.

---

### 3.4 `Snow` (Accumulation Orographique, Fonte Solaire & Avalanche)
**Logique interne :** Simule le manteau neigeux $S_{i,j} \ge 0$ au-dessus du relief $h_{i,j}$ en trois phases :
1. **Dépôt orographique et éolien** : dépend de la limite pluie-neige $z_{\text{snow}}$, de la pente locale et de l'exposition au vent $\mathbf{w}$ :
   $$S_{i,j}^{(0)} = S_0 \cdot \text{smoothstep}(z_{\text{snow}} - \Delta z,\, z_{\text{snow}} + \Delta z,\, h_{i,j}) \cdot \cos^{\gamma_s}\!\theta_{i,j} \cdot (1 + \kappa_w \max(0, -\mathbf{n}_{i,j}\cdot\mathbf{w})).$$
2. **Transport par avalanche (solveur d'angle critique de la neige)** : la neige fraîche ne tient pas sur les parois rocheuses raides ($\theta > \theta_{\text{snow}} \approx 38^\circ\text{--}45^\circ$). À chaque itération, pour la surface totale $Z = h + S$, seule la couche de neige disponible $S_{i,j}$ peut glisser vers les voisines aval :
   $$\Delta S_{i,j \to n} = \min\!\left(S_{i,j},\; \text{flux\_talus}(Z_{i,j}, Z_n, \tan\theta_{\text{snow}})\right) \, \frac{m_n}{\sum_k m_k}.$$
   La neige glisse ainsi le long des falaises et s'accumule naturellement dans les couloirs d'avalanche et aux pieds des cirques glaciaires !
3. **Ablation / Fonte radiative (*Melt*)** : proportionnelle à l'insolation directe $\max(0, \mathbf{n}_{Z} \cdot \mathbf{L}_{\text{sun}})$ et au gradient thermique adiabatique d'altitude :
   $$M_{i,j} = K_{\text{melt}} \left[\alpha_{\text{sun}} \max(0, \mathbf{n}_Z \cdot \mathbf{L}_{\text{sun}}) + \alpha_{\text{temp}} \max(0, z_{\text{melt}} - h_{i,j})\right], \qquad S_{i,j} \leftarrow \max(0, S_{i,j} - M_{i,j}).$$

---

### 3.5 `Coast` / `Sea` (Érosion Littorale, Plateforme d'Abrasion & Plages)
**Logique interne :** Autour du niveau marin $z_{\text{sea}}$ et d'une zone d'action des vagues $\Delta z_{\text{wave}}$ :
1. **Plateforme d'abrasion marine & sapement de falaise** : dans la bande $[z_{\text{sea}} - \Delta z_{\text{wave}},\, z_{\text{sea}} + h_{\text{cliff}}]$, l'énergie des vagues aplanit le profil vers une pente d'équilibre côtière faible au niveau $z_{\text{sea}}$ tout en raidissant le pied de falaise amont.
2. **Dépôt sableux de plage (*Beach Wedge*)** : dépose un prisme sédimentaire doux sur les pentes modérées proches de $z_{\text{sea}}$, modulé par la concavité du trait de côte (les baies accumulent le sable, les caps rocheux sont érodés !).
3. **Sorties dédiées** : `Water Depth` $\max(0, z_{\text{sea}} - h)$, `Shoreline Mask` $\exp(-|h - z_{\text{sea}}| / \sigma_{\text{shore}})$, `Beach Mask`, `Underwater Mask`.

---

## 4. Famille 3 : LookDev & Formations de Surface

### 4.1 `Terrace` (Terrasses Géologiques Modulées)
**Logique interne :** Quantifie l'altitude normalisée $\hat{h} \in [0, 1]$ en $N_t$ paliers, avec perturbation spatiale optionnelle $m(\mathbf{x})$ (pour briser l'horizontalité artificielle) :
$$u = N_t \left(\hat{h} + A_m m(\mathbf{x})\right), \qquad k = \lfloor u \rfloor, \qquad f = u - k \in [0, 1).$$
Une courbe en S paramétrée par la netteté $s \in [0, 1)$ (*Sharpness*) contrôle le ratio entre le replat horizontal et l'escarpement (*riser*) :
$$\tau(f; s) = \begin{cases}
\frac{1}{2}\left(\frac{2f}{1}\right)^{\frac{1}{1 - s}} & \text{ou transition polynomiale condensée sur } [0.5(1-s),\, 1 - 0.5(1-s)]
\end{cases}$$
Plus précisément, avec une zone d'escarpement de largeur $w = \max(10^{-3}, 1 - s)$ centrée en $0.5$ :
$$g(f; s) = \text{smoothstep}\!\left(\frac{1 - w}{2},\, \frac{1 + w}{2},\, f\right), \qquad \hat{h}_{\text{terrace}} = \frac{k + g(f; s)}{N_t} - A_m m(\mathbf{x}).$$
L'effet est mélangé selon un masque de pente afin de préserver les plaines et les pics acérés.

### 4.2 `Stratify` / `Sandstone` (Strates Sédimentaires Inclinées 3D)
**Logique interne :** Dans la nature, les couches sédimentaires suivent un plan géologique 3D défini par son **azimut (*Strike*)** $\phi$ et son **pendage (*Dip*)** $\theta_{\text{dip}}$, plissé par la tectonique $\psi_{\text{fold}}(\mathbf{x})$ :
$$\zeta(\mathbf{x}, h) = h \cos\theta_{\text{dip}} + (x \cos\phi + y \sin\phi)\sin\theta_{\text{dip}} + A_{\text{fold}} \psi_{\text{fold}}(\mathbf{x}).$$
Une fonction de dureté multi-couches $R(\zeta)$ superpose des bancs rocheux durs et des joints marneux tendres d'épaisseurs irrégulières (via une somme harmonique phasée par hachage déterministe de l'indice de strate $\lfloor \zeta / \Delta\zeta \rfloor$) :
$$R(\zeta) \in [-1, 1], \qquad h'(\mathbf{x}) = h(\mathbf{x}) + A_{\text{strata}} \, R(\zeta(\mathbf{x}, h)) \, \text{smoothstep}(s_{\min}, s_{\max}, \|\nabla h\|).$$
Crucialement, la pondération par $\|\nabla h\|$ garantit que les strates n'affleurent que sur les **versants rocheux dénudés** et restent enfouies sous les sédiments de fond de vallée, exactement comme dans Terra ! De plus, $R(\zeta)$ est exporté en tant que `Hardness` pour piloter directement `Erosion` !

### 4.3 `Alluvium` / `Debris` (Cônes de Déjection & Remplissage Alluvial)
**Logique interne :** Extrait les matériaux issus des fortes pentes amont (sources $S_{\text{src}} = \text{smoothstep}(\theta_1, \theta_2, \theta)$) et les transporte en aval par diffusion anisotrope dirigée selon $-\nabla h$ avec capacité décroissante, comblant les talwegs étroits et formant des tabliers détritiques (*aprons*) coalescents au débouché des ravins.

---

## 5. Famille 4 : Ajustements, Combinaisons & Déformations

### 5.1 `Combine` (Fusion Géomorphologique de Terrains)
**Logique interne :** Combine deux champs de hauteur $A$ et $B$ selon un facteur $t = \text{Ratio} \cdot M(\mathbf{x}) \in [0, 1]$ :
- **Blend (Mix)** : $(1 - t) A + t B$
- **Add / Subtract** : $A \pm t B$
- **Max (Union géologique avec lissage optionnel $k$)** : $\text{smax}(A, t B; k) = \frac{A + tB + \sqrt{(A - tB)^2 + k^2}}{2}$
- **Min (Intersection)** : $\text{smin}(A, t B; k)$
- **Multiply** : $(1 - t) A + t (A \cdot B / H_{\text{ref}})$
- **Screen** : $H_{\text{ref}} \left(1 - (1 - A/H_{\text{ref}})(1 - t B/H_{\text{ref}})\right)$
- **Overlay** : contraste conditionnel autour de $0.5 H_{\text{ref}}$
- **Difference** : $|A - t B|$
- **Divide / Power** : division sécurisée $A / \max(\varepsilon, B)$ et élévation $(A/H_{\text{ref}})^{\max(\varepsilon, B)}$.

### 5.2 `Warp` & `Directional Warp` (Distorsion de Domaine sur Grille)
**Logique interne :** Au lieu de déplacer les sommets XY du maillage (ce qui créerait des auto-intersections et des triangles dégénérés !), Terra rééchantillonne le champ de hauteur dans l'espace domaine :
$$h'(\mathbf{x}) = \mathcal{I}_{\text{Catmull-Rom}}\!\left(h,\; \mathbf{x} + \mathbf{W}(\mathbf{x})\right).$$
- **Vector / Curl Warp** : $\mathbf{W}(\mathbf{x}) = A_w (\eta_x(\mathbf{x}),\, \eta_y(\mathbf{x}))$ itéré sur $N_{\text{iter}}$ passes successives.
- **Directional Warp** : déplace le terrain selon un vecteur directeur $\mathbf{d}_\theta$ proportionnellement à l'intensité d'un bruit ou de la hauteur locale : $\mathbf{W}(\mathbf{x}) = A_w \, \eta(\mathbf{x}) \, \mathbf{d}_\theta$.
- **Interpolation Bicubique Catmull-Rom** : conserve la finesse des crêtes sans le flou d'une interpolation bilinéaire répétée :
  $$w_{-1}(t) = \tfrac{1}{2}(-t + 2t^2 - t^3),\; w_0(t) = \tfrac{1}{2}(2 - 5t^2 + 3t^3),\; w_1(t) = \tfrac{1}{2}(t + 4t^2 - 3t^3),\; w_2(t) = \tfrac{1}{2}(-t^2 + t^3).$$

### 5.3 `Filter` (Blur, Sharpen, Autolevel, Equalize, Clamp, Bias/Gain, Shaper)
- **Gaussian Blur Séparable ($O(N \cdot R)$)** : convolution 1D horizontale suivie d'une convolution 1D verticale par noyau gaussien $G(k) = \frac{1}{\sqrt{2\pi}\sigma} e^{-k^2/(2\sigma^2)}$ avec conditions aux bords miroir/clamp.
- **Sharpen (Unsharp Terrain Mask)** : $h' = h + \alpha (h - G_\sigma * h)$, accentue les lignes de crête.
- **Autolevel** : normalisation affine $h' = H_{\text{target}} \frac{h - h_{\min}}{\max(\varepsilon, h_{\max} - h_{\min})}$.
- **Equalize (Égalisation d'Histogramme)** : projette $h$ sur sa fonction de répartition empirique (CDF à 1024 classes) $F_h(h(\mathbf{x}))$, mélangée avec l'original.
- **Smooth Clamp** : écrêtage doux $C^1$ entre $[z_{\min}, z_{\max}]$.
- **Bias & Gain de Schlick (1994)** :
  $$\text{Bias}(x, b) = \frac{x}{\left(\frac{1}{b} - 2\right)(1 - x) + 1}, \qquad \text{Gain}(x, g) = \begin{cases} \frac{1}{2}\text{Bias}(2x, g) & x < 0.5 \\ 1 - \frac{1}{2}\text{Bias}(2 - 2x, g) & x \ge 0.5 \end{cases}.$$

---

## 6. Famille 5 : Derive, Masques Géomorphométriques & `TextureBase`

### 6.1 `Slope`, `Aspect` & `Altitude`
À partir du gradient de Horn $(p, q) = \left(\frac{\partial h}{\partial x}, \frac{\partial h}{\partial y}\right)$ :
- **Pente (*Slope*)** : $\theta = \arctan\!\left(\sqrt{p^2 + q^2}\right) \in [0, \frac{\pi}{2})$. Le masque sélectionne une plage $[\theta_{\min}, \theta_{\max}]$ avec adoucissement `Falloff`.
- **Orientation (*Aspect*)** : $\alpha = \text{atan2}(q, p) \in [-\pi, \pi]$, comparé à un azimut cible $\alpha_0$ par $\frac{1}{2}(1 + \cos(\alpha - \alpha_0))$ pondéré par $\sin\theta$ (évite le bruit d'azimut sur terrain plat).
- **Altitude** : sélection normalisée ou absolue $[z_{\min}, z_{\max}]$ avec perturbation fractale optionnelle de la ligne d'altitude.

### 6.2 `Curvature` & `Protrusion`
À partir de $(p, q, h_{xx}, h_{yy}, h_{xy})$ :
- **Courbure Moyenne (*Mean Curvature* $H$)** :
  $$H = -\frac{(1 + q^2)h_{xx} - 2pq\,h_{xy} + (1 + p^2)h_{yy}}{2(1 + p^2 + q^2)^{3/2}}$$
  (signée de sorte que $H > 0$ sur les crêtes convexes et $H < 0$ dans les talwegs concaves).
- **Courbure de Profil (*Vertical / Profile Curvature*)** (accélération/décélération de l'écoulement gravitaire) :
  $$\kappa_v = -\frac{p^2 h_{xx} + 2pq\,h_{xy} + q^2 h_{yy}}{(p^2 + q^2)(1 + p^2 + q^2)^{3/2}}.$$
- **Courbure Tangentielle / Planforme (*Horizontal Curvature*)** (convergence/divergence des lignes de flux) :
  $$\kappa_h = -\frac{q^2 h_{xx} - 2pq\,h_{xy} + p^2 h_{yy}}{(p^2 + q^2)(1 + p^2 + q^2)^{1/2}}.$$
- **Protrusion Multi-Échelle** : différence multi-bandes ( pyramide DoG — *Difference of Gaussians* ) $\sum_{k} w_k \max(0, h - G_{\sigma_k} * h)$, isolant les affleurements rocheux saillants indépendamment de la pente globale.

### 6.3 `TextureBase`, `Soil` & `Exposure / AO`
Le nœud signature `TextureBase` de Terra génère une carte scalaire richement structurée destinée à être envoyée dans une ColorRamp (*BiomeMap* / *CLUTer*) pour texturer instantanément un paysage photoréaliste :
1. **Carte de Sol (`Soil`)** : simulation rapide de reptation pédologique (*soil creep*) initialisée uniformément puis relaxée vers les concavités et faibles pentes :
   $$S^{(t+1)}_{i,j} = S^{(t)}_{i,j} + \kappa_{\text{creep}} \sum_{n \in \mathcal{N}_8} \text{flux\_pente}(h, S^{(t)})$$
   pondérée négativement par la convexité locale.
2. **Occlusion Ambiante d'Horizon (`Horizon AO`)** : lance $N_{\text{dir}}$ rayons azimutaux $\mathbf{d}_m$ sur la grille de hauteur pour mesurer l'angle d'élévation maximal de l'horizon $\gamma_m$ :
   $$\gamma_m(i,j) = \max_{1 \le k \le K_{\text{steps}}} \arctan\!\left(\frac{h(\mathbf{x}_{i,j} + k\,\delta\,\mathbf{d}_m) - h_{i,j}}{k\,\delta}\right), \qquad \text{AO}_{i,j} = 1 - \frac{1}{N_{\text{dir}}} \sum_{m=1}^{N_{\text{dir}}} \sin^2(\max(0, \gamma_m)).$$
3. **Synthèse `TextureBase`** : fusionne la décomposition spectrale multi-octave du relief $(h - G_{\sigma_k} * h)$, la carte `Soil`, la courbure fine et l'exposition d'horizon :
   $$T_{\text{base}} = \text{clamp}_{[0,1]}\!\left(w_{\text{alt}}\hat{h} + w_{\text{detail}}\sum_k \beta_k (h - G_{\sigma_k}*h) + w_{\text{soil}} S + w_{\text{ao}} \text{AO} - w_{\text{slope}}\sin\theta\right).$$
   Branchée dans un nœud `Color Ramp` du Shader Editor de Blender, cette sortie unique reproduit fidèlement le workflow `TextureBase -> BiomeMap` de Terra !

