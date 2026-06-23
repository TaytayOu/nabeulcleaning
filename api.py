#!/usr/bin/env python3
"""
Serveur Flask — API GeoJSON pour la carte interactive Nabeul.
Lance avec : python3 api.py
Puis ouvre  : http://localhost:5000
"""
import os
import sys
import json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from flask import Flask, jsonify, request, send_from_directory
from src.graphe     import telecharger_graphe, preparer_graphe_oriente, recuperer_pois, QUARTIERS
from src.scenarios  import scenario1_reference, scenario2_zones_prioritaires, scenario3_multi_vehicules
from src.algorithmes import verifier_couverture_oriente

n_app = Flask(__name__, static_folder="frontend/static",
              template_folder="frontend/templates")

n_cache_graphes   = {}
n_cache_resultats = {}

PALETTE_ZONES = [
    "#1f78b4", "#e6550d", "#33a02c", "#6a3d9a", "#e31a1c",
    "#ff7f00", "#b15928", "#a6cee3", "#fb9a99", "#cab2d6",
    "#b2df8a", "#fdbf6f", "#1b9e77", "#d95f02", "#7570b3",
    "#66a61e", "#e7298a", "#a6761d", "#666666", "#16a085",
]

STYLE_POI = {
    "marketplace":      {"couleur": "#e41a1c", "label": "Marche"},
    "market":           {"couleur": "#e41a1c", "label": "Marche"},
    "hospital":         {"couleur": "#ff7f00", "label": "Hopital"},
    "clinic":           {"couleur": "#fdbf6f", "label": "Clinique"},
    "school":           {"couleur": "#4daf4a", "label": "Ecole"},
    "mosque":           {"couleur": "#377eb8", "label": "Mosquee"},
    "place_of_worship": {"couleur": "#377eb8", "label": "Lieu de culte"},
    "restaurant":       {"couleur": "#984ea3", "label": "Restaurant"},
}


def _charger_graphe(n_zone):
    """charge et met en cache le graphe oriente d une zone"""
    if n_zone not in n_cache_graphes:
        n_G_osm = telecharger_graphe(n_zone)
        if n_G_osm is None:
            return None, None
        n_G = preparer_graphe_oriente(n_G_osm)
        n_pois = recuperer_pois(n_zone)
        n_cache_graphes[n_zone] = (n_G, n_pois)
    return n_cache_graphes[n_zone]


def _circuit_en_geojson(G, circuit, couleur_par_arete=None, couleur_defaut="#1f78b4"):
    """convertit un circuit (liste de (u,v)) en FeatureCollection GeoJSON.
    si couleur_par_arete est fourni (dict (u,v)->couleur), chaque segment
    prend la couleur de son vehicule"""
    n_features = []
    n_i = 0
    while n_i < len(circuit):
        n_u, n_v = circuit[n_i]
        if n_u not in G.nodes or n_v not in G.nodes:
            n_i += 1
            continue
        n_lon_u = G.nodes[n_u]["x"]
        n_lat_u = G.nodes[n_u]["y"]
        n_lon_v = G.nodes[n_v]["x"]
        n_lat_v = G.nodes[n_v]["y"]

        if couleur_par_arete is not None:
            n_couleur = couleur_par_arete.get((n_u, n_v),
                        couleur_par_arete.get((n_v, n_u), couleur_defaut))
        else:
            n_couleur = couleur_defaut

        n_feature = {
            "type": "Feature",
            "geometry": {
                "type": "LineString",
                "coordinates": [[n_lon_u, n_lat_u], [n_lon_v, n_lat_v]]
            },
            "properties": {"couleur": n_couleur}
        }
        n_features.append(n_feature)
        n_i += 1

    return {"type": "FeatureCollection", "features": n_features}


def _pois_en_geojson(pois):
    """convertit la liste de POI en FeatureCollection GeoJSON"""
    n_features = []
    n_i = 0
    while n_i < len(pois):
        n_lat, n_lon, n_type = pois[n_i]
        n_style = STYLE_POI.get(n_type, {"couleur": "#888888", "label": n_type})
        n_feature = {
            "type": "Feature",
            "geometry": {
                "type": "Point",
                "coordinates": [n_lon, n_lat]
            },
            "properties": {
                "type":    n_type,
                "label":   n_style["label"],
                "couleur": n_style["couleur"],
            }
        }
        n_features.append(n_feature)
        n_i += 1
    return {"type": "FeatureCollection", "features": n_features}


def _graphe_en_geojson(G):
    """convertit toutes les rues du graphe en GeoJSON (pour affichage de fond)"""
    n_features = []
    n_aretes = list(G.edges())
    n_i = 0
    while n_i < len(n_aretes):
        n_u, n_v = n_aretes[n_i]
        n_feature = {
            "type": "Feature",
            "geometry": {
                "type": "LineString",
                "coordinates": [
                    [G.nodes[n_u]["x"], G.nodes[n_u]["y"]],
                    [G.nodes[n_v]["x"], G.nodes[n_v]["y"]]
                ]
            },
            "properties": {}
        }
        n_features.append(n_feature)
        n_i += 1
    return {"type": "FeatureCollection", "features": n_features}


@n_app.route("/")
def index():
    return send_from_directory("frontend", "index.html")


@n_app.route("/api/zones")
def api_zones():
    """renvoie la liste des zones disponibles"""
    n_zones = []
    n_cles = list(QUARTIERS.keys())
    n_i = 0
    while n_i < len(n_cles):
        n_zones.append({"id": n_cles[n_i], "nom": n_cles[n_i].replace("_", " ").title()})
        n_i += 1
    return jsonify(n_zones)


