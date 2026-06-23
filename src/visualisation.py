import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
from matplotlib.lines import Line2D

NOMS_SECTEURS = {
    "nabeul_centre": "Nabeul Centre",
    "dar_chaabane":  "Dar Chaabane",
    "beni_khiar":    "Beni Khiar",
}

STYLE_POI = {
    "marketplace":     ("#e41a1c", "P", "Marche"),
    "market":          ("#e41a1c", "P", "Marche"),
    "hospital":        ("#ff7f00", "H", "Hopital"),
    "clinic":          ("#fdbf6f", "x", "Clinique"),
    "school":          ("#4daf4a", "o", "Ecole"),
    "mosque":          ("#377eb8", "^", "Mosquee"),
    "place_of_worship": ("#377eb8", "^", "Lieu de culte"),
    "restaurant":      ("#984ea3", "D", "Restaurant"),
}

PALETTE_ZONES = [
    "#1f78b4", "#e6550d", "#33a02c", "#6a3d9a", "#e31a1c",
    "#ff7f00", "#b15928", "#a6cee3", "#fb9a99", "#cab2d6",
    "#b2df8a", "#fdbf6f", "#1b9e77", "#d95f02", "#7570b3",
    "#66a61e", "#e7298a", "#a6761d", "#666666", "#16a085",
]


def dessiner_carte(G, nom_secteur, fichier, compteur=None, zones=None, pois=None,
                   nom_scenario=None, aretes_prio=None):
    """dessine la carte du circuit de collecte.
    compteur : passages par rue orientee (bleu = prevu, rouge = doublon).
    zones    : dict (u,v) -> nom vehicule (une couleur par camion).
    aretes_prio : rues traitees en premier (scenario 2), surlignees en pointille."""
    n_fig, n_ax = plt.subplots(figsize=(10, 10))
    n_fig.patch.set_facecolor("white")
    n_ax.set_facecolor("white")

    n_legende = []

    if zones is not None:
        _dessiner_aretes_par_zone(G, n_ax, zones, n_legende)
    else:
        _dessiner_aretes_par_doublon(G, n_ax, compteur, n_legende)

    if aretes_prio:
        _dessiner_aretes_prioritaires(G, n_ax, aretes_prio, n_legende)

    if pois:
        _dessiner_pois(G, n_ax, pois, n_legende)

    n_ax.set_aspect("equal")
    n_ax.set_xticks([])
    n_ax.set_yticks([])
    n_spines = list(n_ax.spines.values())
    n_si = 0
    while n_si < len(n_spines):
        n_spines[n_si].set_visible(False)
        n_si += 1

    n_titre = NOMS_SECTEURS.get(nom_secteur, nom_secteur.replace("_", " ").title())
    if nom_scenario:
        n_titre = n_titre + " - " + nom_scenario
    n_ax.set_title("Circuit de collecte - " + n_titre, fontsize=14, fontweight="bold")
    n_ax.autoscale()

    if n_legende:
        n_ax.legend(handles=n_legende, loc="upper left", bbox_to_anchor=(1.01, 1),
                    fontsize=8, framealpha=1.0)

    plt.savefig(fichier, dpi=150, bbox_inches="tight")
    plt.close()


