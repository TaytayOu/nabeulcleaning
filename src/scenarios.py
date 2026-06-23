import math
import networkx as nx
from .algorithmes import postier_chinois_oriente, bandes_geographiques, partition_aretes
from .cout import (calculer_cout_horaire, VITESSE_KMH,
                   COUT_FIXE_PAR_VEHICULE, COUT_PAR_KM)
from .affichage import detail

POI_PRIORITAIRES = {"marketplace", "market", "mosque", "place_of_worship", "hospital"}


def _dist_metres(lat1, lon1, lat2, lon2):
    """distance approximative en metres entre 2 points GPS"""
    n_dlat = (lat2 - lat1) * 111000
    n_dlon = (lon2 - lon1) * 111000 * math.cos(math.radians((lat1 + lat2) / 2))
    return math.sqrt(n_dlat ** 2 + n_dlon ** 2)


def _temps_h(distance_m):
    """convertit une distance en metres en heures de parcours"""
    return (distance_m / 1000.0) / VITESSE_KMH


def _longueur_totale(G):
    """somme des longueurs de toutes les rues du graphe"""
    n_total = 0.0
    n_aretes = list(G.edges(data=True))
    n_i = 0
    while n_i < len(n_aretes):
        n_u, n_v, n_d = n_aretes[n_i]
        n_total += n_d["length"]
        n_i += 1
    return n_total


def _cout_flotte(distance_totale_m, detail_zones):
    """cout total de la flotte en DT"""
    n_cout = len(detail_zones) * COUT_FIXE_PAR_VEHICULE
    n_cout += COUT_PAR_KM * (distance_totale_m / 1000.0)
    n_zones = list(detail_zones.values())
    n_zi = 0
    while n_zi < len(n_zones):
        n_cout += calculer_cout_horaire(n_zones[n_zi]["temps_h"])
        n_zi += 1
    return n_cout


def _nb_pour_cible(temps_total_h, temps_cible_h):
    """nombre de vehicules pour tenir dans le temps cible"""
    return max(1, math.ceil(temps_total_h / temps_cible_h))


def _reordonner_fragments(G, fragments):
    """reordonne les fragments pour minimiser les trajets de liaison a vide"""
    if len(fragments) <= 1:
        return list(fragments)

    n_restants = list(fragments)
    n_ordre = [n_restants.pop(0)]

    while n_restants:
        n_fin = n_ordre[-1][-1][1]
        n_distances = nx.single_source_dijkstra_path_length(G, n_fin, weight="length")
        n_meilleur_i = 0
        n_meilleure_dist = None
        n_i = 0
        while n_i < len(n_restants):
            n_debut = n_restants[n_i][0][0]
            n_dist = n_distances.get(n_debut, float("inf"))
            if n_meilleure_dist is None or n_dist < n_meilleure_dist:
                n_meilleure_dist = n_dist
                n_meilleur_i = n_i
            n_i += 1
        n_ordre.append(n_restants.pop(n_meilleur_i))

    return n_ordre


def _assembler_fragments(G, fragments):
    """assemble les fragments en un seul morceau ordonne"""
    n_morceau = []
    n_fragments_ordonnes = _reordonner_fragments(G, fragments)
    n_fi = 0
    while n_fi < len(n_fragments_ordonnes):
        n_morceau += n_fragments_ordonnes[n_fi]
        n_fi += 1
    return n_morceau


def _distance_liaison(G, morceau):
    """distance des trajets a vide entre bouts non connectes d'un morceau"""
    n_distance = 0.0
    n_i = 0
    while n_i < len(morceau) - 1:
        n_fin = morceau[n_i][1]
        n_debut = morceau[n_i + 1][0]
        if n_fin != n_debut:
            n_distance += nx.shortest_path_length(G, n_fin, n_debut, weight="length")
        n_i += 1
    return n_distance


