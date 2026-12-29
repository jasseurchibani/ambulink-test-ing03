"""Prévoit les appels par zone de Sfax, un vendredi entre 18h et 22h.

On réutilise le code du premier test sans le modifier :
  - generate() fabrique les missions fictives, on change seulement les zones ;
  - sim_mean4() prévoit un jour par la moyenne des 4 derniers mêmes jours.
On garde ensuite la part des missions qui tombent entre 18h et 22h.
"""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

TEST2 = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TEST2.parent / "src"))  # dossier src/ du premier test
import forecast
import generate_data

MISSIONS_PAR_JOUR = 20   # hypothèse : total fictif pour tout Sfax, avant la hausse vers l'hiver
VENDREDI = 4             # 0 = lundi
HEURES = range(18, 22)   # 18h00 à 21h59


def population_2014():
    """Population de chaque zone, enregistrée dans OpenStreetMap (recensement 2014)."""
    zones = json.loads((TEST2 / "data" / "zones_sfax.geojson").read_text(encoding="utf-8"))
    return pd.Series({z["properties"]["zone"]: z["properties"]["population_2014"]
                      for z in zones["features"]})


def volumes_par_zone(pop):
    """Partage les 20 missions par jour selon la population de chaque zone."""
    return MISSIONS_PAR_JOUR * pop / pop.sum()


def prevoir(pop, fichier, graine=generate_data.SEED):
    """Missions fictives enregistrées dans `fichier`, puis prévision par zone."""

    # 1. Missions fictives : même générateur que le premier test, zones de Sfax
    generate_data.ZONES = volumes_par_zone(pop).to_dict()
    missions = generate_data.generate(graine)
    missions.to_csv(fichier, index=False)

    # 2. Prévision du vendredi suivant : moyenne des 4 derniers vendredis
    forecast.DATA = fichier
    comptes = forecast.load_daily_counts()
    futur = pd.DataFrame({"zone": pop.index, "dow": VENDREDI})
    tirages = forecast.sim_mean4(comptes, futur, np.random.default_rng(forecast.SEED + 1))
    tableau = pd.DataFrame({"zone": pop.index, "population": pop.values,
                            "prevision_vendredi": tirages.mean(axis=0)})

    # 3. Part des missions entre 18h et 22h, calculée sur les 13 semaines
    dans_creneau = missions["heure"].str[:2].astype(int).isin(HEURES)
    part = dans_creneau.groupby(missions["zone"]).mean()
    tableau["part_18h_22h"] = tableau["zone"].map(part)
    tableau["appels_18h_22h"] = tableau["prevision_vendredi"] * tableau["part_18h_22h"]
    return missions, tableau


if __name__ == "__main__":
    missions, tableau = prevoir(population_2014(), TEST2 / "data" / "missions_sfax.csv")
    tableau = tableau.rename(columns={"population": "population_2014"})
    tableau.round(3).to_csv(TEST2 / "outputs" / "prevision_vendredi.csv", index=False)
    print(f"{len(missions)} missions fictives, {len(missions) / 91:.1f} par jour en moyenne")
    print(tableau.round(2).to_string(index=False))
    print(f"Total prévu entre 18h et 22h : {tableau['appels_18h_22h'].sum():.1f} appels")
