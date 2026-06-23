import os
import pickle
import networkx as nx
import osmnx as ox

QUARTIERS = {
    "nabeul_centre": "Nabeul, Nabeul Governorate, Tunisia",
    "dar_chaabane":  "Dar Chaabane El Fehri, Nabeul, Tunisia",
    "beni_khiar":    "Beni Khiar, Nabeul, Tunisia",
}

BBOX_SECOURS = {
    "nabeul_centre": (10.710, 36.445, 10.740, 36.466),
    "dar_chaabane":  (10.720, 36.450, 10.760, 36.480),
    "beni_khiar":    (10.730, 36.470, 10.775, 36.505),
}

DOSSIER_CACHE = os.path.join(os.path.dirname(os.path.dirname(__file__)), "sectors")


def telecharger_graphe(nom_quartier):
    """telecharge le reseau routier OSM d'une zone de Nabeul (ou le recharge
    depuis le cache si on l'a deja telecharge une fois). essaie d'abord par
    nom OSM, puis par bounding box GPS si le nom echoue"""
    n_chemin_cache = os.path.join(DOSSIER_CACHE, nom_quartier, "graphe.pkl")
    os.makedirs(os.path.dirname(n_chemin_cache), exist_ok=True)

    if os.path.exists(n_chemin_cache):
        print("  [cache] " + nom_quartier)
        n_fichier = open(n_chemin_cache, "rb")
        n_graphe = pickle.load(n_fichier)
        n_fichier.close()
        return n_graphe

    print("  [OSM] Telechargement " + nom_quartier + "...")
    n_graphe = None

    try:
        n_graphe = ox.graph_from_place(QUARTIERS[nom_quartier], network_type="drive")
        print("  [OSM] Telecharge par nom OSM")
    except Exception:
        print("  [OSM] Nom OSM echoue, tentative par bounding box...")
        try:
            n_bbox = BBOX_SECOURS[nom_quartier]
            n_graphe = ox.graph_from_bbox(bbox=n_bbox, network_type="drive")
            print("  [OSM] Telecharge par bounding box GPS")
        except Exception as n_err:
            print("  [OSM] Erreur bounding box : " + str(n_err))
            return None

    n_fichier = open(n_chemin_cache, "wb")
    pickle.dump(n_graphe, n_fichier)
    n_fichier.close()
    return n_graphe


def preparer_graphe_oriente(G):
    """transforme le graphe OSM en un graphe oriente qui respecte le sens
    des rues : une rue a sens unique devient une seule fleche, une rue a
    double sens devient deux fleches opposees. on ne garde que la plus grande
    composante fortement connexe pour garantir qu'un circuit eulerien existe"""
    n_D = nx.DiGraph()
    n_D.add_nodes_from(G.nodes(data=True))

    n_aretes = list(G.edges(data=True))
    n_index = 0
    while n_index < len(n_aretes):
        n_u, n_v, n_data = n_aretes[n_index]
        n_longueur = float(n_data.get("length", 1.0))
        n_type_rue = n_data.get("highway", "residential")
        if isinstance(n_type_rue, list):
            n_type_rue = n_type_rue[0]

        if not n_D.has_edge(n_u, n_v):
            n_D.add_edge(n_u, n_v, length=n_longueur, highway=n_type_rue)
        elif n_D[n_u][n_v]["length"] > n_longueur:
            n_D[n_u][n_v]["length"] = n_longueur
            n_D[n_u][n_v]["highway"] = n_type_rue

        n_index += 1

    n_composantes = list(nx.strongly_connected_components(n_D))
    n_plus_grande = max(n_composantes, key=len)
    return n_D.subgraph(n_plus_grande).copy()


def stats_graphe(G, nom=""):
    """affiche le nombre d'intersections, de rues et la longueur totale"""
    n_nb_noeuds = G.number_of_nodes()
    n_nb_aretes = G.number_of_edges()

    n_distance = 0.0
    n_aretes = list(G.edges(data=True))
    n_index = 0
    while n_index < len(n_aretes):
        n_u, n_v, n_d = n_aretes[n_index]
        n_distance += n_d["length"]
        n_index += 1
    n_distance_km = n_distance / 1000.0

    print("  " + nom + ": " + str(n_nb_noeuds) + " intersections, "
          + str(n_nb_aretes) + " rues, " + str(round(n_distance_km, 1)) + " km")


def recuperer_pois(nom_quartier):
    """recupere les points d'interet prioritaires de la zone via OSM :
    marches, hopitaux, ecoles, mosquees, restaurants. utilise le cache
    si disponible. renvoie une liste de tuples (lat, lon, type_poi)"""
    n_chemin_cache = os.path.join(DOSSIER_CACHE, nom_quartier, "pois.pkl")
    os.makedirs(os.path.dirname(n_chemin_cache), exist_ok=True)

    if os.path.exists(n_chemin_cache):
        n_fichier = open(n_chemin_cache, "rb")
        n_pois = pickle.load(n_fichier)
        n_fichier.close()
        return n_pois

    n_tags_amenity = {
        "amenity": ["marketplace", "market", "hospital", "clinic",
                    "school", "restaurant"],
        "place_of_worship": True,
    }

    n_points = []

    try:
        n_bbox = BBOX_SECOURS[nom_quartier]
        n_lieux = ox.features_from_bbox(bbox=n_bbox, tags={"amenity": True})

        n_lignes = list(n_lieux.iterrows())
        n_index = 0
        while n_index < len(n_lignes):
            n_idx, n_lieu = n_lignes[n_index]
            try:
                n_type = str(n_lieu.get("amenity", "inconnu"))
                n_centre = n_lieu.geometry.centroid
                n_points.append((n_centre.y, n_centre.x, n_type))
            except Exception:
                pass
            n_index += 1

        n_lieux_worship = ox.features_from_bbox(
            bbox=n_bbox,
            tags={"place_of_worship": True, "religion": "muslim"}
        )
        n_lignes_w = list(n_lieux_worship.iterrows())
        n_index = 0
        while n_index < len(n_lignes_w):
            n_idx, n_lieu = n_lignes_w[n_index]
            try:
                n_centre = n_lieu.geometry.centroid
                n_points.append((n_centre.y, n_centre.x, "mosque"))
            except Exception:
                pass
            n_index += 1

    except Exception as n_err:
        print("  [POI] Erreur : " + str(n_err))

    n_fichier = open(n_chemin_cache, "wb")
    pickle.dump(n_points, n_fichier)
    n_fichier.close()
    return n_points