def _grouper_consecutifs(elements, longueurs, m):
    """coupe une liste en m groupes consecutifs de charge a peu pres egale"""
    n_nb = len(elements)
    n_suffixe = [0.0] * (n_nb + 1)
    n_i = n_nb - 1
    while n_i >= 0:
        n_suffixe[n_i] = n_suffixe[n_i + 1] + longueurs[n_i]
        n_i -= 1

    n_groupes = []
    n_groupe_courant = []
    n_cumul = 0.0
    n_debut_groupe = 0
    n_i = 0
    while n_i < n_nb:
        n_groupe_courant.append(elements[n_i])
        n_cumul += longueurs[n_i]
        n_groupes_restants = m - len(n_groupes) - 1
        if n_groupes_restants > 0:
            n_cible = n_suffixe[n_debut_groupe] / (n_groupes_restants + 1)
            n_elements_restants = n_nb - n_i - 1
            if n_cumul >= n_cible or n_elements_restants <= n_groupes_restants:
                n_groupes.append(n_groupe_courant)
                n_groupe_courant = []
                n_cumul = 0.0
                n_debut_groupe = n_i + 1
        n_i += 1
    n_groupes.append(n_groupe_courant)

    while len(n_groupes) < m:
        n_groupes.append([])
    return n_groupes


def _decouper_en_parts_egales(G, morceau, m):
    """coupe un morceau en m parts consecutives de charge a peu pres egale"""
    if m <= 1:
        return [morceau]

    n_longueurs = []
    n_fin_prec = None
    n_i = 0
    while n_i < len(morceau):
        n_u, n_v = morceau[n_i]
        n_longueur = G[n_u][n_v]["length"]
        if n_fin_prec is not None and n_fin_prec != n_u:
            n_longueur += nx.shortest_path_length(G, n_fin_prec, n_u, weight="length")
        n_longueurs.append(n_longueur)
        n_fin_prec = n_v
        n_i += 1
    return _grouper_consecutifs(morceau, n_longueurs, m)


def _repartir_vehicules(charges, n):
    """repartit n vehicules proportionnellement a la charge de chaque zone"""
    n_k = len(charges)
    n_charge_totale = 0.0
    n_ci = 0
    while n_ci < len(charges):
        n_charge_totale += charges[n_ci]
        n_ci += 1

    n_nb = []
    n_ci = 0
    while n_ci < n_k:
        if n_charge_totale > 0:
            n_nb.append(max(1, round(charges[n_ci] / n_charge_totale * n)))
        else:
            n_nb.append(1)
        n_ci += 1

    n_somme = 0
    n_si = 0
    while n_si < len(n_nb):
        n_somme += n_nb[n_si]
        n_si += 1

    while n_somme < n:
        n_meilleur_i = 0
        n_meilleure_charge = -1.0
        n_i = 0
        while n_i < n_k:
            n_cpp = charges[n_i] / n_nb[n_i]
            if n_cpp > n_meilleure_charge:
                n_meilleure_charge = n_cpp
                n_meilleur_i = n_i
            n_i += 1
        n_nb[n_meilleur_i] += 1
        n_somme += 1

    while n_somme > n:
        n_meilleur_i = -1
        n_meilleure_charge = None
        n_i = 0
        while n_i < n_k:
            if n_nb[n_i] <= 1:
                n_i += 1
                continue
            n_cpp = charges[n_i] / (n_nb[n_i] - 1)
            if n_meilleure_charge is None or n_cpp < n_meilleure_charge:
                n_meilleure_charge = n_cpp
                n_meilleur_i = n_i
            n_i += 1
        n_nb[n_meilleur_i] -= 1
        n_somme -= 1

    return n_nb


