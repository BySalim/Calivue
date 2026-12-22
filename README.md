# Calivue

Calivue aide un chargé d'études de l'habitat à repérer les districts de Californie où la valeur médiane des logements s'écarte le plus de celle attendue au vu de leur profil. Il peut examiner les districts voisins, tester une hypothèse puis conserver les résultats et ses observations dans un dossier.

Les données proviennent du recensement américain de 1990. Tous les montants sont en dollars de cette année. L'unité d'étude est un district entier. Les résultats ne permettent pas de déterminer le prix actuel d'un bien individuel.

## Lancer Calivue

Installez Docker avec Compose et démarrez le moteur Docker. Depuis le dossier du projet, exécutez la commande suivante.

```sh
docker compose up --build -d --wait
```

Ouvrez [Calivue](http://127.0.0.1:8501). Streamlit affiche l'interface et interroge FastAPI pour les calculs et les dossiers. Au premier lancement, Docker télécharge les dépendances et entraîne les modèles. Les données, le fond de carte et les fichiers de Leaflet sont fournis. Une fois les deux images construites, vous pouvez travailler hors ligne.

| Opération | Commande |
| --- | --- |
| Vérifier le démarrage | `docker compose ps` |
| Consulter les journaux | `docker compose logs -f api frontend` |
| Arrêter | `docker compose down` |
| Relancer | `docker compose up -d --wait` |
| Reconstruire après une modification | `docker compose up --build -d --wait` |

Streamlit utilise le port 8501 et FastAPI le port 8001. Pour modifier un port local, changez le numéro du milieu dans la ligne correspondante de [compose.yaml](compose.yaml). Les deux services communiquent sur le réseau interne de Docker.

## Choisir une étude

| Page | Utilisation |
| --- | --- |
| [Vue d’ensemble](http://127.0.0.1:8501/synthese) | Lire les indicateurs du secteur ou de toute la Californie, explorer la carte des valeurs et comparer les distributions. |
| [Territoires](http://127.0.0.1:8501) | Choisir un district, rechercher les profils correspondant à des critères et examiner les écarts. |
| [Estimation](http://127.0.0.1:8501/estimation) | Définir un district hypothétique à l’endroit voulu et le situer par rapport au voisinage. |
| [Comparateur](http://127.0.0.1:8501/comparateur) | Comparer jusqu’à quatre profils et conserver ses conclusions. |
| [Dossiers](http://127.0.0.1:8501/dossiers) | Retrouver une étude enregistrée, modifier les notes et télécharger son rapport. |
| [Importer un CSV](http://127.0.0.1:8501/import) | Calculer les estimations d’un fichier de districts. |

## Comparer des districts de même profil

Un chargé d’études souhaite savoir si les logements près d’Oak Park ont la même valeur que ceux de districts au profil voisin ailleurs en Californie.

1. Dans **Territoires**, saisissez **9022**. Ce district compte 1 228 habitants. Le revenu médian est de 53 749 $ et l’âge médian des logements de 16 ans.
2. Cliquez sur **Districts similaires** sous la carte. Les districts 11745, 1556 et 12935 sont les plus proches par leurs caractéristiques. Leurs valeurs recensées sont de 237 100 $, 359 100 $ et 250 300 $, contre 346 100 $ pour le district 9022.
3. Utilisez **Comparer les quatre profils** avec un comparateur vide. Vous pouvez aussi [ouvrir directement les quatre districts](http://127.0.0.1:8501/comparateur?districts=9022,11745,1556,12935).
4. Ouvrez **Analyser un profil**. Sélectionnez le district 9022 puis **Comprendre l’estimation**. Le montant à droite de chaque variable indique de combien elle augmente ou diminue l’estimation.
5. Donnez un nom au dossier, notez les différences observées et exportez le rapport.

La recherche porte sur les six caractéristiques du profil. `RobustScaler` centre chaque variable sur sa médiane et la divise par son écart interquartile. `NearestNeighbors` recherche ensuite les trois plus petites distances euclidiennes en excluant le district de départ. Les coordonnées et les prix sont exclus de ce calcul. La distance en kilomètres reste visible dans le tableau.

## Filtrer et décrire un territoire

Dans **Recherche multicritère**, définissez une borne basse, une borne haute ou les deux. Une case vide laisse le critère libre. Les critères s’appliquent ensemble. Par exemple, cochez **Rechercher dans toute la Californie**, saisissez un revenu minimum de 40 000 $ et un âge maximum de 20 ans, puis appliquez les critères. La carte, le tableau et le CSV reprennent les résultats. Le point vert reste le district de référence, même quand il est hors sélection.

Dans **Vue d’ensemble**, choisissez le rayon défini dans Territoires ou l’ensemble de la Californie. Cochez **Reprendre les filtres de Territoires** pour ne garder que les profils recherchés. Le tableau de bord indique le nombre de districts et les médianes des valeurs, des revenus et de l’âge des logements. La carte colore chaque case selon la moyenne des médianes recensées. Un survol affiche le montant et le nombre de districts. La couleur décrit la valeur des logements, indépendamment de la densité de population.

Activez **Agrandir la carte et le graphique** pour afficher chaque vue sur toute la largeur. Les montants sous la carte indiquent les seuils entre les couleurs. Dans le graphique du revenu, survolez un point pour lire les deux montants du district. La molette permet de zoomer.

Dans **Répartition des districts**, choisissez la valeur recensée, le revenu médian ou l’âge des logements. La hauteur de chaque barre indique le nombre de districts de la tranche. Le survol donne ses bornes et son effectif.

Pour présenter un graphique en plein écran, survolez-le et cliquez sur l’icône aux quatre coins en haut à droite. La même commande permet de revenir à la page.

Les classements affichent au plus cinq districts à chaque extrémité. Les valeurs plafonnées sont ramenées au seuil de 500 000 $ pour les graphiques et la carte. Leur classement exact est inconnu.

## Estimer un profil libre

Choisissez un emplacement sur la carte de la page **Estimation** ou saisissez ses coordonnées. Vous pouvez centrer la carte sur une ville. Les six champs reprennent les caractéristiques du district sélectionné dans Territoires. Modifiez-les puis cliquez sur **Calculer l’estimation**.

L’application conserve les coordonnées du point choisi et prend la forêt du district recensé le plus proche. Le contour simplifié de la Californie sert à contrôler les positions. Les coordonnées recensées restent acceptées même si leur arrondi les place légèrement hors du contour.

Le profil libre n’a pas de valeur recensée. L’écart affiché sur sa fiche compare l’estimation à la moyenne des districts du rayon. Sans voisin, seule l’estimation est disponible. Vous pouvez enregistrer le profil directement, télécharger un PDF ou ajouter le profil au comparateur.

## Étudier un secteur

Un observatoire de l'habitat souhaite comprendre pourquoi certains districts de San Francisco présentent des valeurs très différentes de celles de leurs voisins.

1. Dans **Territoires**, recherchez le district **15758** et choisissez un rayon de **5 km**. La médiane recensée vaut 400 000 $. Les 397 autres districts du secteur ont une moyenne de 361 479 $.
2. Lisez la valeur estimée sur la fiche. L'estimation tient compte des caractéristiques du district. La moyenne locale décrit simplement son voisinage.
3. Filtrez sur **Sous l’estimation**. Dans le tableau, cochez une ligne pour ouvrir sa fiche ou deux lignes pour les ajouter au comparateur. Vous pouvez aussi télécharger le secteur filtré.
4. Revenez au district **15758** et cliquez sur **Simuler**. Remplacez le revenu médian de 44 450 $ par 66 000 $ et validez avec Entrée. L'estimation se recalcule. Ajoutez le profil initial et la simulation au comparateur.
5. Dans **Comparateur**, examinez jusqu'à quatre profils côte à côte. Donnez un nom à l'étude, rédigez vos conclusions et enregistrez le dossier.
6. Dans **Dossiers**, recherchez l'étude, modifiez ses notes ou téléchargez son rapport PDF et ses données CSV.

Les profils ajoutés au comparateur restent disponibles pendant la session. Enregistrez votre dossier avant de recharger l'onglet ou de fermer le navigateur.

## Lire les résultats

| Indicateur | Signification |
| --- | --- |
| Valeur recensée | Médiane des valeurs des logements du district en 1990 |
| Valeur estimée | Médiane estimée à partir du profil d'origine et de la position géographique |
| Écart initial | Valeur recensée moins valeur estimée |
| Écart relatif | Écart initial divisé par la valeur estimée, exprimé en pourcentage |
| Moyenne locale | Moyenne des médianes des autres districts dans le rayon choisi, chaque district ayant le même poids |
| Variation simulée | Estimation du profil modifié moins estimation du profil d'origine |

Une valeur supérieure à l'estimation apparaît en orange. Une valeur inférieure apparaît en bleu. Le classement des plus grands écarts utilise leur valeur absolue. Un écart important invite à examiner le cas. Il peut s'expliquer par les limites du modèle ou par des caractéristiques absentes des données.

La série est plafonnée autour de 500 000 $. Le code 500 001 signale ce plafond. Ces dossiers sont classés à part car l'écart exact reste inconnu. Les simulations font varier les entrées du modèle et ne démontrent pas de relation de cause à effet.

### Comprendre les résultats du modèle

- **Comprendre l’estimation** utilise `TreeExplainer` de SHAP sur la forêt qui a produit la prédiction. La référence est la moyenne de départ des arbres. Les dix contributions, positives ou négatives, s’y ajoutent pour retrouver la prédiction avant arrondi. Les deux mesures dérivées des pièces apparaissent séparément.
- **Fiabilité locale** exclut le district de départ et les voisins dont la valeur est plafonnée. L’erreur absolue est la distance en dollars entre la valeur recensée et la prédiction. Le panneau affiche la médiane de ces erreurs et le nombre de voisins dont l’erreur dépasse 20 % de leur estimation. Quand aucun voisin ne convient, élargissez le rayon. Ces mesures passées ne donnent pas d’intervalle de confiance pour un nouveau profil.
- **Courbe de simulation** fait varier une seule caractéristique entre deux bornes. La forêt recalcule chaque point en conservant le reste du profil et les coordonnées. Les variables dérivées sont recalculées. Si la valeur du profil est dans l’intervalle, le point orange la repère. Vous pouvez télécharger les points en CSV.

### Repérage sur la carte

Les numéros correspondent aux lignes du fichier source à partir de 1. La ville la plus proche sert de repère et ne garantit pas l'appartenance à une commune. Les distances à vol d'oiseau sont calculées avec la formule de Haversine.

Dans **Territoires** et **Estimation**, activez **Agrandir la carte** pour examiner le secteur en détail. Le cercle en pointillés délimite le rayon choisi. Dans **Territoires**, un clic sélectionne le district le plus proche. Survolez un point pour lire la valeur recensée et l’estimation. Si plusieurs districts partagent les mêmes coordonnées, le survol donne leur nombre et l’écart moyen des districts non plafonnés.

Les 20 640 districts occupent 12 590 positions distinctes. Les coordonnées sont arrondies. Quand plusieurs districts partagent une position, la liste à côté du numéro permet de passer de l'un à l'autre. La couleur du point indique le signe de leur écart moyen hors valeurs plafonnées. Le gris signale une position où toutes les valeurs affichées sont plafonnées.

Le tableau, les points et l'export du secteur suivent le filtre choisi. La moyenne locale reste calculée sur tous les voisins du district. En l'absence de voisin, elle reste indisponible.

## Importer un CSV

Pour tester l’import, ouvrez **Importer un CSV**, sélectionnez [districts.csv](frontend/public/districts.csv) et cliquez sur **Calculer les estimations**. Le tableau affiche une estimation pour chacun des cinq districts. Vous pouvez aussi récupérer ce fichier avec le bouton **Télécharger le modèle CSV**.

Pour utiliser vos propres données, conservez les en-têtes et utilisez un fichier UTF-8 avec des virgules entre les colonnes et un point pour les décimales. La limite est de 5 Mo et 20 640 lignes de données.

| Colonne | Unité |
| --- | --- |
| `MedInc` | Revenu médian en dizaines de milliers de dollars. Pour 44 450 $, saisir 4.445 dans le CSV et 44450 dans le formulaire. |
| `HouseAge` | Âge médian des logements en années entières |
| `AveRooms` | Nombre moyen de pièces par ménage, chambres comprises |
| `AveBedrms` | Nombre moyen de chambres par ménage |
| `Population` | Nombre d'habitants du district |
| `AveOccup` | Nombre moyen de personnes par ménage |
| `Latitude`, `Longitude` | Coordonnées en degrés, avec une longitude négative |
| `MedHouseVal` | Colonne facultative. Médiane recensée en centaines de milliers de dollars. |

Les huit entrées doivent rester dans les intervalles du [fichier source](data/california.csv). Le contrôle des coordonnées vérifie ces intervalles. Il revient à l'analyste de choisir des lieux californiens pertinents.

Le fichier téléchargé respecte l'ordre des lignes et ajoute `Estimation_USD_1990`. Si la colonne facultative est présente, il ajoute aussi `Ecart_USD_1990`. La colonne facultative sert uniquement à la comparaison. Le traitement par lot ne crée aucun dossier.

## Données et estimation

L'application utilise une forêt aléatoire de 100 arbres. Les huit entrées sont complétées par le nombre moyen de pièces hors chambres et la part des chambres dans le nombre total de pièces.

Pour estimer un district sans utiliser sa propre valeur recensée, le script regroupe les observations qui ont les mêmes coordonnées. Il répartit ces groupes en cinq lots. Chaque forêt apprend sur quatre lots et estime le cinquième. Chaque district dispose ainsi d'une estimation calculée sans les observations de sa position.

La simulation utilise la même forêt que l'estimation initiale. Pour une nouvelle position fournie par CSV, le programme choisit la forêt associée au point recensé le plus proche. Des districts proches peuvent appartenir à des lots différents. La précision dans une région entièrement nouvelle reste donc inconnue.

Pour reproduire la démonstration, utilisez les images Docker construites à partir de ce dépôt. Un nouvel entraînement sur un autre système peut produire de légers écarts malgré la graine fixe. À titre de contrôle, avec Docker, le district 15758 donne une estimation de 426 865 $. Sur les 397 voisins dans un rayon de 5 km, 315 ont une valeur non plafonnée. Leur erreur absolue médiane est de 41 407 $ et 93 dépassent le seuil de 20 %.

### Stockage

La base **`data/calivue.sqlite3`** est créée au démarrage. Avec Docker, le répertoire `data` est partagé avec la machine hôte. La table `districts` contient les profils, les coordonnées, les valeurs recensées et les estimations. Elle est actualisée à partir des données préparées lors de l'entraînement.

La table `studies` conserve le nom, la date, les notes et une copie des résultats de chaque dossier. Un réentraînement laisse ces copies intactes. Pour sauvegarder les dossiers, arrêtez l'application puis copiez le fichier SQLite. La base locale et les modèles générés sont exclus de Git.

Calivue est prévu pour un poste de travail local. Les dossiers sont communs aux utilisateurs de cette installation. L'application ne gère pas de comptes individuels.

## Organisation du code

| Emplacement | Contenu |
| --- | --- |
| [backend/main.py](backend/main.py) | Serveur FastAPI et routes d'estimation |
| [backend/model.py](backend/model.py) et [backend/train.py](backend/train.py) | Préparation des variables, entraînement et prédiction |
| [backend/market.py](backend/market.py) | Calcul des distances, secteurs et simulations |
| [backend/analysis.py](backend/analysis.py) | Profils similaires, calcul des erreurs locales, contributions SHAP et courbes |
| [backend/database.py](backend/database.py) et [backend/studies.py](backend/studies.py) | SQLite et gestion des dossiers |
| [backend/schemas.py](backend/schemas.py) | Validation des données saisies |
| [backend/batch.py](backend/batch.py) et [backend/reports.py](backend/reports.py) | Traitement par lot et exports |
| [frontend/app.py](frontend/app.py) et [frontend/api.py](frontend/api.py) | Navigation Streamlit et appels à FastAPI |
| [frontend/territories.py](frontend/territories.py) et [frontend/cartography.py](frontend/cartography.py) | Recherche, carte Folium et tableau des districts |
| [frontend/filters.py](frontend/filters.py) et [frontend/overview.py](frontend/overview.py) | Recherche multicritère et tableau de bord |
| [frontend/charts.py](frontend/charts.py) | Graphiques Altair du tableau de bord et de l’analyse des estimations |
| [frontend/estimate.py](frontend/estimate.py) et [frontend/diagnostics.py](frontend/diagnostics.py) | Saisie d’un profil libre et analyse de chaque estimation |
| [frontend/simulation.py](frontend/simulation.py) et [frontend/compare.py](frontend/compare.py) | Simulation et comparaison de profils |
| [frontend/studies.py](frontend/studies.py) et [frontend/batch.py](frontend/batch.py) | Dossiers et traitement des CSV |
| [frontend/public](frontend/public/) | [Leaflet](frontend/public/leaflet/leaflet-LICENSE.txt), styles et modèle CSV |
| [data](data/) | Données du recensement, fond de carte, villes et base locale |
| [tests](tests/) | Tests du serveur et de l'interface |

Le serveur publie la [documentation interactive de l'API](http://127.0.0.1:8001/docs). La route [de contrôle](http://127.0.0.1:8001/api/health) indique le nombre de districts disponibles.

## Développer sans Docker

Utilisez Python 3.12. Si les services Docker sont en marche, arrêtez-les avec `docker compose down` pour libérer les ports 8001 et 8501. Les commandes suivantes s'exécutent depuis la racine du dépôt.

### Préparer l'environnement Python

Sous Windows avec PowerShell, créez l'environnement et activez-le.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Sous macOS ou Linux, utilisez les commandes suivantes.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
```

Installez ensuite les dépendances et lancez l'API.

```sh
python -m pip install -r requirements-dev.txt
python -m uvicorn backend.main:app --port 8001 --reload
```

Si les modèles sont absents, ils sont créés au premier lancement dans `models/`. Pour les recalculer après une modification des données, arrêtez le serveur, lancez `python -m backend.train` et redémarrez le serveur.

### Lancer l'interface

Dans un second terminal, activez le même environnement Python depuis la racine puis démarrez Streamlit depuis le dossier de l'interface.

```sh
cd frontend
python -m streamlit run app.py
```

Ouvrez [l'interface](http://127.0.0.1:8501). Par défaut, elle utilise `http://127.0.0.1:8001/api`. La variable d'environnement `API_URL` permet d'indiquer une autre adresse. La [configuration de Streamlit](frontend/.streamlit/config.toml) fixe le port, le thème et la limite des imports.

### Vérifier les modifications

À la racine, avec l'environnement Python actif, lancez les contrôles suivants.

```sh
python -m unittest discover -v
ruff check backend frontend tests
ruff format --check backend frontend tests
```

Les tests utilisent des bases SQLite temporaires. Les tests de l'interface lancent Streamlit avec AppTest et appellent FastAPI en mémoire. Les tests du serveur comparent les estimations par lot aux valeurs individuelles des 20 640 districts. Le [fichier de vérification continue](.github/workflows/checks.yml) reprend ces contrôles pour les envois et les demandes de fusion sur GitHub.

## Sources

[California Housing](https://scikit-learn.org/stable/datasets/real_world.html#california-housing-dataset) fournit les données du recensement américain de 1990. Le fichier local reprend l'ordre de `fetch_california_housing(as_frame=True).frame`. Un district désigne ici un groupe de blocs de recensement.

Le fond de carte utilise les contours et routes du [Census Bureau](https://www.census.gov/geographies/mapping-files.html), les données physiques et urbaines de [Natural Earth](https://www.naturalearthdata.com/) et des lieux extraits de [GeoNames](https://www.geonames.org/) sous [licence CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Les tracés ont été simplifiés et les lieux limités à la Californie. Ces repères géographiques sont plus récents que les observations immobilières.