def _dessiner_aretes_par_doublon(G, ax, compteur, legende):
    """rues en bleu (passages prevus), rouge (doublons), gris (manquantes)"""
    n_prevu = {}
    n_reel  = {}
    n_aretes = list(G.edges())
    n_i = 0
    while n_i < len(n_aretes):
        n_u, n_v = n_aretes[n_i]
        n_cle = (min(n_u, n_v), max(n_u, n_v))
        n_prevu[n_cle] = n_prevu.get(n_cle, 0) + 1
        if compteur is not None:
            n_reel[n_cle] = n_reel.get(n_cle, 0) + compteur.get((n_u, n_v), 0)
        n_i += 1

    n_segments_double  = []
    n_segments_simple  = []
    n_segments_manque  = []
    n_deja = set()
    n_i = 0
    while n_i < len(n_aretes):
        n_u, n_v = n_aretes[n_i]
        n_cle = (min(n_u, n_v), max(n_u, n_v))
        if n_cle not in n_deja:
            n_deja.add(n_cle)
            n_seg = [(G.nodes[n_u]["x"], G.nodes[n_u]["y"]),
                     (G.nodes[n_v]["x"], G.nodes[n_v]["y"])]
            if compteur is None:
                n_segments_simple.append(n_seg)
            elif n_reel.get(n_cle, 0) == 0:
                n_segments_manque.append(n_seg)
            elif n_reel[n_cle] > n_prevu[n_cle]:
                n_segments_double.append(n_seg)
            else:
                n_segments_simple.append(n_seg)
        n_i += 1

    if n_segments_manque:
        ax.add_collection(LineCollection(n_segments_manque, colors="#cccccc",
                                         linewidths=0.6, zorder=1))
    if n_segments_simple:
        ax.add_collection(LineCollection(n_segments_simple, colors="#1f78b4",
                                         linewidths=0.8, zorder=1))
    if n_segments_double:
        ax.add_collection(LineCollection(n_segments_double, colors="#e31a1c",
                                         linewidths=1.8, zorder=2))

    if compteur is not None:
        legende.append(Line2D([0], [0], color="#1f78b4", lw=2,
                              label="Rue parcourue (prevu)"))
        legende.append(Line2D([0], [0], color="#e31a1c", lw=2,
                              label="Rue parcourue en trop (doublon)"))
        if n_segments_manque:
            legende.append(Line2D([0], [0], color="#cccccc", lw=2,
                                  label="Rue non couverte"))


def _dessiner_aretes_par_zone(G, ax, zones, legende):
    """une couleur par vehicule"""
    n_noms_zones_set = set(zones.values())
    n_noms_zones_list = list(n_noms_zones_set)

    def _numero(n_nom):
        n_morceaux = n_nom.split()
        if n_morceaux and n_morceaux[-1].isdigit():
            return int(n_morceaux[-1])
        return 0

    n_noms_zones_list.sort(key=_numero)

    n_couleur_de = {}
    n_zi = 0
    while n_zi < len(n_noms_zones_list):
        n_couleur_de[n_noms_zones_list[n_zi]] = PALETTE_ZONES[n_zi % len(PALETTE_ZONES)]
        n_zi += 1

    n_segs_par_zone = {}
    n_zi = 0
    while n_zi < len(n_noms_zones_list):
        n_segs_par_zone[n_noms_zones_list[n_zi]] = []
        n_zi += 1
    n_segs_aucune = []

    n_aretes = list(G.edges())
    n_i = 0
    while n_i < len(n_aretes):
        n_u, n_v = n_aretes[n_i]
        n_seg = [(G.nodes[n_u]["x"], G.nodes[n_u]["y"]),
                 (G.nodes[n_v]["x"], G.nodes[n_v]["y"])]
        n_nom_zone = zones.get((min(n_u, n_v), max(n_u, n_v)))
        if n_nom_zone in n_segs_par_zone:
            n_segs_par_zone[n_nom_zone].append(n_seg)
        else:
            n_segs_aucune.append(n_seg)
        n_i += 1

    if n_segs_aucune:
        ax.add_collection(LineCollection(n_segs_aucune, colors="#cccccc",
                                         linewidths=0.6, zorder=1))
    n_zi = 0
    while n_zi < len(n_noms_zones_list):
        n_nom = n_noms_zones_list[n_zi]
        ax.add_collection(LineCollection(n_segs_par_zone[n_nom],
                                         colors=[n_couleur_de[n_nom]],
                                         linewidths=1.2, zorder=2))
        n_zi += 1

    if len(n_noms_zones_list) <= 8:
        n_zi = 0
        while n_zi < len(n_noms_zones_list):
            n_nom = n_noms_zones_list[n_zi]
            legende.append(Line2D([0], [0], color=n_couleur_de[n_nom], lw=2, label=n_nom))
            n_zi += 1
    else:
        legende.append(Line2D([0], [0], color=PALETTE_ZONES[0], lw=2,
                              label=str(len(n_noms_zones_list)) + " vehicules (1 couleur = 1 camion)"))
    if n_segs_aucune:
        legende.append(Line2D([0], [0], color="#cccccc", lw=2, label="Rue non couverte"))