def _circuits_par_composantes(G, aretes):
    """circuit ferme sur chaque composante fortement connexe du sous-graphe"""
    n_H = nx.DiGraph()
    n_i = 0
    while n_i < len(aretes):
        n_u, n_v, n_d = aretes[n_i]
        n_H.add_edge(n_u, n_v, **n_d)
        n_i += 1

    n_fragments = []
    n_distance_extra = 0.0
    n_aretes_couvertes = set()

    n_comps = list(nx.strongly_connected_components(n_H))
    n_ci = 0
    while n_ci < len(n_comps):
        n_comp = n_comps[n_ci]
        if len(n_comp) >= 2:
            n_morceau = n_H.subgraph(n_comp).copy()
            if n_morceau.number_of_edges() > 0:
                n_circuit, _, n_extra = postier_chinois_oriente(n_morceau)
                n_fragments.append(n_circuit)
                n_distance_extra += n_extra
                n_ei = 0
                while n_ei < len(n_circuit):
                    n_aretes_couvertes.add((n_circuit[n_ei][0], n_circuit[n_ei][1]))
                    n_ei += 1
        n_ci += 1

    n_i = 0
    while n_i < len(aretes):
        n_u, n_v, n_d = aretes[n_i]
        if (n_u, n_v) not in n_aretes_couvertes:
            n_fragments.append([(n_u, n_v)])
        n_i += 1

    return n_fragments, n_distance_extra


def _construire_morceaux(G, n, k_max=6):
    """partage les rues en au plus k_max zones geographiques,
    construit un circuit par zone, renvoie n morceaux"""
    n_k = min(n, k_max)
    n_axe, n_seuils = bandes_geographiques(G, n_k)
    n_zones = partition_aretes(G, n_axe, n_seuils)

    n_morceau_zones = []
    n_distance_extra = 0.0
    n_zi = 0
    while n_zi < len(n_zones):
        n_fragments, n_extra = _circuits_par_composantes(G, n_zones[n_zi])
        n_distance_extra += n_extra
        n_morceau_zones.append(_assembler_fragments(G, n_fragments))
        n_zi += 1

    n_charges = []
    n_zi = 0
    while n_zi < len(n_morceau_zones):
        n_dist = 0.0
        n_morceau = n_morceau_zones[n_zi]
        n_mi = 0
        while n_mi < len(n_morceau):
            n_u, n_v = n_morceau[n_mi]
            n_dist += G[n_u][n_v]["length"]
            n_mi += 1
        n_dist += _distance_liaison(G, n_morceau)
        n_charges.append(n_dist)
        n_zi += 1

    n_nb_par_zone = _repartir_vehicules(n_charges, n)

    n_morceaux = []
    n_zi = 0
    while n_zi < n_k:
        n_parts = _decouper_en_parts_egales(G, n_morceau_zones[n_zi], n_nb_par_zone[n_zi])
        n_pi = 0
        while n_pi < len(n_parts):
            n_morceaux.append(n_parts[n_pi])
            n_pi += 1
        n_zi += 1
    return n_morceaux, n_distance_extra


def _temps_morceaux(G, morceaux):
    """temps du vehicule le plus charge (deneigement + liaisons)"""
    n_temps_max = 0.0
    n_mi = 0
    while n_mi < len(morceaux):
        n_dist = 0.0
        n_morceau = morceaux[n_mi]
        n_i = 0
        while n_i < len(n_morceau):
            n_u, n_v = n_morceau[n_i]
            n_dist += G[n_u][n_v]["length"]
            n_i += 1
        n_dist += _distance_liaison(G, n_morceau)
        n_temps = _temps_h(n_dist)
        if n_temps > n_temps_max:
            n_temps_max = n_temps
        n_mi += 1
    return n_temps_max


def _dimensionner_flotte(G, n, temps_cible_h, circuit_n1=None, extra_n1=None, n_max=40):
    """augmente n jusqu'a ce que le vehicule le plus charge tienne dans le temps cible"""
    while True:
        if n == 1 and circuit_n1 is not None:
            n_morceaux = [circuit_n1]
            n_distance_extra = extra_n1
        else:
            n_morceaux, n_distance_extra = _construire_morceaux(G, n)

        if _temps_morceaux(G, n_morceaux) <= temps_cible_h or n >= n_max:
            return n, n_morceaux, n_distance_extra
        n += 1


