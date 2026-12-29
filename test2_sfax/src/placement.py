"""Choisit 3 points d'attente parmi 10 en testant les 120 combinaisons, deux fois.

Calcul 1 : les 3 ambulances sont libres. Une rue est couverte si l'ambulance la
           plus proche y arrive en 10 minutes ou moins.
Calcul 2 : une ambulance en mission n'est plus disponible. On simule 1000 soirées
           et on compte les appels servis en 10 minutes ou moins.

Le calcul 2 donne la réponse finale. Les deux utilisent la prévision et les rues
"placement" ; les rues "simulation" restent cachées jusqu'à la preuve.
"""

from itertools import combinations

import numpy as np
import pandas as pd

from prevision import TEST2
from simulation import simuler, tirer_soirees

FACTEUR_TRAFIC = 1.3     # hypothèse : trajets 30 % plus longs un vendredi soir
SEUIL = 10               # minutes
SEUILS = [8, 10, 12]
FACTEURS = [1.0, 1.3, 1.6]
EGALITE = 0.02           # à moins de 2 points d'écart, on considère les choix à égalité
N_SOIREES = 1000
SEED = 11


def charger(usage):
    """Rues, temps sans trafic (une colonne par point), points d'attente et prévision."""
    rues = pd.read_csv(TEST2 / "data" / "temps_trajet.csv")
    rues = rues[rues["usage"] == usage].reset_index(drop=True)
    points = pd.read_csv(TEST2 / "data" / "points_attente.csv").set_index("code")
    prevision = pd.read_csv(TEST2 / "outputs" / "prevision_vendredi.csv").set_index("zone")
    return rues[["zone"]], rues[points.index], points, prevision["appels_18h_22h"]


def couverture(rues, temps, prevus, choix, seuil):
    """Calcul 1 : part des appels prévus à moins de `seuil` minutes d'un des points.
    Les appels d'une zone sont partagés à parts égales entre ses 40 rues."""
    poids = rues["zone"].map(prevus / rues["zone"].value_counts())
    plus_proche = temps[list(choix)].min(axis=1)
    return poids[plus_proche <= seuil].sum() / poids.sum()


def calcul_1(rues, temps, prevus):
    """Une ligne par combinaison : couverture à 8, 10 et 12 minutes, ambulances libres."""
    return pd.DataFrame([{"choix": c, **{s: couverture(rues, temps, prevus, c, s) for s in SEUILS}}
                         for c in combinations(temps.columns, 3)])


def calcul_2(temps, appels):
    """Une ligne par combinaison : part des appels servis en 8, 10 et 12 minutes."""
    lignes = []
    for c in combinations(temps.columns, 3):
        reponses = simuler(appels, c, temps)
        lignes.append({"choix": c, **{s: np.mean(reponses <= s) for s in SEUILS}})
    return pd.DataFrame(lignes)


def choisir(tableau):
    """Le meilleur à 10 min. À égalité (2 points), la meilleure moyenne sur 8, 10 et 12."""
    finalistes = tableau[tableau[SEUIL] >= tableau[SEUIL].max() - EGALITE].copy()
    finalistes["moyenne"] = finalistes[SEUILS].mean(axis=1)
    finalistes = finalistes.sort_values("moyenne", ascending=False).reset_index(drop=True)
    return finalistes, finalistes.loc[0, "choix"]


def trois_zones_chargees(rues, temps, prevus):
    """Règle simple : pour les 3 zones qui ont le plus d'appels prévus, le point
    le plus proche en moyenne."""
    choix = []
    for zone in prevus.nlargest(3).index:
        moyenne = temps[rues["zone"] == zone].mean().drop(choix)
        choix.append(moyenne.idxmin())
    return tuple(choix)


def afficher(titre, finalistes, points):
    print(titre)
    for _, l in finalistes.iterrows():
        print(f"  8 min {l[8]:.1%} | 10 min {l[10]:.1%} | 12 min {l[12]:.1%} | {'-'.join(l['choix'])} : "
              + " + ".join(points.loc[list(l["choix"]), "nom"]))


if __name__ == "__main__":
    rues, sans_trafic, points, prevus = charger("placement")
    temps = sans_trafic * FACTEUR_TRAFIC
    appels = tirer_soirees(N_SOIREES, rues, prevus, np.random.default_rng(SEED))

    libres = calcul_1(rues, temps, prevus)
    occupees = calcul_2(temps, appels)
    finalistes_1, premier = choisir(libres)
    finalistes_2, choix = choisir(occupees)
    afficher("Calcul 1, ambulances toutes libres, choix à égalité :", finalistes_1, points)
    afficher("Calcul 2, ambulances parfois en mission, choix à égalité :", finalistes_2, points)

    # Les 4 placements que la preuve va comparer
    centre = max(["P1", "P2"], key=lambda p: couverture(rues, temps, prevus, (p,), SEUIL))
    placements = pd.DataFrame([
        ("Notre choix", choix),
        ("Calcul 1 seul", premier),
        ("3 zones les plus chargées", trois_zones_chargees(rues, temps, prevus)),
        ("Les 3 au centre", (centre,) * 3),
    ], columns=["placement", "points"])
    placements["points"] = placements["points"].str.join("-")
    placements.to_csv(TEST2 / "outputs" / "placements.csv", index=False)
    print(placements.to_string(index=False))

    tableau = libres.merge(occupees, on="choix", suffixes=("min_libres", "min_occupees"))
    tableau["choix"] = tableau["choix"].str.join("-")
    tableau.sort_values("10min_occupees", ascending=False).round(4).to_csv(
        TEST2 / "outputs" / "combinaisons.csv", index=False)

    # Le choix final change-t-il avec un autre seuil ou un autre trafic ?
    lignes = []
    for facteur in FACTEURS:
        t = occupees if facteur == FACTEUR_TRAFIC else calcul_2(sans_trafic * facteur, appels)
        t.index = t["choix"].str.join("-")
        for s in SEUILS:
            notre = t.loc["-".join(choix), s]
            lignes.append({"facteur_trafic": facteur, "seuil_min": s, "meilleur": t[s].idxmax(),
                           "part_meilleur": t[s].max(), "part_notre_choix": notre,
                           "rang_notre_choix": int((t[s] > notre).sum()) + 1})
    sensibilite = pd.DataFrame(lignes)
    sensibilite.round(4).to_csv(TEST2 / "outputs" / "sensibilite_choix.csv", index=False)
    print(sensibilite.round(3).to_string(index=False))
