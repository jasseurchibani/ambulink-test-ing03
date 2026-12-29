"""Choisit 3 points d'attente parmi 10 en testant les 120 combinaisons.

Une rue est couverte si l'ambulance la plus proche y arrive en 10 minutes ou moins.
Chaque zone est représentée par 40 rues résidentielles. Les appels prévus dans
la zone sont partagés à parts égales entre ses 40 rues.
"""

from itertools import combinations
from pathlib import Path

import pandas as pd

TEST2 = Path(__file__).resolve().parents[1]
FACTEUR_TRAFIC = 1.3     # hypothèse : trajets 30 % plus longs un vendredi soir
SEUIL = 10               # minutes
SEUILS = [8, 10, 12]
FACTEURS = [1.0, 1.3, 1.6]
EGALITE = 0.02           # à moins de 2 points d'écart, on considère les choix à égalité


def charger(usage):
    """Temps sans trafic (une ligne par rue, une colonne par point) et appels par rue."""
    rues = pd.read_csv(TEST2 / "data" / "temps_trajet.csv")
    rues = rues[rues["usage"] == usage].reset_index(drop=True)
    points = pd.read_csv(TEST2 / "data" / "points_attente.csv").set_index("code")
    prevision = pd.read_csv(TEST2 / "outputs" / "prevision_vendredi.csv").set_index("zone")
    rues_par_zone = rues["zone"].value_counts()
    poids = rues["zone"].map(prevision["appels_18h_22h"] / rues_par_zone)
    return rues[["zone"]], rues[points.index], poids, points, prevision


def couverture(temps, poids, choix, seuil):
    """Part des appels prévus dont la rue est à moins de `seuil` minutes d'un des points."""
    plus_proche = temps[list(choix)].min(axis=1)
    return poids[plus_proche <= seuil].sum() / poids.sum()


def tester_combinaisons(temps, poids):
    """Une ligne par combinaison de 3 points, avec sa couverture à 8, 10 et 12 minutes."""
    lignes = [{"choix": c, **{s: couverture(temps, poids, c, s) for s in SEUILS}}
              for c in combinations(temps.columns, 3)]
    t = pd.DataFrame(lignes)
    t["moyenne"] = t[SEUILS].mean(axis=1)
    return t.sort_values([SEUIL, "moyenne"], ascending=False).reset_index(drop=True)


def choisir(tableau):
    """Meilleure couverture à 10 min. À égalité (2 points), meilleure moyenne 8/10/12."""
    finalistes = tableau[tableau[SEUIL] >= tableau[SEUIL].max() - EGALITE]
    finalistes = finalistes.sort_values("moyenne", ascending=False)
    return finalistes, finalistes.iloc[0]["choix"]


def trois_zones_chargees(rues, temps, prevision):
    """Règle simple : un point par zone, le plus proche en moyenne, pour les 3 zones
    qui ont le plus d'appels prévus."""
    choix = []
    for zone in prevision["appels_18h_22h"].nlargest(3).index:
        moyenne = temps[rues["zone"] == zone].mean().drop(choix)
        choix.append(moyenne.idxmin())
    return tuple(choix)


def noms(choix, points):
    return " + ".join(points.loc[c, "nom"] for c in choix)


if __name__ == "__main__":
    rues, sans_trafic, poids, points, prevision = charger("placement")
    temps = sans_trafic * FACTEUR_TRAFIC

    tableau = tester_combinaisons(temps, poids)
    finalistes, choix = choisir(tableau)
    simple = trois_zones_chargees(rues, temps, prevision)
    print(f"{len(tableau)} combinaisons testées, {len(finalistes)} à égalité (2 points) :")
    for _, l in finalistes.iterrows():
        print(f"  {l[8]:.1%} {l[10]:.1%} {l[12]:.1%}  {'-'.join(l['choix']):12s} {noms(l['choix'], points)}")
    print("Choix retenu :", "-".join(choix), noms(choix, points))
    print("3 zones les plus chargées :", "-".join(simple), noms(simple, points))

    sortie = tableau.rename(columns={s: f"couverture_{s}min" for s in SEUILS})
    sortie["choix"] = sortie["choix"].str.join("-")
    sortie.round(4).to_csv(TEST2 / "outputs" / "combinaisons.csv", index=False)

    # Le choix change-t-il avec un autre seuil ou un autre trafic ?
    lignes = []
    for facteur in FACTEURS:
        t = tester_combinaisons(sans_trafic * facteur, poids)
        t.index = t["choix"].str.join("-")
        for s in SEUILS:
            notre = t.loc["-".join(choix), s]
            lignes.append({"facteur_trafic": facteur, "seuil_min": s,
                           "meilleure": t[s].idxmax(), "couverture_meilleure": t[s].max(),
                           "couverture_choix": notre,
                           "rang_choix": int((t[s] > notre + 1e-9).sum()) + 1})
    sensibilite = pd.DataFrame(lignes)
    sensibilite.round(4).to_csv(TEST2 / "outputs" / "sensibilite_placement.csv", index=False)
    print(sensibilite.round(3).to_string(index=False))
