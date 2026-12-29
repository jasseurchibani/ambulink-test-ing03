# Test 2 : placer 3 ambulances à Sfax, un vendredi de 18h à 22h

Carte interactive : https://jasseurchibani.github.io/ambulink-test-ing03/

Suite du sujet **ING-03** pour AmbuLink. Auteur : Jasseur Chibani. **Toutes les missions sont fictives.**

## Réponse

**Une ambulance au rond-point Beb Jebli (centre), une au centre de Sakiet Ezzit (nord), une au rond-point RN13 (ouest).**

Parmi 120 combinaisons, c'est celle qui sert le plus d'appels en 10 minutes ou moins quand une ambulance peut déjà être en mission.

![Carte](outputs/carte.png)

| Placement | 10 min, toutes libres | 8 min, simulé | 10 min, simulé | 12 min, simulé | Réponse médiane |
|---|---:|---:|---:|---:|---:|
| **Notre choix : Beb Jebli, Sakiet Ezzit, RN13** | 70 % | 32 % | **47 %** | 56 % | 10,8 min |
| Calcul 1 seul : Sakiet Eddaier, RN14, Gremda | 76 % | 33 % | 43 % | 52 % | 11,6 min |
| 3 zones les plus chargées : Beb Jebli, RN14, Gremda | 59 % | 31 % | 40 % | 48 % | 12,3 min |
| Les 3 au centre : Beb Jebli | 31 % | 20 % | 27 % | 38 % | 14,9 min |

« Simulé » : 1000 vendredis soir, une ambulance en mission n'est pas disponible.

Le rapport de 2 pages est dans [`rapport.pdf`](rapport.pdf).

Les 6 zones sont les délégations du Grand Sfax : Sfax Ville, Sfax Ouest, Sfax Sud (El Ain, Gremda), Sakiet Ezzit, Sakiet Eddaier et Thyna.

## Méthode

1. **Prévision** (`prevision.py`) : le modèle du premier test, sans modification. Moyenne des 4 derniers vendredis par zone, puis part des missions entre 18h et 22h.
2. **Calcul 1** (`placement.py`) : 120 combinaisons de 3 points parmi 10, ambulances toutes libres. On compte les appels à 10 minutes ou moins.
3. **Calcul 2** (`placement.py`) : les mêmes 120 combinaisons, mais une ambulance en mission n'est plus disponible. C'est ce calcul qui donne la réponse. À moins de 2 points d'écart, on garde la meilleure moyenne sur 8, 10 et 12 minutes.
4. **Preuve** (`preuve.py`) : comparaison sur d'autres rues et d'autres soirées que celles du choix.
5. **Population de 2024** (`robustesse.py`) : le choix est refait avec le dernier recensement.
6. **Règle après un mois** (`preuve.py`) : on mesure combien de fois elle se trompe sur 1000 mois simulés.

Pourquoi deux calculs ? Au départ, je n'avais que le calcul 1. La simulation a montré que son gagnant n'était que 13e sur 120 quand une ambulance peut être en mission : ses 3 points sont éloignés et se remplacent mal. Avec une ambulance partie, il couvre 51 % des appels en moyenne, contre 56 % pour notre choix. J'ai donc ajouté le calcul 2, fait seulement avec les rues et la prévision réservées au choix.

## Hypothèses

| Hypothèse | Valeur | Testé aussi avec |
|---|---|---|
| Missions par jour à Sfax, avant la hausse vers l'hiver | 20, partagées selon la population 2014 | 4 et 9 appels par soirée, population 2024 |
| Jour de la semaine, saison, heures, journées exceptionnelles | réglages du premier test | |
| Lieu des appels | rues résidentielles tirées au hasard dans la zone, à moins de 12 km de Beb Jebli | 40 rues pour choisir, 40 autres pour la preuve |
| Heure des appels | au hasard entre 18h et 22h | |
| Temps de trajet | OSRM x 1,3 | x 1,0 et x 1,6 |
| Occupation après l'arrivée sur place, retour au point compris | 45 minutes | 30 et 60 minutes |
| Choix de l'ambulance | la plus proche parmi les libres, sinon la première qui se libère | |
| Début de soirée | les 3 ambulances sont libres à 18h | |
| Prise d'appel et départ | 0 minute (à ajouter avec les vraies données) | 2 minutes |

