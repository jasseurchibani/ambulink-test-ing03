# AmbuLink : test PFE ING-03, prévision des missions par zone

**Test 2, placer 3 ambulances à Sfax : voir [`test2_sfax/`](test2_sfax/).**

Carte interactive : https://jasseurchibani.github.io/ambulink-test-ing03/

Test pratique pour le sujet **ING-03 : Analyse prédictive et positionnement de la flotte**.
Auteur : Jasseur Chibani. Toutes les données sont fictives.

## Résultat

Prévision pour la semaine du **30/11 au 06/12/2026** :

| Zone | Prévision | Intervalle 80 % | Intervalle 95 % | Semaine précédente |
|---|---:|---:|---:|---:|
| Tunis Centre | **110** | 95 à 125 | 88 à 134 | 100 |
| Ariana | **68** | 56 à 80 | 50 à 87 | 59 |
| Ben Arous | **63** | 52 à 74 | 46 à 81 | 86 |
| La Manouba | **38** | 30 à 48 | 26 à 53 | 39 |
| **Total** | **279** | 255 à 303 | 243 à 316 | 284 |

![Prévision par zone](outputs/prevision_par_zone.png)

## Méthode en bref

1. **Données** : 3 501 missions fictives sur 13 semaines complètes (31/08 au 29/11/2026), 4 zones du Grand Tunis. Le générateur simule un volume différent par zone, un effet jour de la semaine, une légère hausse vers l'hiver, un profil horaire et quelques journées exceptionnelles.
2. **Trois méthodes comparées** : naïf saisonnier (même jour la semaine précédente), moyenne des 4 derniers mêmes jours, régression de Poisson par zone (jour de la semaine + tendance).
3. **Backtest glissant** sur les 8 dernières semaines : chaque semaine est prédite uniquement avec les données antérieures, soit 32 prévisions par méthode (8 semaines x 4 zones).

![Backtest](outputs/backtest.png)

| Méthode | Erreur sur le total hebdo | Erreur absolue par jour | Couverture de l'intervalle 80 % |
|---|---:|---:|---:|
| Naïf saisonnier | 14,8 % | 3,6 missions | 69 % |
| **Moyenne 4 semaines** | **10,4 %** | **2,8 missions** | **88 %** |
| Régression de Poisson | 13,4 % | 2,8 missions | 84 % |

4. **Choix : la moyenne des 4 dernières semaines par jour de la semaine.** C'est la méthode la plus précise sur la question posée (le total de la semaine par zone), elle garde le profil hebdomadaire, elle reste stable face aux journées exceptionnelles et elle s'explique en une phrase à un régulateur. Avec seulement 13 semaines d'historique, la régression estime une tendance trop incertaine et l'extrapole : elle se trompe davantage sur le total.
5. **Intervalles de prédiction** : bruit de Poisson autour de la moyenne, plus l'incertitude liée au fait qu'elle est calculée sur 4 valeurs seulement. Vérification sur le backtest : 88 % des semaines réelles tombent dans l'intervalle 80 %, les intervalles sont donc fiables (légèrement prudents).

Le raisonnement complet est dans [`rapport.pdf`](rapport.pdf).

## Vers le positionnement de la flotte

La prévision est répartie par créneau de 6 h selon le profil horaire observé dans chaque zone. Elle indique où et quand placer les véhicules.

![Positionnement](outputs/positionnement_creneaux.png)

## Lancer le projet

```bash
pip install -r requirements.txt
python src/generate_data.py   # crée data/missions.csv (graine fixe, reproductible)
python src/forecast.py        # backtest, prévision, graphiques dans outputs/
```

## Structure

```
data/missions.csv                       missions fictives : mission_id, date, heure, zone
src/generate_data.py                    générateur de données
src/forecast.py                         backtest, prévision et graphiques
outputs/prevision_semaine_par_zone.csv  prévision hebdomadaire par zone
outputs/prevision_journaliere.csv       prévision jour par jour avec intervalle 80 %
outputs/prevision_par_creneau.csv       missions prévues par jour, zone et créneau
outputs/backtest_detail.csv             les 96 prévisions du backtest
outputs/backtest_resume.csv             comparaison des méthodes
rapport.pdf                             explication de la démarche
```
