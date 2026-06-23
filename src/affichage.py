import sys

_TTY = sys.stdout.isatty()


def _c(code):
    if _TTY:
        return "\033[" + code + "m"
    return ""


RESET = _c("0")
GRAS  = _c("1")
GRIS  = _c("2")
CYAN  = _c("36")
VERT  = _c("32")
ROUGE = _c("31")
JAUNE = _c("33")


def titre(texte, largeur=60):
    print("\n" + GRAS + CYAN + "=" * largeur + RESET)
    print(GRAS + CYAN + "  " + texte + RESET)
    print(GRAS + CYAN + "=" * largeur + RESET)


def etape(texte):
    print("\n  " + GRAS + JAUNE + ">> " + texte + RESET)


def detail(texte):
    print("  " + GRIS + texte + RESET)


def ok(texte):
    print("  " + VERT + "[OK]" + RESET + " " + texte)


def alerte(texte):
    print("  " + ROUGE + "[!]" + RESET + " " + texte)


def tableau_comparaison(resultats):
    """affiche un tableau comparatif cout/km/temps pour chaque scenario"""
    n_colonnes = [("Scenario", 38), ("Cout (DT)", 9), ("km", 7), ("Temps", 7)]

    def n_ligne_bordure(n_gauche, n_milieu, n_droite):
        n_morceaux = []
        n_ci = 0
        while n_ci < len(n_colonnes):
            n_morceaux.append("-" * (n_colonnes[n_ci][1] + 2))
            n_ci += 1
        return "  " + n_gauche + n_milieu.join(n_morceaux) + n_droite

    n_haut = n_ligne_bordure("+", "+", "+")
    n_bas  = n_haut

    n_cellules = []
    n_ci = 0
    while n_ci < len(n_colonnes):
        n_nom_col = n_colonnes[n_ci][0]
        n_largeur = n_colonnes[n_ci][1]
        if n_ci == 0:
            n_cellules.append(" " + n_nom_col.ljust(n_largeur) + " ")
        else:
            n_cellules.append(" " + n_nom_col.rjust(n_largeur) + " ")
        n_ci += 1
    n_entete = "  |" + "|".join(n_cellules) + "|"

    n_cout_min = None
    n_ri = 0
    while n_ri < len(resultats):
        n_c = resultats[n_ri]["cout_total"]
        if n_cout_min is None or n_c < n_cout_min:
            n_cout_min = n_c
        n_ri += 1

    print(n_haut)
    print(n_entete)
    print(n_haut)

    n_ri = 0
    while n_ri < len(resultats):
        n_r = resultats[n_ri]
        n_nom    = n_r["nom"].split("-")[0].strip()
        n_cout   = n_r["cout_total"]
        n_km     = n_r.get("distance_km", n_r.get("distance_totale_m", 0) / 1000)
        n_heures = n_r.get("nb_heures", 0)

        n_col0 = " " + n_nom.ljust(38) + " "
        n_col1 = " " + str(round(n_cout)).rjust(9) + " "
        n_col2 = " " + str(round(n_km, 1)).rjust(7) + " "
        n_col3 = " " + (str(round(n_heures, 1)) + "h").rjust(7) + " "
        n_ligne = "  |" + n_col0 + "|" + n_col1 + "|" + n_col2 + "|" + n_col3 + "|"

        if n_cout == n_cout_min:
            print(VERT + GRAS + n_ligne + " <- moins cher" + RESET)
        else:
            print(n_ligne)
        n_ri += 1

    print(n_bas)
