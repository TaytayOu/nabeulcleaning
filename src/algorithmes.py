import networkx as nx

from .affichage import detail


def trouver_noeuds_impairs(G):
    """renvoie la liste des intersections qui ont un degre impair
    (un nombre impair de rues qui partent de ce noeud)"""
    noeuds_impairs = []
    for n, deg in G.degree():
        if deg % 2 != 0:
            noeuds_impairs.append(n)
    return noeuds_impairs


def dijkstra_entre_impairs(G, noeuds_impairs):
    """calcule le plus court chemin entre chaque paire de noeuds impairs,
    avec dijkstra. on ne garde qu'une seule fois chaque paire (a,b)/(b,a)"""
    chemins = {}
    for source in noeuds_impairs:
        distances, routes = nx.single_source_dijkstra(G, source, weight="length")
        for cible in noeuds_impairs:
            if cible <= source:
                continue
            if cible in distances:
                chemins[(source, cible)] = (distances[cible], routes[cible])
    return chemins


def apparier_noeuds_impairs(noeuds_impairs, chemins):
    """construit un graphe complet entre les noeuds impairs (poids =
    distance du plus court chemin) et trouve le couplage de poids minimum,
    c'est a dire la facon d'associer les noeuds 2 par 2 qui coute le moins"""
    graphe_couplage = nx.Graph()
    graphe_couplage.add_nodes_from(noeuds_impairs)
    for (source, cible), (distance, _) in chemins.items():
        graphe_couplage.add_edge(source, cible, weight=distance)
    return nx.min_weight_matching(graphe_couplage)


def augmenter_graphe(G, couplage, chemins):
    """duplique les rues sur les chemins du couplage, pour que tous les
    noeuds aient un degre pair (necessaire pour avoir un circuit eulerien)"""
    G_aug = nx.MultiGraph(G)
    distance_extra = 0.0
    for (a, b) in couplage:
        cle = (min(a, b), max(a, b))
        if cle not in chemins:
            continue
        dist, chemin = chemins[cle]
        distance_extra += dist
        for i in range(len(chemin) - 1):
            u, v = chemin[i], chemin[i + 1]
            G_aug.add_edge(u, v, length=G[u][v]["length"])
    return G_aug, distance_extra


def compter_passages(circuit):
    """compte combien de fois chaque rue apparait dans un circuit"""
    compteur = {}
    for u, v in circuit:
        cle = (min(u, v), max(u, v))
        compteur[cle] = compteur.get(cle, 0) + 1
    return compteur


def verifier_couverture(G, circuit):
    """compte combien de fois chaque rue est parcourue dans le circuit,
    et liste les rues du graphe qui ne sont jamais parcourues"""
    compteur = compter_passages(circuit)

    manquantes = []
    for u, v in G.edges():
        cle = (min(u, v), max(u, v))
        if cle not in compteur:
            manquantes.append(cle)

    return compteur, manquantes


def histogramme_passages(compteur, titre, fichier):
    """fait un histogramme du nombre de rues parcourues 1 fois, 2 fois, etc."""
    import matplotlib.pyplot as plt
    from collections import Counter

    freq = Counter(compteur.values())
    valeurs = sorted(freq.keys())

    plt.figure()
    plt.bar(valeurs, [freq[v] for v in valeurs], color="steelblue")
    plt.xlabel("Nombre de passages sur la rue")
    plt.ylabel("Nombre de rues")
    plt.title(titre)
    plt.xticks(valeurs)
    plt.savefig(fichier, dpi=150, bbox_inches="tight")
    plt.close()


def postier_chinois(G):
    """algorithme du postier chinois : trouve le circuit le plus court qui
    passe par toutes les rues au moins une fois (en repassant le moins
    possible sur les memes rues)"""
    distance_base = 0.0
    for u, v, d in G.edges(data=True):
        distance_base += d["length"]

    noeuds_impairs = trouver_noeuds_impairs(G)

    detail(f"    Noeuds impairs: {len(noeuds_impairs)}")

    if not noeuds_impairs:
        circuit = list(nx.eulerian_circuit(nx.MultiGraph(G)))
        return circuit, distance_base, 0.0

    detail(f"    Dijkstra entre {len(noeuds_impairs)} noeuds impairs...")
    chemins = dijkstra_entre_impairs(G, noeuds_impairs)

    detail(f"    Couplage de poids minimum...")
    couplage = apparier_noeuds_impairs(noeuds_impairs, chemins)

    G_aug, distance_extra = augmenter_graphe(G, couplage, chemins)

    detail(f"    Circuit eulerien...")
    circuit = list(nx.eulerian_circuit(G_aug))

    return circuit, distance_base + distance_extra, distance_extra


def desequilibre_des_noeuds(D):
    """pour chaque intersection, calcule la difference entre le nombre de
    rues qui en partent et le nombre de rues qui y arrivent. si c'est
    positif il y a trop de departs, si c'est negatif trop d'arrivees. pour
    qu'un circuit eulerien oriente existe il faut que tout soit a zero"""
    surplus = {}
    for n in D.nodes():
        surplus[n] = D.out_degree(n) - D.in_degree(n)
    return surplus