## Limites

- La demande est inventée. Le résultat montre que la méthode marche, pas que ces 3 points sont les meilleurs dans la réalité.
- OSRM ne connaît pas les embouteillages. Un seul facteur pour toutes les routes ignore les bouchons locaux.
- L'appel et le départ sont comptés à 0 minute. Avec 2 minutes, les trois premiers placements se valent (32 %, 32 % et 31 %), mais le nôtre reste devant les 3 au centre (20 %). Détail dans `outputs/sensibilite_preuve.csv`.
- Thyna est mal servie : 1 % des appels en 10 minutes. Une 4e ambulance à cet endroit ferait passer le total de 47 % à 56 %.
- Vérifié avec 4000 soirées et 3 graines différentes, notre choix est 3e sur 120, entre 1,1 et 1,5 point derrière le premier (Sakiet Ezzit, RN14, RN13). Détail dans `outputs/rang_120.csv`.
- Avec la population de 2024 (INS) et la même prévision, le choix ne change pas. Si on refait aussi les missions fictives, il devient Sakiet Eddaier, Thyna, RN13. Sur 20 autres tirages, notre choix est à égalité avec le meilleur (2 points) 9 fois avec 2024 et 11 fois avec 2014 : c'est surtout le hasard de 4 vendredis qui joue. RN13 est choisi 19 fois sur 20 dans les deux cas. Détail dans `outputs/population_2024.csv`.
- Avec un trafic x 1,6, notre avance sur le calcul 1 disparaît.
- La moyenne de 4 vendredis surestime Sfax Ville à cause d'une journée exceptionnelle (6 novembre).
- Le stationnement aux 3 points est à confirmer sur place.

## Sources

- Zones, population 2014, points d'attente, rues et routes : © contributeurs OpenStreetMap, licence ODbL, extraits le 29/12/2026. Le lien de chaque point est dans `data/points_attente.csv`.
- Population 2024 : Institut National de la Statistique, recensement 2024, [population par secteur, âge et sexe](https://www.ins.tn/sites/default/files-ftp3/files/2025-05/Population_Secteur_Age_Sexe_Dynamique.xlsx). J'ai additionné les lignes de chaque délégation (codes 3451 à 3456, Thyna y est écrite « Tina »). Résultat dans `data/population_2024.csv`.
- Temps de trajet : serveur public [OSRM](https://project-osrm.org), calculés sur les routes d'OpenStreetMap.

OpenStreetMap ne donne pas de nom à certains ronds-points. Ils portent ici le numéro de leur route.

## Lancer le projet

Depuis la racine du dépôt :

```bash
pip install -r test2_sfax/requirements.txt
python test2_sfax/src/prevision.py    # missions fictives et prévision
python test2_sfax/src/placement.py    # les 120 combinaisons, deux calculs
python test2_sfax/src/preuve.py       # comparaison et règle après un mois
python test2_sfax/src/robustesse.py   # choix refait avec la population de 2024
python test2_sfax/src/carte.py        # carte
python test2_sfax/src/page.py         # carte interactive, dans docs/
python test2_sfax/src/controles.py    # petits contrôles refaits à la main
```

Tout fonctionne sans internet, en une minute environ, avec des graines fixes. `collecte_osm.py` a servi une fois à créer les fichiers de `data/`. Le relancer peut changer les résultats, car OpenStreetMap évolue.

## Structure

```
src/collecte_osm.py    zones, points, rues et temps de trajet
src/prevision.py       prévision du vendredi, 18h à 22h
src/simulation.py      fonctions qui simulent une soirée
src/placement.py       choix des 3 points
src/preuve.py          comparaison des placements et règle après un mois
src/robustesse.py      test avec la population de 2024
src/carte.py           carte
src/page.py            crée la carte interactive, avec les mêmes appels que la preuve
src/page_modele.html   modèle de la carte interactive (affichage et calcul)
src/controles.py       contrôles
data/                  données OpenStreetMap, population 2024 (INS) et missions fictives
outputs/               carte et tableaux de résultats
rapport.html           source du rapport.pdf
../docs/index.html     carte interactive, publiée avec GitHub Pages (à la racine du dépôt)
```
