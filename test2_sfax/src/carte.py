"""Dessine la carte : les 3 points choisis, les 7 autres, et les rues atteintes
en 10 minutes ou moins quand les 3 ambulances sont libres."""

import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.patheffects import withStroke

import placement as pl
from prevision import TEST2

BLEU, ORANGE = "#257de0", "#f47230"
ENCRE, GRIS, TRAIT, FOND = "#191919", "#666666", "#c9c9c9", "#f6f6f4"
HALO = [withStroke(linewidth=3, foreground="white")]  # contour blanc : texte lisible partout
VUE = (10.625, 10.865, 34.645, 34.850)                # ouest, est, sud, nord

# Position du texte par rapport au point (en points typographiques), pour éviter les collisions
NOMS = {"P2": ("Rond-point Beb Jebli", (14, -12)), "P6": ("Centre de Sakiet Ezzit", (14, 10)),
        "P9": ("Rond-point RN13", (-14, 10))}
# Zone : position du texte, puis endroit de la zone visé par un trait (si le texte est à côté)
ZONES = {"Sfax Ville": ((10.832, 34.7525), (10.783, 34.7525)),
         "Sfax Ouest": ((10.652, 34.7425), (10.699, 34.7375)),
         "Sfax Sud": ((10.667, 34.787), None), "Sakiet Ezzit": ((10.728, 34.838), None),
         "Sakiet Eddaier": ((10.836, 34.8225), None), "Thyna": ((10.664, 34.6525), None)}


def dessiner():
    geo = json.loads((TEST2 / "data" / "zones_sfax.geojson").read_text(encoding="utf-8"))
    routes = json.loads((TEST2 / "data" / "routes.json").read_text(encoding="utf-8"))
    rues = pd.read_csv(TEST2 / "data" / "temps_trajet.csv")
    _, _, points, prevus = pl.charger("placement")
    choix = pd.read_csv(TEST2 / "outputs" / "placements.csv").loc[0, "points"].split("-")
    atteinte = rues[choix].min(axis=1) * pl.FACTEUR_TRAFIC <= pl.SEUIL

    fig, ax = plt.subplots(figsize=(8, 8.1))
    for z in geo["features"]:
        g = z["geometry"]
        for polygone in [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]:
            x, y = np.array(polygone[0]).T
            ax.fill(x, y, facecolor=FOND, edgecolor="#8c8c8c", lw=1.1, zorder=1)
    for r in routes:
        x, y = np.array(r["trace"]).T
        ax.plot(x, y, color=TRAIT, lw=0.7 if r["type"] == "secondary" else 1.3, zorder=2)

    ax.scatter(rues.loc[atteinte, "lon"], rues.loc[atteinte, "lat"], s=13, color=BLEU, zorder=3,
               label="Rue atteinte en 10 min ou moins")
    ax.scatter(rues.loc[~atteinte, "lon"], rues.loc[~atteinte, "lat"], s=13, facecolor="white",
               edgecolor=GRIS, lw=0.8, zorder=3, label="Rue à plus de 10 min")
    autres = points.drop(choix)
    ax.scatter(autres["lon"], autres["lat"], s=52, marker="s", facecolor="white", edgecolor=ENCRE,
               lw=1.3, zorder=4, label="Point testé, non retenu")
    retenus = points.loc[choix]
    ax.scatter(retenus["lon"], retenus["lat"], s=330, marker="*", color=ORANGE, edgecolor="white",
               lw=1.5, zorder=6, label="Ambulance placée ici")

    for code, (nom, decalage) in NOMS.items():
        p = points.loc[code]
        ax.annotate(nom, (p["lon"], p["lat"]), xytext=decalage, textcoords="offset points",
                    ha="left" if decalage[0] > 0 else "right", va="center", fontsize=10.5,
                    fontweight="bold", color=ENCRE, path_effects=HALO, zorder=7)
    for zone, (texte, cible) in ZONES.items():
        appels = f"{prevus[zone]:.1f}".replace(".", ",")
        nom = "Sfax Sud (El Ain, Gremda)" if zone == "Sfax Sud" else zone
        ax.annotate(f"{nom}\nappels prévus : {appels}", cible or texte, xytext=texte, ha="center",
                    va="center", fontsize=9.5, color=GRIS, path_effects=HALO, zorder=5,
                    arrowprops={"arrowstyle": "-", "color": GRIS, "lw": 0.8} if cible else None)

    # Échelle de 5 km : 1 degré de longitude = 111 km x cos(latitude)
    cos = np.cos(np.radians(34.74))
    x0, y0 = 10.800, 34.655
    ax.plot([x0, x0 + 5 / (111 * cos)], [y0, y0], color=ENCRE, lw=2)
    ax.text(x0 + 2.5 / (111 * cos), y0 + 0.0025, "5 km", ha="center", fontsize=9, color=ENCRE)

    ax.set_xlim(VUE[0], VUE[1])
    ax.set_ylim(VUE[2], VUE[3])
    ax.set_aspect(1 / cos)
    ax.set_xticks([])
    ax.set_yticks([])
    for cote in ax.spines.values():
        cote.set_color(TRAIT)
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, -0.095), ncol=2, frameon=False, fontsize=10,
              markerscale=0.9, labelcolor=ENCRE)
    ax.text(0.995, 0.006, "Fond : © contributeurs OpenStreetMap", transform=ax.transAxes,
            ha="right", fontsize=7.5, color=GRIS)
    fig.savefig(TEST2 / "outputs" / "carte.png", dpi=170, bbox_inches="tight", facecolor="white")
    print(f"{atteinte.mean():.0%} des 480 rues atteintes en 10 min ou moins")


if __name__ == "__main__":
    dessiner()
