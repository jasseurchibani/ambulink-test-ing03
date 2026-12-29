"""Petits contrôles que l'on peut refaire à la main."""

import numpy as np
import pandas as pd

import placement as pl
from simulation import simuler

# 1. Une soirée calculée à la main : 2 points A et B, 3 rues, occupation 45 minutes
temps = pd.DataFrame({"A": [4.0, 9.0, 12.0], "B": [15.0, 6.0, 5.0]})
appels = [(0, 0, 0),    # minute 0, rue 0 : A est la plus proche, 4 min, occupée jusqu'à 49
          (0, 10, 0),   # minute 10, rue 0 : A occupée, B y va, 15 min, occupée jusqu'à 70
          (0, 20, 1),   # minute 20, rue 1 : personne. A se libère à 49 : 29 + 9 = 38 min
          (1, 0, 2)]    # nouvelle soirée : B est libre, 5 min
assert simuler(appels, ("A", "B"), temps).tolist() == [4, 15, 38, 5]

# 2. Un seul appel par soirée : tout le monde est libre, donc simulation = calcul 1
rues, sans_trafic, _, prevus = pl.charger("placement")
temps = sans_trafic * pl.FACTEUR_TRAFIC
choix = ("P2", "P6", "P9")
reponses = simuler([(i, 0, i) for i in range(len(rues))], choix, temps)
poids = rues["zone"].map(prevus / 40)
assert np.isclose(poids[reponses <= 10].sum() / poids.sum(),
                  pl.couverture(rues, temps, prevus, choix, 10))

# 3. Trois ambulances au même point couvrent autant qu'une seule quand elles sont libres
assert pl.couverture(rues, temps, prevus, ("P2",) * 3, 10) == pl.couverture(rues, temps, prevus, ("P2",), 10)

# 4. Il y a bien 120 combinaisons et 40 rues par zone et par usage
assert len(pl.calcul_1(rues, temps, prevus)) == 120
assert (rues["zone"].value_counts() == 40).all()
print("Tous les contrôles sont bons.")
