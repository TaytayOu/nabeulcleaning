#!/usr/bin/env python3
"""
Test du graphe OSM pour Nabeul.
Lance avec : python3 test_osm_nabeul.py

Verifie :
  1. Telechargement OSM (par nom, puis par bbox si echec)
  2. Connexite forte (necessaire pour le postier chinois oriente)
  3. Types de rues presentes dans le graphe
  4. Presence de POI (marches, mosquees, hopitaux...)
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import osmnx as ox
import networkx as nx

ZONES = {
    "nabeul_centre": {
        "place": "Nabeul, Nabeul Governorate, Tunisia",
        "bbox":  (10.710, 36.445, 10.740, 36.466),
    },
    "dar_chaabane": {
        "place": "Dar Chaabane El Fehri, Nabeul, Tunisia",
        "bbox":  (10.720, 36.450, 10.760, 36.480),
    },
    "beni_khiar": {
        "place": "Beni Khiar, Nabeul, Tunisia",
        "bbox":  (10.730, 36.470, 10.775, 36.505),
    },
}


def tester_zone(nom, infos):
    print("\n" + "=" * 55)
    print("  Zone : " + nom)
    print("=" * 55)

    n_graphe = None

    print("  [1/2] Tentative par nom OSM...")
    try:
        n_graphe = ox.graph_from_place(infos["place"], network_type="drive")
        print("        OK (nom OSM fonctionne)")
    except Exception as n_err:
        print("        Echec : " + str(n_err))
        print("  [2/2] Tentative par bounding box GPS...")
        try:
            n_graphe = ox.graph_from_bbox(bbox=infos["bbox"], network_type="drive")
            print("        OK (bounding box fonctionne)")
            print("        => Utiliser graph_from_bbox pour cette zone")
        except Exception as n_err2:
            print("        Echec : " + str(n_err2))
            return None

    n_nb_noeuds = n_graphe.number_of_nodes()
    n_nb_rues   = n_graphe.number_of_edges()
    n_dist      = 0.0
    n_aretes    = list(n_graphe.edges(data=True))
    n_i         = 0
    while n_i < len(n_aretes):
        n_u, n_v, n_d = n_aretes[n_i]
        n_dist += n_d.get("length", 0)
        n_i += 1
    n_dist_km = n_dist / 1000.0

    print("\n  Noeuds : " + str(n_nb_noeuds))
    print("  Rues   : " + str(n_nb_rues))
    print("  Reseau : " + str(round(n_dist_km, 1)) + " km")

    print("\n  --- Connexite ---")
    n_comps_faibles = list(nx.weakly_connected_components(n_graphe))
    n_comps_fortes  = list(nx.strongly_connected_components(n_graphe))
    n_pg_faible     = max(n_comps_faibles, key=len)
    n_pg_forte      = max(n_comps_fortes,  key=len)
    n_pct_faible    = len(n_pg_faible) * 100 // n_nb_noeuds
    n_pct_forte     = len(n_pg_forte)  * 100 // n_nb_noeuds

    print("  Composantes faiblement connexes  : " + str(len(n_comps_faibles)))
    print("  Composantes fortement connexes   : " + str(len(n_comps_fortes)))
    print("  Plus grande (faible) : " + str(len(n_pg_faible))
          + " noeuds (" + str(n_pct_faible) + "%)")
    print("  Plus grande (forte)  : " + str(len(n_pg_forte))
          + " noeuds (" + str(n_pct_forte) + "%)")

    if n_pct_forte < 80:
        print("  [!] ATTENTION : moins de 80% dans la composante forte")
        print("      => Verifier les sens de circulation OSM")
        print("      => Ou elargir la bounding box")
    else:
        print("  [OK] Composante forte suffisante pour le postier chinois")

    print("\n  --- Types de rues ---")
    n_types = {}
    n_i = 0
    while n_i < len(n_aretes):
        n_u, n_v, n_d = n_aretes[n_i]
        n_t = n_d.get("highway", "inconnu")
        if isinstance(n_t, list):
            n_t = n_t[0]
        n_types[n_t] = n_types.get(n_t, 0) + 1
        n_i += 1

    n_tries = sorted(n_types.items(), key=lambda x: -x[1])
    n_j = 0
    while n_j < len(n_tries) and n_j < 8:
        n_k, n_cnt = n_tries[n_j]
        print("    " + str(n_k).ljust(30) + str(n_cnt).rjust(5) + " rues")
        n_j += 1

    print("\n  --- Sens uniques ---")
    n_nb_oneway = 0
    n_i = 0
    while n_i < len(n_aretes):
        n_u, n_v, n_d = n_aretes[n_i]
        if n_d.get("oneway", False):
            n_nb_oneway += 1
        n_i += 1
    n_pct_oneway = n_nb_oneway * 100 // max(n_nb_rues, 1)
    print("  Rues a sens unique : " + str(n_nb_oneway)
          + " (" + str(n_pct_oneway) + "%)")

    print("\n  --- POI (amenity) ---")
    try:
        n_pois = ox.features_from_bbox(bbox=infos["bbox"], tags={"amenity": True})
        print("  POI amenity trouves : " + str(len(n_pois)))
        if "amenity" in n_pois.columns:
            n_vals = n_pois["amenity"].value_counts()
            n_idx = 0
            while n_idx < len(n_vals) and n_idx < 6:
                print("    " + str(n_vals.index[n_idx]).ljust(25)
                      + str(n_vals.iloc[n_idx]))
                n_idx += 1
    except Exception as n_err:
        print("  POI Echec : " + str(n_err))

    print("\n  --- POI (mosquees) ---")
    try:
        n_mosques = ox.features_from_bbox(
            bbox=infos["bbox"],
            tags={"place_of_worship": True, "religion": "muslim"}
        )
        print("  Mosquees trouvees : " + str(len(n_mosques)))
    except Exception as n_err:
        print("  Mosquees Echec : " + str(n_err))

    return n_graphe


def main():
    print("\nTest OSM Nabeul - verification du graphe routier")
    print("osmnx version : " + ox.__version__)

    n_resultats = {}
    n_noms = list(ZONES.keys())
    n_i = 0
    while n_i < len(n_noms):
        n_nom = n_noms[n_i]
        n_graphe = tester_zone(n_nom, ZONES[n_nom])
        n_resultats[n_nom] = "OK" if n_graphe is not None else "ECHEC"
        n_i += 1

    print("\n" + "=" * 55)
    print("  RESUME")
    print("=" * 55)
    n_noms2 = list(n_resultats.keys())
    n_j = 0
    while n_j < len(n_noms2):
        n_nom = n_noms2[n_j]
        n_etat = n_resultats[n_nom]
        n_sym = "[OK]  " if n_etat == "OK" else "[!]   "
        print("  " + n_sym + n_nom)
        n_j += 1

    n_tous_ok = True
    n_k = 0
    n_vals = list(n_resultats.values())
    while n_k < len(n_vals):
        if n_vals[n_k] != "OK":
            n_tous_ok = False
        n_k += 1

    if n_tous_ok:
        print("\n  Toutes les zones sont accessibles.")
        print("  Prochaine etape : lancer demo.py nabeul_centre")
    else:
        print("\n  Certaines zones ont echoue.")
        print("  Verifier la connexion internet et les bounding box.")


if __name__ == "__main__":
    main()