def _meilleure_flotte(temps_total_h, distance_totale_m, n_max=40):
    """choisit la taille de flotte au meilleur rapport cout x temps"""
    def cout_pour(n_nb):
        n_c = n_nb * COUT_FIXE_PAR_VEHICULE + COUT_PAR_KM * (distance_totale_m / 1000.0)
        n_c += n_nb * calculer_cout_horaire(temps_total_h / n_nb)
        return n_c

    n_n = 1
    n_score = cout_pour(1) * temps_total_h
    while n_n < n_max:
        n_score_suivant = cout_pour(n_n + 1) * (temps_total_h / (n_n + 1))
        if n_score_suivant > n_score * 0.95:
            break
        n_score = n_score_suivant
        n_n += 1
    return n_n


def _resultat_depuis_morceaux(nom, G, morceaux, distance_deneigement_m,
                               distance_extra_m, extra=None):
    """construit le dictionnaire de resultat depuis la liste des morceaux"""
    n_detail_zones = {}
    n_circuits_vehicules = {}
    n_circuit_complet = []
    n_distance_liaison_m = 0.0
    n_i = 0
    while n_i < len(morceaux):
        n_morceau = morceaux[n_i]
        n_nom_v = "Vehicule " + str(n_i + 1)
        n_dist_v = 0.0
        n_mi = 0
        while n_mi < len(n_morceau):
            n_u, n_v = n_morceau[n_mi]
            n_dist_v += G[n_u][n_v]["length"]
            n_mi += 1
        n_liaison_v = _distance_liaison(G, n_morceau)
        n_distance_liaison_m += n_liaison_v
        n_detail_zones[n_nom_v] = {
            "distance_km": round(n_dist_v / 1000.0, 2),
            "liaison_km":  round(n_liaison_v / 1000.0, 2),
            "temps_h":     round(_temps_h(n_dist_v + n_liaison_v), 2),
        }
        n_circuits_vehicules[n_nom_v] = n_morceau
        n_circuit_complet += n_morceau
        n_i += 1

    n_temps_max = 0.0
    n_zones = list(n_detail_zones.values())
    n_zi = 0
    while n_zi < len(n_zones):
        if n_zones[n_zi]["temps_h"] > n_temps_max:
            n_temps_max = n_zones[n_zi]["temps_h"]
        n_zi += 1

    n_distance_totale_m = distance_deneigement_m + n_distance_liaison_m
    n_cout_total = _cout_flotte(n_distance_totale_m, n_detail_zones)

    n_r = {
        "nom":                    nom,
        "nb_vehicules":           len(morceaux),
        "distance_deneigement_m": distance_deneigement_m,
        "distance_liaison_m":     n_distance_liaison_m,
        "distance_extra_m":       distance_extra_m,
        "distance_totale_m":      n_distance_totale_m,
        "pourcentage_doublon":    round(distance_extra_m / distance_deneigement_m * 100, 1)
                                  if distance_deneigement_m > 0 else 0,
        "pourcentage_liaison":    round(n_distance_liaison_m / n_distance_totale_m * 100, 1)
                                  if n_distance_totale_m > 0 else 0,
        "distance_km":            round(n_distance_totale_m / 1000.0, 2),
        "nb_heures":              round(n_temps_max, 2),
        "cout_total":             round(n_cout_total, 2),
        "detail_zones":           n_detail_zones,
        "circuits_zones":         n_circuits_vehicules,
        "circuit":                n_circuit_complet,
    }
    if extra:
        n_cles = list(extra.keys())
        n_ki = 0
        while n_ki < len(n_cles):
            n_r[n_cles[n_ki]] = extra[n_cles[n_ki]]
            n_ki += 1
    return n_r


