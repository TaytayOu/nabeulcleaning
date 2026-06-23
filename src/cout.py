COUT_FIXE_PAR_VEHICULE = 200.0
COUT_PAR_KM            = 0.8
COUT_HORAIRE_NORMAL    = 5.0
COUT_HORAIRE_SUP       = 7.5
VITESSE_KMH            = 15.0


def calculer_cout_horaire(nb_heures):
    """cout du temps de travail en DT : tarif normal jusqu'a 8h, puis tarif
    heures supplementaires au-dela (conducteur + 2 ramasseurs)"""
    if nb_heures <= 8:
        return COUT_HORAIRE_NORMAL * nb_heures
    return COUT_HORAIRE_NORMAL * 8 + COUT_HORAIRE_SUP * (nb_heures - 8)


def calculer_cout(distance_m, nb_vehicules=1):
    """cout total en DT = cout fixe par vehicule + cout au km + cout des
    heures de travail"""
    n_distance_km = distance_m / 1000.0
    n_nb_heures   = n_distance_km / VITESSE_KMH

    n_cout_fixe  = nb_vehicules * COUT_FIXE_PAR_VEHICULE
    n_cout_km    = COUT_PAR_KM * n_distance_km
    n_cout_heure = calculer_cout_horaire(n_nb_heures)

    return {
        "distance_km":  round(n_distance_km, 2),
        "nb_heures":    round(n_nb_heures, 2),
        "nb_vehicules": nb_vehicules,
        "cout_fixe":    round(n_cout_fixe, 2),
        "cout_km":      round(n_cout_km, 2),
        "cout_horaire": round(n_cout_heure, 2),
        "cout_total":   round(n_cout_fixe + n_cout_km + n_cout_heure, 2),
    }