def _dessiner_aretes_prioritaires(G, ax, aretes_prio, legende):
    """surligne en pointille les rues traitees en priorite (marches, mosquees)"""
    n_segments = []
    n_deja = set()
    n_aretes = list(G.edges())
    n_i = 0
    while n_i < len(n_aretes):
        n_u, n_v = n_aretes[n_i]
        n_cle = (min(n_u, n_v), max(n_u, n_v))
        if n_cle not in n_deja:
            n_deja.add(n_cle)
            if (n_u, n_v) in aretes_prio or (n_v, n_u) in aretes_prio:
                n_segments.append([(G.nodes[n_u]["x"], G.nodes[n_u]["y"]),
                                   (G.nodes[n_v]["x"], G.nodes[n_v]["y"])])
        n_i += 1

    if n_segments:
        ax.add_collection(LineCollection(n_segments, colors="black", linewidths=2.0,
                                         linestyles="dotted", zorder=2.5))
        legende.append(Line2D([0], [0], color="black", lw=2, linestyle="dotted",
                              label="Zone prioritaire (marche/mosquee)"))


def _dessiner_pois(G, ax, pois, legende):
    """affiche les POI sur la carte avec une icone par type"""
    n_noeuds = list(G.nodes())
    n_xs_g = []
    n_ys_g = []
    n_ni = 0
    while n_ni < len(n_noeuds):
        n_xs_g.append(G.nodes[n_noeuds[n_ni]]["x"])
        n_ys_g.append(G.nodes[n_noeuds[n_ni]]["y"])
        n_ni += 1

    n_xmin = min(n_xs_g)
    n_xmax = max(n_xs_g)
    n_ymin = min(n_ys_g)
    n_ymax = max(n_ys_g)

    n_pois_zone = []
    n_pi = 0
    while n_pi < len(pois):
        n_lat, n_lon, n_type = pois[n_pi]
        if n_xmin <= n_lon <= n_xmax and n_ymin <= n_lat <= n_ymax:
            n_pois_zone.append((n_lat, n_lon, n_type))
        n_pi += 1

    n_groupes = {}
    n_pi = 0
    while n_pi < len(n_pois_zone):
        n_lat, n_lon, n_type = n_pois_zone[n_pi]
        if n_type not in n_groupes:
            n_groupes[n_type] = []
        n_groupes[n_type].append((n_lon, n_lat))
        n_pi += 1

    n_types = list(n_groupes.keys())
    n_ti = 0
    while n_ti < len(n_types):
        n_type = n_types[n_ti]
        n_pts = n_groupes[n_type]
        if n_type in STYLE_POI:
            n_couleur, n_marqueur, n_libelle = STYLE_POI[n_type]
        else:
            n_couleur, n_marqueur, n_libelle = "#000000", "x", n_type
        n_xs = [p[0] for p in n_pts]
        n_ys = [p[1] for p in n_pts]
        ax.scatter(n_xs, n_ys, c=n_couleur, marker=n_marqueur, s=70,
                   edgecolors="black", linewidths=0.6, zorder=3)
        legende.append(Line2D([0], [0], marker=n_marqueur, color="w",
                               label=n_libelle, markerfacecolor=n_couleur,
                               markeredgecolor="black", markersize=8))
        n_ti += 1
