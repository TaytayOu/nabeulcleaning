# Optimisation de la collecte des déchets — Nabeul

Adaptation du Problème du Postier Chinois (Chinese Postman Problem) au ramassage des déchets dans la ville de Nabeul, Tunisie.

Le projet calcule le circuit optimal qu'un camion poubelle doit parcourir pour couvrir chaque rue de la ville au moins une fois, en minimisant la distance totale et le coût d'exploitation. Le réseau routier est orienté (sens uniques respectés), les données viennent d'OpenStreetMap via `osmnx`, et les algorithmes tournent sur `networkx`.

Une carte interactive Leaflet permet de visualiser les circuits en temps réel, avec une couleur par véhicule et les zones prioritaires (marchés, mosquées) mises en évidence.

---

## Résultats sur Nabeul Centre

| Scénario | Véhicules | Distance | Doublons | Temps | Coût |
|---|---|---|---|---|---|
| 1 — Référence | 1 | 654 km | 2.0% | 43.6 h | 1 030 DT |
| 2 — Zones prioritaires | 1 | 689 km | 3.9% | 45.9 h | 1 075 DT |
| 3 — Flotte optimisée | 7 | 778 km | 3.0% | 9.3 h | 2 288 DT |

Le scénario 2 dégage les abords des marchés et mosquées en **11.3 h**, avant la fin de matinée.
Couverture : **8 030 / 8 030 rues** dans les 3 scénarios (0 rue manquante).

---

## Architecture

```
nabeul_dechets/
├── api.py                  # Serveur Flask — API GeoJSON pour la carte interactive
├── demo.py                 # Point d'entrée CLI — lance les 3 scénarios
├── requirements.txt
├── frontend/
│   └── index.html          # Carte Leaflet interactive
└── src/
    ├── algorithmes.py      # Postier chinois orienté (ne pas modifier)
    ├── graphe.py           # Zones OSM de Nabeul + POI
    ├── cout.py             # Coûts en DT, vitesse 15 km/h
    ├── scenarios.py        # 3 scénarios de collecte
    ├── visualisation.py    # Export cartes PNG
    └── affichage.py        # Terminal + tableau comparatif
```

Le cœur algorithmique (`algorithmes.py`) est réutilisé sans modification depuis le projet ERO1 Montréal.

---

## Installation

```bash
git clone https://github.com/TaytayOu/nabeulcleaning
cd nabeulcleaning
pip install -r requirements.txt
```

---

## Utilisation

### Interface web interactive

```bash
python3 api.py
# Ouvrir http://localhost:5000
```

La carte permet de choisir la zone, le scénario et un temps cible optionnel. Le calcul tourne côté serveur et les résultats s'affichent sur la carte OpenStreetMap de Nabeul.

### Ligne de commande

```bash
# Scénario 1, 2, 3 sur Nabeul centre
python3 demo.py nabeul_centre

# Avec export des cartes PNG
python3 demo.py nabeul_centre --visu

# Avec temps cible (dimensionne la flotte pour finir en 6h)
python3 demo.py nabeul_centre 6

# Toutes les zones
python3 demo.py
```

---

## Les 3 scénarios

**Scénario 1 — Référence**
Un seul camion parcourt toutes les rues au coût minimal. Sert de baseline pour comparer les autres scénarios. Indicateur clé : coût total (DT).

**Scénario 2 — Zones prioritaires**
Même camion, mais les rues autour des marchés, mosquées et hôpitaux (300 m de rayon) sont traitées en premier. Justification : forte production de déchets tôt le matin aux abords des marchés, et passages obligés pour les fidèles à l'heure de la prière. Indicateur clé : heure à laquelle les zones prioritaires sont dégagées.

**Scénario 3 — Flotte multi-véhicules**
Le quartier est découpé en zones géographiques, un camion par zone. Sans temps cible : meilleur rapport coût × temps. Avec temps cible : flotte minimale pour finir dans le délai demandé. Indicateur clé : temps total de couverture.

---

## Zones disponibles

| Zone | Description | Réseau |
|---|---|---|
| `nabeul_centre` | Centre-ville et délégation de Nabeul | 641 km, 8 030 rues |
| `dar_chaabane` | Dar Chaabane El Fehri | 159 km, 3 322 rues |
| `beni_khiar` | Beni Khiar | 138 km, 2 276 rues |

---

## Modèle de coût

```python
COUT_FIXE_PAR_VEHICULE = 200.0   # DT/jour (carburant + amortissement)
COUT_PAR_KM            = 0.8     # DT/km
COUT_HORAIRE_NORMAL    = 5.0     # DT/h (conducteur + 2 ramasseurs)
COUT_HORAIRE_SUP       = 7.5     # DT/h au-delà de 8h
VITESSE_KMH            = 15.0    # km/h (arrêts inclus)
```

Ces valeurs sont des estimations à calibrer avec les données réelles de la municipalité de Nabeul.

---

## Points d'intérêt prioritaires

Le scénario 2 cible les types OSM suivants dans un rayon de 300 m :

| Tag OSM | Type | Justification |
|---|---|---|
| `amenity=marketplace` | Marché | Pic de déchets tôt le matin |
| `amenity=hospital` / `clinic` | Hôpital | Hygiène critique |
| `amenity=school` | École | Passage élèves le matin |
| `place_of_worship` + `religion=muslim` | Mosquée | Afflux aux heures de prière |
| `amenity=restaurant` | Restaurant | Production journalière élevée |

---

## Algorithme

Le circuit optimal est calculé par le **Postier Chinois Orienté** :

1. Construction du graphe orienté depuis OSM (sens uniques respectés, double sens = deux arêtes opposées)
2. Calcul du déséquilibre de chaque nœud (sorties − entrées)
3. Dijkstra entre nœuds déséquilibrés pour trouver les chemins de rééquilibrage
4. Flot de coût minimum pour choisir les arêtes à dupliquer
5. Circuit eulérien sur le graphe augmenté

Sur `nabeul_centre` (8 030 arêtes orientées), le taux de doublon est de **2%** — proche du minimum théorique pour ce réseau.

---

## Données

Les données routières et les POI proviennent d'**OpenStreetMap** via `osmnx`. Le premier téléchargement est mis en cache localement dans `sectors/<zone>/graphe.pkl` pour les exécutions suivantes.

**Note :** Le réseau OSM de Nabeul est moins dense que Montréal et certaines rues de médina peuvent manquer. Utiliser `network_type="all"` pour inclure les passages piétons si les ramasseurs les empruntent à pied.

---

## Basé sur

Projet ERO1 — Déneigement de Montréal (Postier Chinois Orienté sur graphe OSM).
Algorithme identique, adapté au contexte de la collecte des déchets en Tunisie.
