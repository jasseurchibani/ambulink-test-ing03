"""Récupère les données géographiques de Sfax et les enregistre dans data/.

À lancer une seule fois : les autres scripts relisent les fichiers enregistrés,
sans connexion internet.

Aucune coordonnée n'est écrite à la main. On donne seulement des identifiants
OpenStreetMap (OSM), et OSM renvoie les positions.

  - zones et population 2014 : Nominatim (OSM)
  - points d'attente, rues, routes : Overpass (OSM)
  - temps de trajet par la route : OSRM, qui calcule sur les routes d'OSM,
    sans tenir compte des embouteillages
"""

import json
import time
from pathlib import Path

import numpy as np
import pandas as pd
import requests
from matplotlib.path import Path as Contour

DATA = Path(__file__).resolve().parents[1] / "data"
ENTETE = {"User-Agent": "osm-coordinate-check/1.0"}
SEED = 1

# Les 6 délégations du Grand Sfax : identifiant de la relation OSM -> nom
ZONES = {
    7147588: "Sfax Ville",
    7147547: "Sfax Ouest",
    7147548: "Sfax Sud",
    7147554: "Sakiet Ezzit",
    7147551: "Sakiet Eddaier",
    7147562: "Thyna",
}

# Les 10 points d'attente possibles : code, nom, type OSM, identifiant OSM
POINTS = [
    ("P1", "Hôpital Habib Bourguiba", "way", 44051865),
    ("P2", "Rond-point Beb Jebli", "way", 26603889),
    ("P3", "Polyclinique Ibn Annafis", "node", 316135262),
    ("P4", "Rond-point RR81, route de Gremda", "way", 35211837),
    ("P5", "Rond-point RR82, Sakiet Eddaier", "way", 1328070373),
    ("P6", "Centre de Sakiet Ezzit", "node", 479938480),
    ("P7", "Rond-point RN14", "way", 1017372015),
    ("P8", "Rond-point RN1, Thyna", "way", 694499428),
    ("P9", "Rond-point RN13", "way", 693106762),
    ("P10", "Rond-point RR81 / RL921, Gremda", "way", 29545854),
]
CENTRE = "P2"          # Beb Jebli, porte nord de la médina
RAYON_KM = 12          # on ignore les rues plus loin (partie rurale)
RUES_PAR_ZONE = 40     # 40 rues pour choisir, 40 autres pour simuler
CADRE = "34.63,10.60,34.87,10.88"  # sud, ouest, nord, est


def overpass(requete):
    r = requests.post("https://overpass-api.de/api/interpreter", headers=ENTETE,
                      data={"data": f"[out:json][timeout:60];{requete}"}, timeout=70)
    r.raise_for_status()
    return r.json()["elements"]


def position(element):
    """Un noeud a une position ; une rue ou un bâtiment a un centre."""
    p = element.get("center", element)
    return p["lat"], p["lon"]


def collecter_zones():
    r = requests.get("https://nominatim.openstreetmap.org/lookup", headers=ENTETE, timeout=30,
                     params={"osm_ids": ",".join(f"R{i}" for i in ZONES), "format": "jsonv2",
                             "polygon_geojson": 1, "extratags": 1})
    r.raise_for_status()
    zones = [{"type": "Feature", "geometry": z["geojson"],
              "properties": {"zone": ZONES[z["osm_id"]],
                             "population_2014": int(z["extratags"]["population"]),
                             "source": f"https://www.openstreetmap.org/relation/{z['osm_id']}"}}
             for z in r.json()]
    assert len(zones) == len(ZONES), "zone manquante dans OSM"
    return {"type": "FeatureCollection", "features": zones}


def collecter_points():
    noeuds = ",".join(str(i) for _, _, t, i in POINTS if t == "node")
    voies = ",".join(str(i) for _, _, t, i in POINTS if t == "way")
    trouves = {(e["type"], e["id"]): e
               for e in overpass(f"(node(id:{noeuds});way(id:{voies}););out center tags;")}
    lignes = []
    for code, nom, type_osm, id_osm in POINTS:
        lat, lon = position(trouves[(type_osm, id_osm)])
        lignes.append((code, nom, lat, lon, f"https://www.openstreetmap.org/{type_osm}/{id_osm}"))
    return pd.DataFrame(lignes, columns=["code", "nom", "lat", "lon", "source"])