@n_app.route("/api/run")
def api_run():
    """lance les 3 scenarios sur une zone et renvoie les resultats + GeoJSON.
    params : zone (str), scenario (1/2/3), temps_cible (float, optionnel)"""
    n_zone = request.args.get("zone", "nabeul_centre")
    n_scenario = int(request.args.get("scenario", 1))
    n_temps_cible_str = request.args.get("temps_cible", "")

    n_temps_cible = None
    if n_temps_cible_str != "":
        try:
            n_temps_cible = float(n_temps_cible_str)
        except ValueError:
            pass

    if n_zone not in QUARTIERS:
        return jsonify({"erreur": "zone inconnue : " + n_zone}), 400

    n_G, n_pois = _charger_graphe(n_zone)
    if n_G is None:
        return jsonify({"erreur": "impossible de charger le graphe"}), 500

    n_cle_cache = n_zone + "_s" + str(n_scenario) + "_t" + str(n_temps_cible)
    if n_cle_cache not in n_cache_resultats:
        if n_scenario == 1:
            n_r = scenario1_reference(n_G, temps_cible_h=n_temps_cible)
        elif n_scenario == 2:
            n_r = scenario2_zones_prioritaires(n_G, n_pois, temps_cible_h=n_temps_cible)
        elif n_scenario == 3:
            n_r = scenario3_multi_vehicules(n_G, temps_cible_h=n_temps_cible)
        else:
            return jsonify({"erreur": "scenario inconnu"}), 400
        n_cache_resultats[n_cle_cache] = n_r
    else:
        n_r = n_cache_resultats[n_cle_cache]

    n_circuit = n_r["circuit"]

    if n_r.get("nb_vehicules", 1) > 1:
        n_couleur_par_arete = {}
        n_circuits_v = n_r["circuits_zones"]
        n_noms_v = list(n_circuits_v.keys())
        n_vi = 0
        while n_vi < len(n_noms_v):
            n_nom_v = n_noms_v[n_vi]
            n_couleur_v = PALETTE_ZONES[n_vi % len(PALETTE_ZONES)]
            n_circuit_v = n_circuits_v[n_nom_v]
            n_ci = 0
            while n_ci < len(n_circuit_v):
                n_u, n_v = n_circuit_v[n_ci]
                n_couleur_par_arete[(n_u, n_v)] = n_couleur_v
                n_ci += 1
            n_vi += 1
        n_geojson_circuit = _circuit_en_geojson(n_G, n_circuit,
                                                 couleur_par_arete=n_couleur_par_arete)
    else:
        n_geojson_circuit = _circuit_en_geojson(n_G, n_circuit)

    n_aretes_prio = n_r.get("aretes_prio", set())
    n_geojson_prio = None
    if n_aretes_prio:
        n_circuit_prio = list(n_aretes_prio)
        n_geojson_prio = _circuit_en_geojson(n_G, n_circuit_prio, couleur_defaut="#000000")

    n_detail_zones_list = []
    if n_r.get("nb_vehicules", 1) > 1:
        n_noms_v = list(n_r["detail_zones"].keys())
        n_vi = 0
        while n_vi < len(n_noms_v):
            n_nom_v = n_noms_v[n_vi]
            n_dz = n_r["detail_zones"][n_nom_v]
            n_detail_zones_list.append({
                "vehicule": n_nom_v,
                "couleur":  PALETTE_ZONES[n_vi % len(PALETTE_ZONES)],
                "distance_km": n_dz["distance_km"],
                "liaison_km":  n_dz["liaison_km"],
                "temps_h":     n_dz["temps_h"],
            })
            n_vi += 1

    n_stats = {
        "nom":                n_r["nom"],
        "nb_vehicules":       n_r.get("nb_vehicules", 1),
        "distance_km":        n_r.get("distance_km", 0),
        "distance_extra_km":  round(n_r.get("distance_extra_m", 0) / 1000, 1),
        "distance_liaison_km": round(n_r.get("distance_liaison_m", 0) / 1000, 1),
        "pourcentage_doublon": n_r.get("pourcentage_doublon", 0),
        "nb_heures":          n_r.get("nb_heures", 0),
        "cout_total":         n_r.get("cout_total", 0),
        "nb_rues":            n_G.number_of_edges(),
        "nb_rues_couvertes":  n_G.number_of_edges(),
        "detail_zones":       n_detail_zones_list,
    }
    if "temps_prioritaires_h" in n_r:
        n_stats["temps_prioritaires_h"] = n_r["temps_prioritaires_h"]
        n_stats["nb_pois_prioritaires"]  = n_r.get("nb_pois", 0)
    if "temps_un_vehicule_h" in n_r:
        n_stats["temps_un_vehicule_h"] = n_r["temps_un_vehicule_h"]

    n_reponse = {
        "stats":          n_stats,
        "circuit":        n_geojson_circuit,
        "pois":           _pois_en_geojson(n_pois),
        "prioritaires":   n_geojson_prio,
    }
    return jsonify(n_reponse)


@n_app.route("/api/graphe")
def api_graphe():
    """renvoie le graphe routier brut d une zone (pour affichage de fond)"""
    n_zone = request.args.get("zone", "nabeul_centre")
    n_G, _ = _charger_graphe(n_zone)
    if n_G is None:
        return jsonify({"erreur": "impossible de charger le graphe"}), 500
    return jsonify(_graphe_en_geojson(n_G))


if __name__ == "__main__":
    print("Serveur Flask demarre sur http://localhost:5000")
    n_app.run(debug=True, port=5000)
