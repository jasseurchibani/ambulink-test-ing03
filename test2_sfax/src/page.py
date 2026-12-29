"""Crée docs/index.html : la carte interactive.

La page rejoue exactement les 1000 soirées de la preuve (même graine), donc elle
retrouve les chiffres du rapport. Le calcul se fait dans le navigateur, avec la
même règle que simulation.py. Aucune donnée n'est envoyée sur internet.
"""

import json

import numpy as np
import pandas as pd

import placement as pl
from carte import VUE, ZONES
from prevision import TEST2
from preuve import N_SOIREES, SEED
from simulation import tirer_soirees, vrais_appels_moyens

LARGEUR = 600                                   # largeur de la carte, en unités SVG
OUEST, EST, SUD, NORD = VUE
ECHELLE_X = LARGEUR / (EST - OUEST)
ECHELLE_Y = ECHELLE_X / np.cos(np.radians(34.74))  # à Sfax, un degré de longitude est plus court


def xy(lon, lat):
    """Position sur la carte, arrondie au dixième."""
    return [round((lon - OUEST) * ECHELLE_X, 1), round((NORD - lat) * ECHELLE_Y, 1)]


def trace(positions):
    """Une suite de positions, écrite comme un chemin SVG."""
    return "M" + "L".join(f"{x},{y}" for x, y in (xy(lon, lat) for lon, lat in positions))


def donnees():
    geo = json.loads((TEST2 / "data" / "zones_sfax.geojson").read_text(encoding="utf-8"))
    routes = json.loads((TEST2 / "data" / "routes.json").read_text(encoding="utf-8"))
    placements = pd.read_csv(TEST2 / "outputs" / "placements.csv")
    rues = pd.read_csv(TEST2 / "data" / "temps_trajet.csv")
    rues = rues[rues["usage"] == "simulation"].reset_index(drop=True)
    points = pd.read_csv(TEST2 / "data" / "points_attente.csv")
    codes = list(points["code"])

    # Les mêmes appels que dans preuve.py
    zones, _, _, _ = pl.charger("simulation")
    appels = tirer_soirees(N_SOIREES, zones, vrais_appels_moyens(), np.random.default_rng(SEED))

    return {
        "hauteur": round((NORD - SUD) * ECHELLE_Y),
        "contours": [trace(z["geometry"]["coordinates"][0][::2]) + "Z" for z in geo["features"]],
        "routes": {t: "".join(trace(r["trace"]) for r in routes if (r["type"] == "secondary") == (t == "petites"))
                   for t in ["grandes", "petites"]},
        "etiquettes": [{"nom": nom, "texte": xy(*texte), "cible": xy(*cible) if cible else None}
                       for nom, (texte, cible) in ZONES.items()],
        "points": [{"nom": p.nom, "xy": xy(p.lon, p.lat)} for p in points.itertuples()],
        "rues": [{"zone": r.zone, "xy": xy(r.lon, r.lat)} for r in rues.itertuples()],
        "temps": rues[codes].to_numpy().tolist(),
        "placements": [{"nom": p.placement, "choix": [codes.index(c) for c in p.points.split("-")]}
                       for p in placements.itertuples()],
        "appels": {"soiree": [a[0] for a in appels], "minute": [round(a[1], 4) for a in appels],
                   "rue": [int(a[2]) for a in appels]},
    }


if __name__ == "__main__":
    modele = (TEST2 / "src" / "page_modele.html").read_text(encoding="utf-8")
    texte = json.dumps(donnees(), ensure_ascii=False, separators=(",", ":"))
    sortie = TEST2.parent / "docs" / "index.html"
    sortie.parent.mkdir(exist_ok=True)
    sortie.write_text(modele.replace("/*DONNEES*/null", texte), encoding="utf-8")
    print(f"{sortie} : {sortie.stat().st_size / 1000:.0f} Ko")
