"""Compare notre choix à 3 autres placements, puis teste la règle de décision
prévue après un mois.

Pour ne pas avantager notre choix :
  - les appels tombent sur d'autres rues que celles qui ont servi à choisir ;
  - leur nombre vient des vrais paramètres du générateur, pas de la prévision ;
  - tous les placements reçoivent exactement les mêmes appels.
"""

import numpy as np
import pandas as pd

import placement as pl
from prevision import TEST2
from simulation import DEPART, OCCUPATION, simuler, tirer_soirees, vrais_appels_moyens

SEED = 2026
N_SOIREES = 1000
N_MOIS = 1000
GRAINES_RANG = [1, 2, 3]  # rang parmi les 120 : 3 tirages de 4000 soirées
GAIN_MIN = 0.10        # règle après un mois : gain d'au moins 10 points
VENDREDIS_MIN = 3      # et meilleur au moins 3 vendredis sur 4


def par_soiree(appels, valeurs, n):
    """Additionne une valeur par appel, soirée par soirée."""
    return np.bincount([a[0] for a in appels], weights=valeurs, minlength=n)


def ecart_avec_intervalle(appels, a, b, n, rng):
    """Écart de part sous 10 min entre a et b, avec un intervalle à 95 % (bootstrap) :
    on retire 2000 fois n soirées au hasard et on regarde comment l'écart varie."""
    gain = par_soiree(appels, (a <= pl.SEUIL).astype(float) - (b <= pl.SEUIL), n)
    nombre = par_soiree(appels, np.ones(len(a)), n)
    tirages = rng.integers(0, n, size=(2000, n))
    ecarts = gain[tirages].sum(axis=1) / nombre[tirages].sum(axis=1)
    return gain.sum() / nombre.sum(), *np.percentile(ecarts, [2.5, 97.5])


def part_de_changements(appels, reel, autres, n):
    """Part des mois (4 vendredis) où la règle demande de quitter le placement réel."""
    nombre = par_soiree(appels, np.ones(len(reel)), n).reshape(-1, 4)
    ok_reel = par_soiree(appels, reel <= pl.SEUIL, n).reshape(-1, 4)
    changer = np.zeros(len(nombre), dtype=bool)
    for autre in autres:
        ok = par_soiree(appels, autre <= pl.SEUIL, n).reshape(-1, 4)
        gain = (ok - ok_reel).sum(axis=1) / nombre.sum(axis=1)
        changer |= (gain >= GAIN_MIN) & ((ok > ok_reel).sum(axis=1) >= VENDREDIS_MIN)
    return changer.mean()


