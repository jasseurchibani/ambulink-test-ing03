"""Le choix change-t-il avec la population du recensement 2024 ?

Test 1 : on garde la prévision du rapport et on corrige seulement la part de chaque zone.
Test 2 : on refait toute la chaîne (missions, prévision, calcul 2) avec 2014 puis 2024.
         Changer la population change aussi le hasard des missions fictives. On
         recommence donc avec 20 autres graines, pour séparer les deux effets.
         La graine 42 est celle du rapport.
"""

import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

import placement as pl
from prevision import TEST2, population_2014, prevoir
from simulation import tirer_soirees

GRAINES = [42, *range(1, 21)]


def population_2024():
    return pd.read_csv(TEST2 / "data" / "population_2024.csv").set_index("zone")["population_2024"]


def choisir_avec(prevus):
    """Calcul 2 avec ces appels prévus : choix, et position de notre placement."""
    rues, sans_trafic, _, _ = pl.charger("placement")
    appels = tirer_soirees(pl.N_SOIREES, rues, prevus, np.random.default_rng(pl.SEED))
    tableau = pl.calcul_2(sans_trafic * pl.FACTEUR_TRAFIC, appels)
    _, choix = pl.choisir(tableau)
    tableau.index = tableau["choix"].str.join("-")
    notre = pd.read_csv(TEST2 / "outputs" / "placements.csv").loc[0, "points"]
    parts = tableau[pl.SEUIL]
    return {"choix": "-".join(choix), "rang_notre_choix": (parts > parts[notre]).sum() + 1,
            "retard": parts.max() - parts[notre]}


def chaine_complete(cas):
    annee, graine = cas
    pop = population_2014() if annee == 2014 else population_2024()
    with tempfile.TemporaryDirectory() as dossier:  # ne touche pas à data/missions_sfax.csv
        _, tableau = prevoir(pop, Path(dossier) / "missions.csv", graine)
    return {"population": annee, "graine": graine,
            **choisir_avec(tableau.set_index("zone")["appels_18h_22h"])}


if __name__ == "__main__":
    p14, p24 = population_2014(), population_2024()

    # Test 1 : même prévision, parts de 2024
    _, _, _, prevus = pl.charger("placement")
    test_1 = choisir_avec(prevus * (p24 / p24.sum()) / (p14 / p14.sum()))
    print("Test 1, même prévision avec les parts de 2024 :", test_1)

    # Test 2 : chaîne complète, 6 calculs en même temps pour aller plus vite
    cas = [(annee, graine) for annee in (2014, 2024) for graine in GRAINES]
    with ProcessPoolExecutor(max_workers=6) as groupe:
        t = pd.DataFrame(list(groupe.map(chaine_complete, cas)))
    t.loc[len(t)] = {"population": "2024, même prévision", "graine": 42, **test_1}
    t.round(4).to_csv(TEST2 / "outputs" / "population_2024.csv", index=False)
    print("Test 2, tirage du rapport :")
    print(t[t["graine"] == 42].to_string(index=False))
    notre = pd.read_csv(TEST2 / "outputs" / "placements.csv").loc[0, "points"]
    for annee in (2014, 2024):
        d = t[(t["population"] == annee) & (t["graine"] != 42)]
        print(f"{annee}, 20 autres tirages : notre choix gagne {(d['choix'] == notre).sum()} fois, "
              f"à égalité (2 points) {(d['retard'] <= pl.EGALITE).sum()} fois, "
              f"RN13 choisi {d['choix'].str.contains('P9').sum()} fois, "
              f"point au nord (P5 ou P6) {d['choix'].str.contains('P5|P6').sum()} fois")