def equilibrer_graphe_oriente(D):
    """rajoute des passages en double pour que chaque intersection ait
    autant de rues qui arrivent que de rues qui partent. on relie les
    intersections qui ont trop d'arrivees a celles qui ont trop de departs
    par les plus courts chemins (en respectant le sens des rues), et on
    choisit la combinaison la moins chere avec un probleme de flot de cout
    minimum. renvoie le graphe complete et la distance ajoutee en double"""
    surplus = desequilibre_des_noeuds(D)

    sources = []  # trop d'arrivees : il manque des departs
    puits = []    # trop de departs : il manque des arrivees
    for n, s in surplus.items():
        if s < 0:
            sources.append(n)
        elif s > 0:
            puits.append(n)

    if not sources:
        return nx.MultiDiGraph(D), 0.0

    # plus courts chemins orientes depuis chaque intersection desequilibree
    distances = {}
    chemins = {}
    for s in sources:
        dist, route = nx.single_source_dijkstra(D, s, weight="length")
        distances[s] = dist
        chemins[s] = route

    # on cherche combien de passages relier de chaque source vers chaque
    # puits pour que tout soit equilibre au moindre cout
    capacite = 0
    for p in puits:
        capacite += surplus[p]

    aux = nx.DiGraph()
    for n in sources + puits:
        aux.add_node(n, demand=surplus[n])
    for s in sources:
        for p in puits:
            if p in distances[s]:
                aux.add_edge(s, p, capacity=capacite, weight=int(distances[s][p]))

    flot = nx.min_cost_flow(aux)

    D_aug = nx.MultiDiGraph(D)
    distance_extra = 0.0
    for s in sources:
        for p, nb in flot[s].items():
            if nb <= 0:
                continue
            chemin = chemins[s][p]
            for _ in range(nb):
                for i in range(len(chemin) - 1):
                    a, b = chemin[i], chemin[i + 1]
                    D_aug.add_edge(a, b, length=D[a][b]["length"])
                    distance_extra += D[a][b]["length"]

    return D_aug, distance_extra


def postier_chinois_oriente(D):
    """version orientee du postier chinois : trouve un circuit qui parcourt
    toutes les rues en respectant leur sens de circulation. les rues a sens
    unique ne sont prises que dans le bon sens, les rues a double sens sont
    parcourues une fois dans chaque sens. D doit etre fortement connexe"""
    distance_base = 0.0
    for u, v, d in D.edges(data=True):
        distance_base += d["length"]

    detail(f"    Equilibrage du graphe oriente...")
    D_aug, distance_extra = equilibrer_graphe_oriente(D)

    detail(f"    Circuit eulerien oriente...")
    circuit = list(nx.eulerian_circuit(D_aug))

    return circuit, distance_base + distance_extra, distance_extra


def compter_passages_oriente(circuit):
    """compte combien de fois chaque rue orientee (un sens precis) est
    parcourue dans un circuit"""
    compteur = {}
    for u, v in circuit:
        cle = (u, v)
        compteur[cle] = compteur.get(cle, 0) + 1
    return compteur


def verifier_couverture_oriente(D, circuit):
    """verifie que chaque rue orientee du graphe est parcourue au moins une
    fois en respectant le sens, et liste celles qui sont oubliees"""
    compteur = compter_passages_oriente(circuit)

    manquantes = []
    for u, v in D.edges():
        if (u, v) not in compteur:
            manquantes.append((u, v))

    return compteur, manquantes


def bandes_geographiques(G, n):
    """decoupe le quartier en n bandes geographiques de meme longueur totale
    (par exemple n bandes nord-sud). on choisit l'axe le plus long du quartier
    (largeur ou hauteur) pour avoir des bandes a peu pres carrees plutot que de
    longues lanieres. renvoie l'axe choisi ('x' = est-ouest ou 'y' = nord-sud)
    et les n-1 seuils qui separent les bandes"""
    if n <= 1:
        return "x", []

    xs = []
    ys = []
    for noeud, d in G.nodes(data=True):
        xs.append(d["x"])
        ys.append(d["y"])
    largeur = max(xs) - min(xs)
    hauteur = max(ys) - min(ys)
    if largeur >= hauteur:
        axe = "x"
    else:
        axe = "y"

    positions = []
    for u, v, d in G.edges(data=True):
        milieu = (G.nodes[u][axe] + G.nodes[v][axe]) / 2
        positions.append((milieu, d["length"]))
    positions.sort()

    longueur_totale = 0.0
    for _, longueur in positions:
        longueur_totale += longueur

    seuils = []
    seuil_unite = longueur_totale / n
    cumul = 0.0
    for milieu, longueur in positions:
        cumul += longueur
        while len(seuils) < n - 1 and cumul >= seuil_unite * (len(seuils) + 1):
            seuils.append(milieu)
    return axe, seuils


def partition_aretes(G, axe, seuils):
    """repartit les rues de G en bandes geographiques nord-sud ou est-ouest
    (calculees par bandes_geographiques), selon la position du milieu de
    chaque rue. renvoie une liste de listes de rues (u, v, d), une par bande.
    chaque rue de G se retrouve dans exactement une bande : aucune rue n'est
    oubliee ni dedoublee"""
    n = len(seuils) + 1
    zones = []
    for _ in range(n):
        zones.append([])

    for u, v, d in G.edges(data=True):
        milieu = (G.nodes[u][axe] + G.nodes[v][axe]) / 2
        bande = 0
        for seuil in seuils:
            if milieu < seuil:
                break
            bande += 1
        zones[bande].append((u, v, d))
    return zones
