"""Simule des vendredis soir, de 18h à 22h, avec 3 ambulances.

Ce fichier contient seulement les fonctions. Elles servent deux fois :
  - dans placement.py, pour choisir les 3 points ;
  - dans preuve.py, pour comparer ce choix à d'autres, avec d'autres appels.
"""

import numpy as np

from prevision import HEURES, VENDREDI, generate_data, population_2014, volumes_par_zone

DUREE = 240       # minutes entre 18h et 22h
OCCUPATION = 45   # hypothèse : minutes entre l'arrivée sur place et le retour au point
DEPART = 0        # hypothèse : minutes pour prendre l'appel et partir


def vrais_appels_moyens():
    """Nombre moyen d'appels par zone le vendredi 4 décembre, 18h-22h, selon le générateur.
    Dans la vraie vie on ne le connaît pas : il sert seulement à la preuve."""
    hausse = 1 + generate_data.TREND_TOTAL * 95 / 90  # 95e jour après le 31 août
    part = generate_data.HOUR_WEIGHTS[list(HEURES)].sum()
    return volumes_par_zone(population_2014()) * generate_data.DOW_EFFECT[VENDREDI] * hausse * part


def tirer_soirees(n, rues, moyennes, rng):
    """Liste des appels : (numéro de la soirée, minute de l'appel, numéro de la rue)."""
    appels = []
    rues_de = {z: np.flatnonzero(rues["zone"] == z) for z in moyennes.index}
    for soiree in range(n):
        for zone, moyenne in moyennes.items():
            if rng.random() < generate_data.SPIKE_PROBA:  # soirée exceptionnelle
                moyenne = moyenne * generate_data.SPIKE_FACTOR
            for _ in range(rng.poisson(moyenne)):
                appels.append((soiree, rng.uniform(0, DUREE), rng.choice(rues_de[zone])))
    return sorted(appels)


def simuler(appels, choix, temps, occupation=OCCUPATION, depart=DEPART):
    """Temps de réponse de chaque appel (attente + départ + trajet), en minutes."""
    trajets = temps[list(choix)].to_numpy().tolist()
    reponses, soiree_en_cours = [], None
    for soiree, minute, rue in appels:
        if soiree != soiree_en_cours:         # nouvelle soirée : tout le monde est libre
            libre_a, soiree_en_cours = [0.0] * len(choix), soiree
        trajet = trajets[rue]
        libres = [i for i in range(len(choix)) if libre_a[i] <= minute]
        if libres:                            # la plus proche des ambulances libres
            i = min(libres, key=lambda a: trajet[a])
        else:                                 # sinon, la première qui se libère
            i = libre_a.index(min(libre_a))
        arrivee = max(minute, libre_a[i]) + depart + trajet[i]
        libre_a[i] = arrivee + occupation     # puis elle est de nouveau à son point
        reponses.append(arrivee - minute)
    return np.array(reponses)
