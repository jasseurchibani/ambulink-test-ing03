"""Génère 3 mois de missions d'ambulance fictives (date, heure, zone).

Le générateur reproduit des comportements réalistes pour que la prévision
ait quelque chose à apprendre :
  - un volume de base différent par zone (densité de population) ;
  - un effet jour de la semaine (plus de missions le week-end) ;
  - une légère hausse progressive vers l'hiver (pathologies saisonnières) ;
  - un profil horaire (pics en fin de matinée et en soirée) ;
  - quelques journées exceptionnelles (accident, événement) ;
  - un bruit aléatoire de type Poisson.

Toutes les données sont fictives. La graine est fixée : le fichier est
reproductible à l'identique.
"""

from pathlib import Path

import numpy as np
import pandas as pd

SEED = 42
START = "2026-08-31"  # lundi
END = "2026-11-29"    # dimanche : 13 semaines complètes, 91 jours

# Nombre moyen de missions par jour et par zone (fictif)
ZONES = {
    "Tunis Centre": 14.0,
    "Ariana": 9.0,
    "Ben Arous": 8.0,
    "La Manouba": 5.0,
}

# Multiplicateur par jour de la semaine (0 = lundi)
DOW_EFFECT = {0: 1.05, 1: 0.98, 2: 0.95, 3: 0.98, 4: 1.06, 5: 1.15, 6: 0.92}

# Hausse progressive de +15 % sur la période (approche de l'hiver)
TREND_TOTAL = 0.15

# Poids relatifs de chaque heure de la journée (0h à 23h)
HOUR_WEIGHTS = np.array([
    2, 1.5, 1.2, 1, 1, 1.2, 2, 3.5, 5, 6, 6.5, 6.5,
    6, 5.5, 5, 5, 5.5, 6, 6.5, 7, 6.5, 5, 4, 3,
])
HOUR_WEIGHTS = HOUR_WEIGHTS / HOUR_WEIGHTS.sum()

# Probabilité qu'une journée donnée soit exceptionnelle dans une zone
SPIKE_PROBA = 0.03
SPIKE_FACTOR = 1.8


def generate(seed: int = SEED) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    days = pd.date_range(START, END, freq="D")
    n_days = len(days)
    rows = []

    for zone, base in ZONES.items():
        for i, day in enumerate(days):
            trend = 1 + TREND_TOTAL * i / (n_days - 1)
            mu = base * DOW_EFFECT[day.dayofweek] * trend
            if rng.random() < SPIKE_PROBA:
                mu *= SPIKE_FACTOR
            n = rng.poisson(mu)
            hours = rng.choice(24, size=n, p=HOUR_WEIGHTS)
            minutes = rng.integers(0, 60, size=n)
            for h, m in zip(hours, minutes):
                rows.append((day.date(), f"{h:02d}:{m:02d}", zone))

    df = pd.DataFrame(rows, columns=["date", "heure", "zone"])
    df = df.sort_values(["date", "heure", "zone"]).reset_index(drop=True)
    df.insert(0, "mission_id", [f"M{idx:05d}" for idx in range(1, len(df) + 1)])
    return df


if __name__ == "__main__":
    out = Path(__file__).resolve().parents[1] / "data" / "missions.csv"
    df = generate()
    df.to_csv(out, index=False)
    print(f"{len(df)} missions générées du {START} au {END} -> {out}")
