#!/usr/bin/env python3
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.graphe        import telecharger_graphe, preparer_graphe_oriente, stats_graphe, recuperer_pois, QUARTIERS
from src.scenarios     import scenario1_reference, scenario2_zones_prioritaires, scenario3_multi_vehicules
from src.algorithmes   import verifier_couverture_oriente, compter_passages_oriente, histogramme_passages
from src.visualisation import dessiner_carte
from src.affichage     import titre, etape, ok, alerte, tableau_comparaison, GRAS, RESET

TOUS_LES_SECTEURS = list(QUARTIERS.keys())


def afficher_resultat(r):
    """affiche les resultats d'un scenario (distance, temps, cout, etc.)"""
    print("\n  " + GRAS + "-- " + r["nom"] + RESET)
    print("     Vehicules      : " + str(r.get("nb_vehicules", 1)))
    n_dist_km = r.get("distance_km", r.get("distance_totale_m", 0) / 1000)
    print("     Distance       : " + str(round(n_dist_km, 1)) + " km")
    n_extra_km = r.get("distance_extra_m", 0) / 1000
    n_pct_double = r.get("pourcentage_doublon", 0)
    print("     Dont doublons  : " + str(round(n_extra_km, 1)) + " km ("
          + str(n_pct_double) + "%)")
    if r.get("distance_liaison_m", 0) > 0:
        n_liaison_km = r["distance_liaison_m"] / 1000
        n_pct_liaison = r.get("pourcentage_liaison", 0)
        print("     Dont liaisons  : " + str(round(n_liaison_km, 1)) + " km ("
              + str(n_pct_liaison) + "%) (trajets a vide entre 2 bouts de zone)")
    print("     Temps estime   : " + str(round(r.get("nb_heures", 0), 1)) + " h")
    print("     Cout total     : " + str(round(r["cout_total"])) + " DT")
    if "temps_prioritaires_h" in r:
        print("     => Zones prioritaires terminees apres "
              + str(round(r["temps_prioritaires_h"], 1)) + " h")
        print("     => " + str(r.get("nb_pois", 0)) + " POI, "
              + str(r.get("nb_noeuds_prioritaires", 0)) + " intersections prioritaires")
    if r.get("nb_vehicules", 1) > 1:
        n_temps_zones = []
        n_zones = list(r["detail_zones"].values())
        n_zi = 0
        while n_zi < len(n_zones):
            n_temps_zones.append(n_zones[n_zi]["temps_h"])
            n_zi += 1
        print("     => 1 camion seul mettrait "
              + str(round(r.get("temps_un_vehicule_h", 0), 1)) + " h")
        if "temps_cible_h" in r:
            print("     => Cible " + str(round(r["temps_cible_h"])) + " h atteinte avec "
                  + str(len(n_temps_zones)) + " vehicules")
        else:
            print("     => Meilleur rapport cout/temps : "
                  + str(len(n_temps_zones)) + " vehicules")
        print("     => Vehicule le plus charge : "
              + str(round(max(n_temps_zones), 1)) + " h, le moins charge : "
              + str(round(min(n_temps_zones), 1)) + " h")


def afficher_couverture(G, circuit, nom_scenario):
    """verifie et affiche combien de rues orientees sont parcourues"""
    n_compteur, n_manquantes = verifier_couverture_oriente(G, circuit)
    print("\n  Verification couverture (" + nom_scenario + ") :")
    print("     Rues du graphe   : " + str(G.number_of_edges()))
    print("     Rues couvertes   : " + str(len(n_compteur)))
    if n_manquantes:
        alerte("Rues non couvertes : " + str(len(n_manquantes)))
    else:
        ok("Toutes les rues sont couvertes (0 manquante)")


def _dessiner_carte_safe(G, nom_secteur, nom_fichier, pois, nom_scenario,
                          compteur=None, zones=None, aretes_prio=None):
    """dessine une carte pour un scenario sans planter si la visu rate"""
    try:
        n_chemin = "sectors/" + nom_secteur + "/" + nom_fichier
        dessiner_carte(G, nom_secteur, n_chemin, compteur=compteur, zones=zones,
                       pois=pois, nom_scenario=nom_scenario, aretes_prio=aretes_prio)
        print("     Carte sauvegardee : " + n_chemin)
    except Exception as n_err:
        print("     Visualisation ignoree : " + str(n_err))


def _visualiser_scenario(G, nom_secteur, nom_fichier, pois, r):
    """dessine la carte d'un scenario"""
    if r.get("nb_vehicules", 1) > 1:
        n_zones_par_rue = {}
        n_circuits = r["circuits_zones"]
        n_noms_v = list(n_circuits.keys())
        n_vi = 0
        while n_vi < len(n_noms_v):
            n_nom_v = n_noms_v[n_vi]
            n_circuit_v = n_circuits[n_nom_v]
            n_ci = 0
            while n_ci < len(n_circuit_v):
                n_u, n_v = n_circuit_v[n_ci]
                n_zones_par_rue[(min(n_u, n_v), max(n_u, n_v))] = n_nom_v
                n_ci += 1
            n_vi += 1
        _dessiner_carte_safe(G, nom_secteur, nom_fichier, pois, r["nom"],
                              zones=n_zones_par_rue, aretes_prio=r.get("aretes_prio"))
    else:
        n_compteur = compter_passages_oriente(r["circuit"])
        _dessiner_carte_safe(G, nom_secteur, nom_fichier, pois, r["nom"],
                              compteur=n_compteur)