def contours(geometrie):
    """Liste des contours extérieurs d'une zone."""
    polygones = geometrie["coordinates"]
    if geometrie["type"] == "Polygon":
        polygones = [polygones]
    return [np.array(p[0]) for p in polygones]


def tirer_rues(zones, points):
    """Tire au hasard des rues résidentielles réelles dans chaque zone."""
    rues = overpass(f"way[highway=residential]({CADRE});out ids center;")
    rues = pd.DataFrame([(e["id"], *position(e)) for e in rues], columns=["osm_way", "lat", "lon"])
    rues = rues.sort_values("osm_way").reset_index(drop=True)

    # Distance au centre à vol d'oiseau : 1 degré de latitude = 111 km
    c = points.set_index("code").loc[CENTRE]
    dy = (rues["lat"] - c["lat"]) * 111
    dx = (rues["lon"] - c["lon"]) * 111 * np.cos(np.radians(c["lat"]))
    rues = rues[np.hypot(dx, dy) <= RAYON_KM]

    rng = np.random.default_rng(SEED)
    tirages = []
    for z in zones["features"]:
        dedans = np.any([Contour(c).contains_points(rues[["lon", "lat"]].to_numpy())
                         for c in contours(z["geometry"])], axis=0)
        choix = rng.choice(np.flatnonzero(dedans), 2 * RUES_PAR_ZONE, replace=False)
        t = rues.iloc[choix].copy()
        t["zone"] = z["properties"]["zone"]
        t["usage"] = ["placement"] * RUES_PAR_ZONE + ["simulation"] * RUES_PAR_ZONE
        tirages.append(t)
        print(f"  {z['properties']['zone']:15s} {dedans.sum():5d} rues à moins de {RAYON_KM} km")
    return pd.concat(tirages, ignore_index=True)


def ajouter_temps(rues, points):
    """Ajoute une colonne par point d'attente : minutes par la route, sans trafic."""
    n = len(points)
    morceaux = []
    for _, r in rues.groupby("zone", sort=False):  # OSRM accepte 100 positions par appel
        lieux = pd.concat([points[["lon", "lat"]], r[["lon", "lat"]]])
        coords = ";".join(f"{lon:.6f},{lat:.6f}" for lon, lat in lieux.to_numpy())
        rep = requests.get(
            f"https://router.project-osrm.org/table/v1/driving/{coords}", headers=ENTETE, timeout=60,
            params={"sources": ";".join(str(i) for i in range(n)),
                    "destinations": ";".join(str(i) for i in range(n, len(lieux)))})
        rep.raise_for_status()
        minutes = np.array(rep.json()["durations"], dtype=float).T / 60
        assert not np.isnan(minutes).any(), "une rue n'est pas accessible par la route"
        morceaux.append(pd.DataFrame(minutes.round(2), columns=points["code"], index=r.index))
        time.sleep(1)  # politesse : service public gratuit
    return rues.join(pd.concat(morceaux))


def collecter_routes():
    """Grandes routes, seulement pour dessiner la carte."""
    voies = overpass(f"way[highway~'^(trunk|primary|secondary)$']({CADRE});out geom;")
    return [{"type": v["tags"]["highway"],
             "trace": [[round(p["lon"], 5), round(p["lat"], 5)] for p in v["geometry"]]} for v in voies]


if __name__ == "__main__":
    zones = collecter_zones()
    points = collecter_points()
    rues = ajouter_temps(tirer_rues(zones, points), points)
    routes = collecter_routes()

    (DATA / "zones_sfax.geojson").write_text(json.dumps(zones, ensure_ascii=False), encoding="utf-8")
    (DATA / "routes.json").write_text(json.dumps(routes), encoding="utf-8")
    points.to_csv(DATA / "points_attente.csv", index=False)
    rues.to_csv(DATA / "temps_trajet.csv", index=False)
    print(points.to_string(index=False))
    print(f"{len(rues)} rues, {len(routes)} tronçons de route enregistrés dans {DATA}")