def scenario1_reference(G, temps_cible_h=None):
    """scenario de reference : 1 camion, circuit minimal, aucune priorite.
    avec un temps cible, on sort la flotte la moins chere qui tient dans ce temps"""
    detail("  [S1] Calcul du circuit optimal...")
    n_circuit, n_distance_totale, n_distance_extra = postier_chinois_oriente(G)
    n_temps_total_h = _temps_h(n_distance_totale)

    if temps_cible_h is None:
        n_morceaux = [n_circuit]
        n_distance_deneigement_m = n_distance_totale
        n_distance_extra_m = n_distance_extra
        n_nom = "Scenario 1 - Reference (1 camion, cout minimal)"
    else:
        n_n_initial = _nb_pour_cible(n_temps_total_h, temps_cible_h)
        n_n, n_morceaux, n_distance_extra_m = _dimensionner_flotte(
            G, n_n_initial, temps_cible_h,
            circuit_n1=n_circuit, extra_n1=n_distance_extra)
        n_distance_deneigement_m = _longueur_totale(G) + n_distance_extra_m
        n_nom = "Scenario 1 - Flotte equilibree (cible " + str(round(temps_cible_h)) + "h)"

    n_extra = {"temps_un_vehicule_h": round(n_temps_total_h, 2)}
    if temps_cible_h is not None:
        n_extra["temps_cible_h"] = temps_cible_h
    return _resultat_depuis_morceaux(n_nom, G, n_morceaux, n_distance_deneigement_m,
                                     n_distance_extra_m, n_extra)


def scenario2_zones_prioritaires(G, pois, temps_cible_h=None, rayon_m=300):
    """scenario 2 : on collecte en priorite les rues autour des marches,
    mosquees et hopitaux (forte production de dechets ou passage oblige).
    le camion fait d'abord les rues prioritaires de sa zone, puis le reste"""
    n_nb_pois_prio = 0
    n_i = 0
    while n_i < len(pois):
        if pois[n_i][2] in POI_PRIORITAIRES:
            n_nb_pois_prio += 1
        n_i += 1
    print("  [S2] " + str(n_nb_pois_prio) + " POI prioritaires (marches, mosquees, hopitaux)")

    n_noeuds_data = dict(G.nodes(data=True))
    n_noeuds_prio = set()
    n_noeuds = list(n_noeuds_data.keys())

    n_i = 0
    while n_i < len(pois):
        n_lat, n_lon, n_type = pois[n_i]
        if n_type in POI_PRIORITAIRES:
            n_ni = 0
            while n_ni < len(n_noeuds):
                n_noeud = n_noeuds[n_ni]
                n_data = n_noeuds_data[n_noeud]
                if _dist_metres(n_lat, n_lon, n_data.get("y", 0), n_data.get("x", 0)) <= rayon_m:
                    n_noeuds_prio.add(n_noeud)
                n_ni += 1
        n_i += 1

    print("  [S2] " + str(len(n_noeuds_prio)) + " intersections prioritaires ("
          + str(rayon_m) + "m autour des POI)")

    n_aretes_prio = set()
    n_aretes = list(G.edges(data=True))
    n_i = 0
    while n_i < len(n_aretes):
        n_u, n_v, n_d = n_aretes[n_i]
        if n_u in n_noeuds_prio or n_v in n_noeuds_prio:
            n_aretes_prio.add((n_u, n_v))
        n_i += 1

    if not n_aretes_prio:
        detail("    Aucune rue prioritaire, execution sur le graphe complet")
        return scenario1_reference(G, temps_cible_h)

    detail("  [S2] Construction des circuits (prioritaires puis reste)...")

    n_aretes_reste = []
    n_i = 0
    while n_i < len(n_aretes):
        n_u, n_v, n_d = n_aretes[n_i]
        if (n_u, n_v) not in n_aretes_prio:
            n_aretes_reste.append((n_u, n_v, n_d))
        n_i += 1

    n_fragments_prio,  n_extra_prio  = _circuits_par_composantes(G, [
        (n_u, n_v, {"length": G[n_u][n_v]["length"]})
        for n_u, n_v in n_aretes_prio
    ])
    n_fragments_reste, n_extra_reste = _circuits_par_composantes(G, n_aretes_reste)
    n_distance_extra_m = n_extra_prio + n_extra_reste

    n_morceau_prio  = _assembler_fragments(G, n_fragments_prio)
    n_morceau_reste = _assembler_fragments(G, n_fragments_reste)
    n_circuit_complet = n_morceau_prio + n_morceau_reste

    n_distance_deneigement_m = _longueur_totale(G) + n_distance_extra_m
    n_temps_total_h = _temps_h(n_distance_deneigement_m)

    n_dist_prio = 0.0
    n_i = 0
    while n_i < len(n_morceau_prio):
        n_u, n_v = n_morceau_prio[n_i]
        n_dist_prio += G[n_u][n_v]["length"]
        n_i += 1
    n_dist_prio += _distance_liaison(G, n_morceau_prio)
    n_temps_prio_h = _temps_h(n_dist_prio)

    if temps_cible_h is None:
        n_nom = "Scenario 2 - Zones prioritaires (1 camion)"
    else:
        n_nom = "Scenario 2 - Zones prioritaires (cible " + str(round(temps_cible_h)) + "h)"

    n_extra = {
        "temps_prioritaires_h":   round(n_temps_prio_h, 2),
        "nb_pois":                n_nb_pois_prio,
        "nb_noeuds_prioritaires": len(n_noeuds_prio),
        "temps_un_vehicule_h":    round(n_temps_total_h, 2),
        "aretes_prio":            n_aretes_prio,
    }
    if temps_cible_h is not None:
        n_extra["temps_cible_h"] = temps_cible_h

    return _resultat_depuis_morceaux(n_nom, G, [n_circuit_complet],
                                     n_distance_deneigement_m, n_distance_extra_m, n_extra)