def lancer_secteur(nom_secteur, visu=False, temps_cible_h=None):
    """telecharge le graphe d'une zone et lance les 3 scenarios"""
    titre("ZONE : " + nom_secteur.upper())
    if temps_cible_h is not None:
        print("  Temps cible : collecter en moins de " + str(round(temps_cible_h)) + " h")
    else:
        print("  Pas de temps cible : meilleur rapport cout/temps")

    n_G_osm = telecharger_graphe(nom_secteur)
    n_G     = preparer_graphe_oriente(n_G_osm)
    stats_graphe(n_G, nom_secteur)

    n_pois = recuperer_pois(nom_secteur)
    print("  POI trouves : " + str(len(n_pois)))

    n_resultats = []

    etape("Scenario 1 - Reference")
    n_r1 = scenario1_reference(n_G, temps_cible_h=temps_cible_h)
    afficher_resultat(n_r1)
    n_resultats.append(n_r1)
    afficher_couverture(n_G, n_r1["circuit"], "Scenario 1")

    n_compteur1, _ = verifier_couverture_oriente(n_G, n_r1["circuit"])
    n_chemin_hist = "sectors/" + nom_secteur + "/histogramme.png"
    os.makedirs("sectors/" + nom_secteur, exist_ok=True)
    histogramme_passages(n_compteur1, "Passages par rue - " + nom_secteur, n_chemin_hist)
    print("     Histogramme sauvegarde : " + n_chemin_hist)

    if visu:
        _visualiser_scenario(n_G, nom_secteur, "carte_scenario1.png", n_pois, n_r1)

    etape("Scenario 2 - Zones prioritaires (marches, mosquees)")
    n_r2 = scenario2_zones_prioritaires(n_G, n_pois, temps_cible_h=temps_cible_h)
    afficher_resultat(n_r2)
    n_resultats.append(n_r2)
    afficher_couverture(n_G, n_r2["circuit"], "Scenario 2")

    if visu:
        _visualiser_scenario(n_G, nom_secteur, "carte_scenario2.png", n_pois, n_r2)

    etape("Scenario 3 - Flotte multi-vehicules")
    n_r3 = scenario3_multi_vehicules(n_G, temps_cible_h=temps_cible_h,
                                     circuit=n_r1["circuit"],
                                     distance_totale=n_r1["distance_deneigement_m"],
                                     distance_extra=n_r1["distance_extra_m"])
    afficher_resultat(n_r3)
    n_resultats.append(n_r3)
    afficher_couverture(n_G, n_r3["circuit"], "Scenario 3")

    if visu:
        _visualiser_scenario(n_G, nom_secteur, "carte_scenario3.png", n_pois, n_r3)

    print("\n  COMPARAISON :")
    tableau_comparaison(n_resultats)
    return n_resultats


def _est_nombre(texte):
    """dit si un argument est un nombre (le temps cible)"""
    try:
        float(texte)
        return True
    except ValueError:
        return False


def main():
    """point d'entree.
    usage : python3 demo.py [zone] [--visu] [temps_cible]
    exemple : python3 demo.py nabeul_centre --visu 6"""
    n_args = sys.argv[1:]
    n_visu = "--visu" in n_args

    n_args_filtres = []
    n_ai = 0
    while n_ai < len(n_args):
        if n_args[n_ai] != "--visu":
            n_args_filtres.append(n_args[n_ai])
        n_ai += 1

    n_temps_cible = None
    n_secteur = None
    n_fi = 0
    while n_fi < len(n_args_filtres):
        n_a = n_args_filtres[n_fi]
        if _est_nombre(n_a):
            n_temps_cible = float(n_a)
        else:
            n_secteur = n_a
        n_fi += 1

    titre("COLLECTE DES DECHETS - NABEUL - Postier Chinois")

    if n_secteur is not None:
        if n_secteur not in QUARTIERS:
            print("Zone inconnue: " + n_secteur)
            print("Disponibles: " + ", ".join(TOUS_LES_SECTEURS))
            sys.exit(1)
        lancer_secteur(n_secteur, visu=n_visu, temps_cible_h=n_temps_cible)
    else:
        n_si = 0
        while n_si < len(TOUS_LES_SECTEURS):
            lancer_secteur(TOUS_LES_SECTEURS[n_si], visu=n_visu, temps_cible_h=n_temps_cible)
            n_si += 1

    titre("Termine.")


if __name__ == "__main__":
    main()