if __name__ == "__main__":
    rng = np.random.default_rng(SEED)
    placements = pd.read_csv(TEST2 / "outputs" / "placements.csv").set_index("placement")["points"]
    placements = placements.str.split("-").to_dict()
    rues, sans_trafic, _, prevus = pl.charger("simulation")
    temps = sans_trafic * pl.FACTEUR_TRAFIC
    moyennes = vrais_appels_moyens()

    # 1. Comparaison principale
    appels = tirer_soirees(N_SOIREES, rues, moyennes, rng)
    print(f"{N_SOIREES} soirées, {len(appels) / N_SOIREES:.1f} appels par soirée en moyenne")
    reponses = {nom: simuler(appels, c, temps) for nom, c in placements.items()}
    lignes = []
    for nom, c in placements.items():
        r = reponses[nom]
        ecart, bas, haut = ecart_avec_intervalle(appels, reponses["Notre choix"], r, N_SOIREES, rng)
        lignes.append({"placement": nom, "points": "-".join(c),
                       "libres_10min": pl.couverture(rues, temps, moyennes, c, pl.SEUIL),
                       **{f"simulation_{s}min": np.mean(r <= s) for s in pl.SEUILS},
                       "reponse_mediane": np.median(r), "reponse_p90": np.percentile(r, 90),
                       "avance_notre_choix": ecart, "avance_bas": bas, "avance_haut": haut})
    resultats = pd.DataFrame(lignes)
    resultats.round(4).to_csv(TEST2 / "outputs" / "resultats.csv", index=False)
    print(resultats.round(3).to_string(index=False))

    # Détail par zone : une bonne moyenne peut cacher une zone mal servie
    detail = pd.DataFrame({"zone": rues["zone"].to_numpy()[[a[2] for a in appels]],
                           "reponse": reponses["Notre choix"]})
    par_zone = detail.groupby("zone")["reponse"].agg(
        appels="size", part_10min=lambda r: np.mean(r <= pl.SEUIL), mediane="median")
    par_zone.round(3).to_csv(TEST2 / "outputs" / "detail_par_zone.csv")
    print("\nNotre choix, zone par zone\n" + par_zone.round(3).to_string())

    # 2. Rang de notre choix parmi les 120, et règle simple avec une prévision parfaite
    scores = pl.calcul_2(temps, appels).set_index("choix")[pl.SEUIL]
    notre = scores[tuple(placements["Notre choix"])].item()
    print(f"\nRang de notre choix sur 120 : {(scores > notre).sum() + 1}. "
          f"Meilleur : {'-'.join(scores.idxmax())} avec {scores.max():.1%}")

    # Avec 1000 soirées, des combinaisons proches peuvent changer d'ordre par hasard.
    # On refait donc le classement avec 4000 soirées et 3 graines différentes.
    lignes = []
    for graine in GRAINES_RANG:
        a = tirer_soirees(4000, rues, moyennes, np.random.default_rng(graine))
        t = pl.calcul_2(temps, a)
        t.index = t["choix"].str.join("-")
        notre, premier = (t.loc["-".join(placements[p]), pl.SEUIL]
                          for p in ["Notre choix", "Calcul 1 seul"])
        lignes.append({"graine": graine, "rang_notre_choix": (t[pl.SEUIL] > notre).sum() + 1,
                       "part_notre_choix": notre, "meilleur": t[pl.SEUIL].idxmax(),
                       "part_meilleur": t[pl.SEUIL].max(), "retard": t[pl.SEUIL].max() - notre,
                       "rang_calcul_1_seul": (t[pl.SEUIL] > premier).sum() + 1})
    rangs = pd.DataFrame(lignes)
    rangs.round(4).to_csv(TEST2 / "outputs" / "rang_120.csv", index=False)
    print("\nRang avec 4000 soirées\n" + rangs.round(4).to_string(index=False) + "\n")

    rues_p, sans_trafic_p, _, _ = pl.charger("placement")
    print("Règle des 3 zones avec les vrais volumes :",
          "-".join(pl.trois_zones_chargees(rues_p, sans_trafic_p, moyennes)))

    # 3. Sensibilité : nombre d'appels, durée d'occupation, trafic, délai avant le départ
    scenarios = [("base", None, OCCUPATION, pl.FACTEUR_TRAFIC, DEPART),
                 ("4 appels par soirée", 4, OCCUPATION, pl.FACTEUR_TRAFIC, DEPART),
                 ("9 appels par soirée", 9, OCCUPATION, pl.FACTEUR_TRAFIC, DEPART),
                 ("occupation 30 min", None, 30, pl.FACTEUR_TRAFIC, DEPART),
                 ("occupation 60 min", None, 60, pl.FACTEUR_TRAFIC, DEPART),
                 ("trafic x 1,0", None, OCCUPATION, 1.0, DEPART),
                 ("trafic x 1,6", None, OCCUPATION, 1.6, DEPART),
                 ("départ 2 min", None, OCCUPATION, pl.FACTEUR_TRAFIC, 2)]
    lignes = []
    for nom, total, occupation, facteur, depart in scenarios:
        a = appels
        if total:
            a = tirer_soirees(N_SOIREES, rues, moyennes * total / moyennes.sum(), rng)
        lignes.append({"scenario": nom, **{
            p: np.mean(simuler(a, c, sans_trafic * facteur, occupation, depart) <= pl.SEUIL)
            for p, c in placements.items()}})
    sensibilite = pd.DataFrame(lignes)
    sensibilite.round(4).to_csv(TEST2 / "outputs" / "sensibilite_preuve.csv", index=False)
    print("\n" + sensibilite.round(3).to_string(index=False))

    # 4. Chiffres complémentaires cités dans le rapport
    def une_partie(c):
        """Couverture moyenne quand une des 3 ambulances est déjà en mission."""
        return np.mean([pl.couverture(rues, temps, moyennes, [p for p in c if p != x], pl.SEUIL)
                        for x in c])

    combinaisons = pd.read_csv(TEST2 / "outputs" / "combinaisons.csv")
    avec_thyna = combinaisons[combinaisons["choix"].str.contains("P8")]["10min_occupees"].max()
    quatre = simuler(appels, placements["Notre choix"] + ["P8"], temps)
    complements = pd.Series({
        "une ambulance partie, notre choix": une_partie(placements["Notre choix"]),
        "une ambulance partie, calcul 1 seul": une_partie(placements["Calcul 1 seul"]),
        "pendant le choix, meilleure combinaison": combinaisons["10min_occupees"].max(),
        "pendant le choix, meilleure combinaison avec Thyna": avec_thyna,
        "4e ambulance à Thyna, part servie en 10 min": np.mean(quatre <= pl.SEUIL)})
    complements.round(4).to_csv(TEST2 / "outputs" / "complements.csv", header=["part"],
                                index_label="mesure")
    print("\n" + complements.round(3).to_string())

    # 5. La règle après un mois se trompe-t-elle souvent ?
    n = 4 * N_MOIS
    appels = tirer_soirees(n, rues, moyennes, rng)
    mois = {nom: simuler(appels, c, temps) for nom, c in placements.items()}
    regle = pd.DataFrame([
        {"placement_reel": nom, "part_des_mois_avec_changement":
         part_de_changements(appels, r, [x for k, x in mois.items() if k != nom], n)}
        for nom, r in mois.items()])
    regle.round(4).to_csv(TEST2 / "outputs" / "regle_un_mois.csv", index=False)
    print(f"\n{len(appels) / N_MOIS:.0f} appels par mois en moyenne\n" + regle.to_string(index=False))

    # 6. Appels attendus sur 4 vendredis : bruit de Poisson + moyenne calculée sur 4 valeurs
    p = pd.read_csv(TEST2 / "outputs" / "prevision_vendredi.csv")
    mu = rng.normal(p["prevision_vendredi"], np.sqrt(p["prevision_vendredi"] / 4), size=(5000, len(p)))
    total = rng.poisson(4 * np.maximum(mu, 0.1) * p["part_18h_22h"].to_numpy()).sum(axis=1)
    print(f"Appels prévus sur 4 vendredis : {4 * prevus.sum():.0f}, "
          f"intervalle 95 % : {np.percentile(total, [2.5, 97.5]).astype(int)}")