def scenario3_multi_vehicules(G, temps_cible_h=None, circuit=None,
                               distance_totale=None, distance_extra=None):
    """scenario 3 : flotte de camions sur des zones geographiques decoupees.
    sans cible : meilleur rapport cout x temps.
    avec cible : flotte minimale pour tenir dans le temps demande"""
    if circuit is None:
        detail("  [S3] Calcul du circuit optimal...")
        circuit, distance_totale, distance_extra = postier_chinois_oriente(G)
    n_temps_total_h = _temps_h(distance_totale)

    if temps_cible_h is None:
        n_n = _meilleure_flotte(n_temps_total_h, distance_totale)
        if n_n == 1:
            n_morceaux = [circuit]
            n_distance_extra_m = distance_extra
        else:
            n_morceaux, n_distance_extra_m = _construire_morceaux(G, n_n)
        n_nom = "Scenario 3 - Flotte meilleur rapport cout/temps"
    else:
        n_n_initial = _nb_pour_cible(n_temps_total_h, temps_cible_h)
        n_n, n_morceaux, n_distance_extra_m = _dimensionner_flotte(
            G, n_n_initial, temps_cible_h,
            circuit_n1=circuit, extra_n1=distance_extra)
        n_nom = "Scenario 3 - Flotte optimisee (cible " + str(round(temps_cible_h)) + "h)"

    n_distance_deneigement_m = _longueur_totale(G) + n_distance_extra_m
    detail("  [S3] " + str(n_n) + " vehicules (1 seul : "
           + str(round(n_temps_total_h, 1)) + "h)...")
    n_extra = {"temps_un_vehicule_h": round(n_temps_total_h, 2)}
    if temps_cible_h is not None:
        n_extra["temps_cible_h"] = temps_cible_h
    return _resultat_depuis_morceaux(n_nom, G, n_morceaux, n_distance_deneigement_m,
                                     n_distance_extra_m, n_extra)
