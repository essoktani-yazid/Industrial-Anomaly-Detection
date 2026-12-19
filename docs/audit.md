# TileVision AI · Audit du 19 décembre 2026

**Bilan mesuré** — 84 sur 85, soit 98,82 % des contrôles documentés sont conformes. Il reste à confirmer le lancement par les ports TCP de la machine de soutenance. L’application, ses poids et ses écrans ont été exécutés. Le contrôle de la configuration Docker ne permet pas de conclure au démarrage des conteneurs.

La source est le document de six pages de la Pre. Asmae Ouhmida, `Projet intégrateur DL & ML.pdf`, retrouvé à la racine de travail. Son empreinte SHA-256 est `f09b8bdea2fbec6319a446ec6ef3151322fa09f9f9975181a3d8aa2c705ac4c7`. La lecture inclut le schéma de la page 3. Le sujet retenu est le projet 3 de la page 4. Les six autres sujets sont des exemples alternatifs.

## Méthode

Chaque ligne numérotée compte une fois, sans pondération. Seuls les statuts **Oui** entrent au numérateur. Le document ne fixe aucun barème chiffré. Cette convention d’audit ne préjuge donc pas de la note. Les rappels d’une même obligation sont regroupés. L’exigence de trois compléments de la page 3 couvre celle d’un complément de la page 1. Les choix PyTorch et React sont expressément autorisés. Le retour des probabilités, recommandé pour l’API et nécessaire à l’écran, est vérifié avec le top 3. Le prétraitement identique concerne le chemin déterministe. Les augmentations ne concernent que l’entraînement.

Les preuves renvoient aux fichiers depuis la racine de la livraison, aux [captures](screenshots/), au [journal des commandes](validation.txt), au [rejeu scientifique](../results/audit.json) et à la [vidéo](video_demo.webm). Les statuts décrivent l’état après intervention.

## Modèles et chaîne de prédiction

| ID | Exigence du PDF | Implémentation | Preuve | Statut | Correction ou suite |
|---|---|---|---|---|---|
| 01 | p. 1 · Trois étudiants | Imane Mekkaoui, Yazid Essoktani, Ahmed Douyry | Rapport p. 1, diapo 1 | Oui | — |
| 02 | p. 1, 4 · Sujet industriel à trois états | Tuile normale, défaut superficiel ou critique | models/class_mapping.json, tests/test_api.py | Oui | Gravité présentée comme hypothèse |
| 03 | p. 1 · Framework autorisé | PyTorch, Torchvision | backend/model_utils.py | Oui | — |
| 04 | p. 1 · Justifier le préentraînement | ImageNet pour exploiter les 100 exemples critiques du train | Rapport p. 5 | Oui | Contribution isolée non revendiquée |
| 05 | p. 1 · Modèle de référence | BaselineCNN à trois blocs | train.py, models/baseline_model.pth | Oui | — |
| 06 | p. 1 · Version améliorée | ResNet-18, tête régularisée et pondération | train.py, rapport p. 5 | Oui | — |
| 07 | p. 1, 2 · Évaluation et résultats sur test | 202 mêmes images et scores par classe | results/split.csv, results/audit.json | Oui | Rejeu étendu à toutes les métriques |
| 08 | p. 1, 5, 6 · Meilleur modèle entraîné, fourni et rechargeable | Époque 21, rechargement sans accès à ImageNet | models/best_model.pth, scripts/evaluate.py | Oui | Revalidation du macro-F1 à 0,9621 |
| 09 | p. 2 · Classes reconnues | Six sources vers trois classes nommées | /model-info, rapport p. 3 | Oui | — |
| 10 | p. 2 · Taille attendue | Tenseur RGB 3 × 224 × 224 | backend/preprocessing.py, test_model_info_endpoint | Oui | — |
| 11 | p. 2 · Normalisation | Mise à l’échelle puis moyennes et écarts-types ImageNet | get_eval_transform, rapport p. 4 | Oui | — |
| 12 | p. 2 · Matrice de confusion | Deux matrices, lignes réelles et colonnes prédites | results/confusion_matrix.png, capture 06-matrices | Oui | Vérification case par case |
| 13 | p. 2 · Limites principales | Déséquilibre, domaine, détail fin, erreurs et proximité des vues | Rapport p. 11–12, Model Lab | Oui | Réserve ajoutée sur les pièces |
| 14 | p. 5 · Chargement unique au démarrage | Une instance par réseau et processus, mode évaluation | backend/app.py, test_compare_matches_models_without_persisting | Oui | Baseline facultative |
| 15 | p. 5 · Prétraitement cohérent | Transformations d’évaluation partagées, contrôle des métadonnées | backend/services/inference.py, train.py | Oui | Blocage des métriques incompatibles |

## API, données et architecture

| ID | Exigence du PDF | Implémentation | Preuve | Statut | Correction ou suite |
|---|---|---|---|---|---|
| 16 | p. 1–3, 5 · FastAPI opérationnelle | Application ASGI et protocole Uvicorn | backend/app.py, scripts/http_client.py, journal | Oui | — |
| 17 | p. 2 · GET /health | État, modèle chargé, appareil | test_health_endpoint et requête Swagger | Oui | — |
| 18 | p. 2 · GET /model-info | Classes, métriques et prétraitement | tests/test_api.py, Model Lab | Oui | Disponibilité du comparateur ajoutée |
| 19 | p. 2 · POST /predict | Image multipart et prédiction enregistrée | test_predict_real_samples sur trois JPEG | Oui | — |
| 20 | p. 2 · Documentation automatique testable | Swagger UI sur /docs et schéma OpenAPI | capture 08-swagger, exécution de /health depuis Swagger | Oui | Ressources rendues locales |
| 21 | p. 1, 3, 5 · Fichier HTTP, JSON retour et chaîne complète | React → requête multipart → FastAPI → prétraitement → réseau → réponse JSON → résultats | scripts/browser.py --http, journal, vidéo | Oui | Transport HTTP/1.1 sur sockets locales |
| 22 | p. 1, 5, 6 · Gestion des erreurs | Taille, format, contenu, champs, modèle et panne réseau | tests/test_api.py, tests/test_history.py, capture 07-error | Oui | Dégradation contrôlée du comparateur |
| 23 | p. 5 · Interface graphique fonctionnelle | Six vues React et navigation par fragments | frontend/src/main.tsx, scripts/browser.py | Oui | Vérifiée de 320 à 1 440 px |
| 24 | p. 5 · Application lançable et testable devant l’enseignante | Démarrage automatisé vérifié, commandes Uvicorn/Vite fournies | Vidéo et journal, environnement sans ouverture de port | Réserve | Confirmer /api/health et une inspection via les ports 5173 et 8000 en salle |

## Écrans imposés

| ID | Exigence du PDF | Implémentation | Preuve | Statut | Correction ou suite |
|---|---|---|---|---|---|
| 25 | p. 2 · Accueil, nom | TileVision AI | capture 01-home | Oui | — |
| 26 | p. 2 · Finalité | Aide au contrôle qualité | Home.tsx, capture 01-home | Oui | — |
| 27 | p. 2 · Problème traité | Anomalies de surface des tuiles magnétiques | Home.tsx, capture 01-home | Oui | — |
| 28 | p. 2 · Illustration | Photographies réelles et curseur Grad-CAM | samples/, results/example_cam.png | Oui | Image entière, légendes adaptées au curseur |
| 29 | p. 2 · Bouton vers la prédiction | Commencer une inspection | Vidéo 00:07 | Oui | — |
| 30 | p. 1–2 · Fournir une donnée réelle, choisir ou déposer | Sélecteur, glisser-déposer et exemples | scripts/browser.py, capture 02-inspection | Oui | Dépôt réel testé dans le DOM |
| 31 | p. 2 · Prévisualiser | Aperçu et taille du fichier | capture 02-inspection | Oui | — |
| 32 | p. 1–2 · Déclencher depuis l’interface | Lancer l’inspection | Vidéo 00:18–00:30 | Oui | — |
| 33 | p. 2 · Recevoir le résultat sans terminal | Ouverture de la fiche enregistrée | scripts/browser.py, capture 03-results | Oui | — |
| 34 | p. 1, 3 · Classe prédite | Badge de gravité | capture 03-results, trois cas Chromium | Oui | — |
| 35 | p. 1, 3, 5 · Confiance | Score softmax en pourcentage | /predict et capture 03-results | Oui | Mise en garde sur le calibrage |
| 36 | p. 2–3 · Top 3 et probabilités | Classement décroissant complet | test_compare_matches_models_without_persisting, capture 03-results | Oui | Scores contrôlés face aux logits |
| 37 | p. 3 · Graphique des probabilités | Trois barres avec valeurs | scripts/browser.py, capture 03-results | Oui | — |
| 38 | p. 3 · Temps de traitement | Traitement et inférence séparés, hors transport et écriture SQLite | backend/services/inference.py, capture 03-results | Oui | Retrait des anciens temps fixes du rapport |
| 39 | p. 1, 3 · Message interprétable | Conseil par classe et contrôle humain | ADVICE, capture 03-results | Oui | Alerte de faible confiance dédoublonnée |
| 40 | p. 3 · Modèle, framework | PyTorch dans le titre secondaire | capture 06-model | Oui | — |
| 41 | p. 3 · Architecture générale | Section dépliable des deux architectures | ModelLab.tsx, /model-info | Oui | — |
| 42 | p. 3 · Classes dans les informations modèle | Section données, dossiers et effectifs | ModelLab.tsx, /model-info | Oui | — |
| 43 | p. 3 · Métriques principales | KPI, précision, rappel, F1 et matrices | captures 06-model et 06-matrices | Oui | Sélection et comparaison interactives |
| 44 | p. 3 · Limites affichées | Section dépliable dédiée | Vidéo 02:11 | Oui | Vues proches signalées |
| 45 | p. 3 · Mention explicite d’intelligence artificielle | Mention visible sous les sections | capture 06-model | Oui | — |
| 46 | p. 1, 3 · Au moins trois compléments | Six fonctions du catalogue vérifiées | Détail ci-dessous | Oui | — |

### Fonctions proposées par l’enseignante

| Fonction | État et preuve |
|---|---|
| Historique | Opérationnel, recherche, filtres, détail et pagination, capture 05-history |
| Export PDF ou CSV | CSV individuel et filtré vérifié par téléchargement |
| Webcam | Option non retenue |
| Comparaison de deux images | Option non comptée. Le curseur oppose une photo à sa propre carte |
| Authentification | Option non retenue, usage local de confiance |
| Retour correct ou incorrect | Deux statuts, classe corrigée et persistance après rechargement |
| Grad-CAM | Couche finale, PNG comparé à la référence, curseur manipulé |
| Traitement de plusieurs images | Option non retenue |
| Tableau de bord | Compteurs, répartition, chronologie et moyenne, capture 04-dashboard |
| Sauvegarde en base | SQLite transactionnelle avec réouverture vérifiée dans test_history_round_trip |

## Remise, organisation et documentation

| ID | Exigence du PDF | Implémentation | Preuve | Statut | Correction ou suite |
|---|---|---|---|---|---|
| 47 | p. 5 · Dossier NomEquipe_ProjetDL | Racine TileVisionAI_ProjetDL dans le ZIP d’évaluation | Inventaire de l’archive | Oui | Archive distincte des anciennes versions |
| 48 | p. 5, 6 · Code API et prétraitement | Entrée, routes, services et traitements | backend/app.py, preprocessing.py, api/, services/ | Oui | — |
| 49 | p. 2, 5, 6 · Code interface et ressources | Équivalent React du dossier interface/main.py du schéma | frontend/src/main.tsx, styles/, samples/ | Oui | Correspondance explicitée dans le README |
| 50 | p. 5, 6 · Notebook et entraînement | Notebook exécuté avec les poids fournis et entraînement activable | notebooks/entrainement_evaluation.ipynb, train.py | Oui | Perte et analyse de sensibilité harmonisées |
| 51 | p. 5, 6 · Tests de prédiction | Cas réels, erreurs et cohérence PyTorch | tests/test_api.py | Oui | Tests ajoutés |
| 52 | p. 5 · Échantillons 1 et 2 | Trois fichiers identiques à leurs originaux du test | samples/exemple_1.jpg à exemple_3.jpg, scripts/evaluate.py | Oui | Comparaison octet par octet |
| 53 | p. 5 · Fichier matrice | PNG de comparaison | results/confusion_matrix.png | Oui | — |
| 54 | p. 5 · Fichier comparatif | Scores et benchmark CPU d’origine | results/comparison.csv | Oui | Vérification contre métadonnées et rejeu |
| 55 | p. 5 · Code organisé et commenté | Modèles, transformations, stockage, composants et scripts distincts | backend/, frontend/src/, scripts/ | Oui | Laboratoire séparé du suivi |
| 56 | p. 1, 5 · Dépendances | Installation Python et verrou npm | requirements.txt, backend/requirements.txt, frontend/package-lock.json | Oui | — |
| 57 | p. 1, 5 · README avec installation | Prérequis, commandes, configuration, exécution et limites | README.md | Oui | Mis à jour |
| 58 | p. 5, 6 · Rapport PDF de 8 à 12 pages | 12 pages A4 vérifiées | rapport.pdf, scripts/report.py | Oui | Régénéré avec captures actuelles |
| 59 | p. 6 · Contexte et problématique | Déséquilibre et défauts manqués | Rapport p. 2 | Oui | — |
| 60 | p. 6 · Objectifs | Aide à l’opérateur et traçabilité | Rapport p. 2 | Oui | — |
| 61 | p. 6 · Description de la base | Effectifs, provenance et regroupement | Rapport p. 3 | Oui | — |
| 62 | p. 6 · Prétraitement | Répartition, transformations et augmentations | Rapport p. 4 | Oui | Réserve sur les vues liées |
| 63 | p. 6 · Deux modèles | Architectures et hyperparamètres | Rapport p. 5 | Oui | — |
| 64 | p. 6 · Architecture de l’application | Flux aller et retour | Rapport p. 6 | Oui | — |
| 65 | p. 6 · Développement API | Routes, contrats et erreurs | Rapport p. 7 | Oui | /compare documenté |
| 66 | p. 6 · Conception interface | Écrans, fonctions et captures | Rapport p. 8–9 | Oui | Captures renouvelées |
| 67 | p. 6 · Tests et résultats | Matrices, pertes, erreurs, tests logiciels | Rapport p. 10–11 | Oui | Sensibilité ajoutée |
| 68 | p. 6 · Limites et perspectives | Validation externe et calibration | Rapport p. 12 | Oui | — |
| 69 | p. 5, 6 · Présentation de dix diapositives maximum | 10 diapositives | presentation.pptx, scripts/slides.py | Oui | Régénérée et contrôlée |
| 70 | p. 6 · Problème | Cassures rares | Diapo 1 | Oui | — |
| 71 | p. 6 · Utilisateurs | Opérateur, qualité et équipe IA | Diapo 2 | Oui | — |
| 72 | p. 6 · Données | Classes, effectifs et partitions | Diapo 3 | Oui | — |
| 73 | p. 6 · Modèle et framework | Deux réseaux PyTorch | Diapo 4 | Oui | — |
| 74 | p. 6 · Améliorations | Pondération et ajustement progressif | Diapo 5 | Oui | — |
| 75 | p. 6 · Architecture applicative | React, FastAPI, PyTorch et SQLite | Diapo 6 | Oui | Nouvelle route ajoutée |
| 76 | p. 6 · Interface | Prédiction et interprétation | Diapo 7 | Oui | — |
| 77 | p. 6 · Résultats | Comparaison des matrices et KPI | Diapo 8 | Oui | — |
| 78 | p. 6 · Démonstration | Inspection, Playground et erreur | Diapo 9 | Oui | Scénario actualisé |
| 79 | p. 6 · Limites et perspectives | Cassures manquées et lots indépendants | Diapo 10 | Oui | Sensibilité ajoutée |
| 80 | p. 6 · Vidéo de deux à trois minutes | WebM légendé de 138,05 s | docs/video_demo.webm, lecture Chromium | Oui | Vidéo créée |
| 81 | p. 6 · Démarrage | Journal réel Uvicorn, santé et ouverture de React | 00:00–00:13 | Oui | — |
| 82 | p. 6 · Introduction d’une donnée | Aperçu des deux photos | 00:18 et 00:30 | Oui | — |
| 83 | p. 6 · Envoi de la requête | Bouton et légende POST /predict issue de la réponse observée | 00:18–00:30 | Oui | — |
| 84 | p. 6 · Prédiction obtenue | Résultats normal et critique | 00:23 et 00:35 | Oui | — |
| 85 | p. 6 · Traitement d’une erreur | JPEG corrompu, HTTP 400, historique inchangé | 01:55–02:11 | Oui | — |

## Audit scientifique et technique

### Ce que les résultats permettent de dire

Le rejeu utilise Python 3.12, PyTorch 2.15.0 et Torchvision 0.29.2 sur CPU. L’entraînement consigné utilise PyTorch 2.16.0 sur MPS. Les poids fournis ont été conservés. Aucun nouvel entraînement ni ajustement sur test n’a été effectué. Les sept cellules de code du notebook ont été réexécutées dans IPython avec les checkpoints fournis.

| Contrôle | Constat et portée |
|---|---|
| Données | 1 344 JPEG en niveaux de gris, 103 à 632 pixels de large et 222 à 403 de haut. Les 1 344 masques PNG sont exclus. Free donne 952 images normales. Blowhole, Fray et Uneven donnent 250 cas superficiels. Crack et Break donnent 142 cas critiques. La sévérité reste une convention pédagogique. |
| Répartition | Deux tirages stratifiés sur six catégories, graine 42. Les effectifs normal, superficiel et critique sont 666/174/100 pour l’entraînement, 143/38/21 pour la validation et 143/38/21 pour le test. Le manifeste recalculé coïncide avec le fichier conservé. Les trois exemples sont identiques aux originaux du test. |
| Doublons | 1 344 empreintes de fichiers et 1 344 images décodées uniques. La proximité visuelle impose une réserve distincte, détaillée ci-dessous. |
| Transformations | Même conversion RGB, taille 224 × 224, mise à l’échelle et standardisation ImageNet. Retournements, rotation et variations photométriques limités au train. L’étirement des photos rectangulaires peut déformer les défauts minces. |
| BaselineCNN | Trois blocs de 32, 64 et 128 canaux, moyenne globale et tête dense. Adam, perte non pondérée, 16 époques. Le premier meilleur macro-F1 de validation, 0,2763, conserve l’époque 1. Les 202 prédictions de test sont normales. |
| ResNet-18 | Tête de 128 unités, dropout 0,4 et 0,3, AdamW, lissage 0,03. Les poids 0,4705, 1,8008 et 3,1333 sont recalculés sur le train. Pendant quatre époques seuls les paramètres de la tête sont optimisés, les statistiques BatchNorm évoluent. Puis dégel complet et décroissance cosinus. Le checkpoint 21/24 redonne 0,9621 en validation. |
| Résultats | Toutes les métriques de test consignées sont reproduites à la précision enregistrée. Les deux matrices, les rapports par classe, les données du CSV et les métadonnées des deux checkpoints concordent. Le coût CPU du CSV est celui du benchmark original de 100 images après cinq passages de chauffe. Les mesures de l’interface varient à chaque appel. |
| Pertes | L’évaluation initiale de contrôle ne vérifiait pas les pertes. Le rejeu reprend les lots de 32, la moyenne des pertes par lot pondérée par l’effectif, et les poids de classe pour ResNet-18 sans lissage au test. Pertes retrouvées de 0,7871 et 0,1560. Les fonctions de coût diffèrent. |
| Courbes | Le tracé archivé montre 16 et 24 époques. Les meilleures valeurs ont été revérifiées. Le détail numérique de chaque époque manque. Les filtres affichent les volets de la figure et le curseur situe une époque. Le code d’entraînement conserve désormais les séries des futures expériences. |
| Prédictions | Pour les trois JPEG, les scores et l’ordre des classes de /compare sont confrontés directement à PyTorch. L’essai ne crée aucune inspection. Les tests vérifient le JSON, les images, la confiance et le classement de /predict. Le seuil d’avertissement de 85 % est heuristique. |
| Grad-CAM | Le logit prédit est rétropropagé jusqu’au dernier bloc résiduel. Le verrou protège aussi la passe avant. Le PNG de référence est comparé au résultat API sur exemple_1.jpg. Les cinq erreurs et leurs cartes sont exportées. Une carte d’activation ne localise pas nécessairement le défaut physique. |

| Réseau | Correctes | Exactitude | Macro-F1 | Précision critique | Rappel critique | F1 critique |
|---|---:|---:|---:|---:|---:|---:|
| BaselineCNN | 143/202 | 70,79 % | 0,2763 | 0 %¹ | 0/21 | 0 |
| ResNet-18 | 197/202 | 97,52 % | 0,9573 | 95 % | 19/21 | 0,9268 |

¹ Aucune prédiction critique pour BaselineCNN. La convention de calcul fixe à zéro la précision sans prédiction positive.

Les matrices, dans l’ordre normal, superficiel, critique, sont `[[143,0,0],[38,0,0],[21,0,0]]` et `[[143,0,0],[2,35,1],[2,0,19]]`. Les deux cassures manquées reçoivent un score « normal » de 79,54 % et 76,96 %. Les trois autres erreurs concernent des défauts superficiels. Le changement simultané de l’architecture, des poids initiaux et du coût empêche d’attribuer le gain à un seul facteur.

### Risque de fuite entre partitions

Le script [similarity.py](../scripts/similarity.py) recherche des images proches sans utiliser leurs étiquettes. Parmi les paires de partitions différentes, 431 dépassent une corrélation de Pearson de 0,99 après réduction bilinéaire à 32 × 32. Le second filtre impose une corrélation supérieure à 0,50 sur les détails obtenus à 224 × 224 en soustrayant un flou gaussien de rayon 3. Ces seuils sont des choix exploratoires. Voir les [paires et coefficients](../results/similarity.csv).

Les 89 paires signalées comprennent 38 paires validation–entraînement, 43 test–entraînement et 8 test–validation. Une photo peut figurer dans plusieurs paires. Par exemple, exp5_num_88170.jpg et exp5_num_85642.jpg sont deux clichés de fissure proches, le premier en test et le second en entraînement. Les identifiants de pièce ou de lot manquent. L’indépendance physique entre les ensembles reste donc indéterminée.

Après exclusion descriptive des 41 images de test concernées, 161 restent, dont 16 critiques. BaselineCNN obtient 117/161, un macro-F1 de 0,2806 et un rappel critique nul. ResNet-18 obtient 157/161, un macro-F1 de 0,9512 et un rappel critique de 14/16 (87,50 %). Ces calculs utilisent les mêmes prédictions figées. Ils ne corrigent pas une proximité éventuelle entre entraînement et validation. Une nouvelle collecte identifiée par pièce et un découpage par groupe permettraient une évaluation externe.

## Contrôle des six interfaces

| Interface | Problème ou risque initial | Intervention et vérification |
|---|---|---|
| Accueil | Recadrage susceptible de masquer un bord, légendes persistantes aux extrêmes | Photo entière, légendes adaptées au curseur et espacement mobile. Navigation directe vers les exemples. |
| Inspection | Retour tardif d’une requête susceptible d’ouvrir un autre résultat après navigation | Contrôle de la route avant redirection. Sélection, dépôt, aperçu, envoi et rejet de JPEG illisible vérifiés. |
| Résultats | Alerte répétée et classe réelle préremplie après une validation | Message unique mis en évidence, choix distinct obligatoire, avis rechargé, CSV individuel, contrôle Grad-CAM. |
| Tableau de bord | Aucun accès direct au détail d’un compteur | Compteurs par classe reliés aux résultats filtrés. Tests avec base vide et trois prédictions réelles. |
| Historique | Tableau large sur téléphone, filtres sans réinitialisation groupée | Présentation par fiche sur mobile, effacement groupé, recherche, consultation et contrôle du fichier exporté. |
| Modèle | Fiche statique et figure unique | Model Lab, sélecteur, comparaison, indicateurs, détail par classe, matrices liées, volets d’apprentissage, essai sur fichier ou exemple, limites repliables. |

## Validation et réserves

- Les [sorties des commandes](validation.txt) consignent 21 tests Pytest et 13 Vitest réussis, Oxlint, TypeScript, build Vite et validation de Compose. Aucun résultat de CI distante n’est revendiqué.
- Chromium 156.0.8078.47 a chargé le build réel et les deux modèles, d’abord avec le client ASGI puis avec le protocole HTTP/1.1 d’Uvicorn. Playwright relaie les ressources et les requêtes. SQLite est isolée dans un dossier temporaire. Les six vues et les quatre volets du laboratoire sont parcourus à 320, 390, 820, 1 024 et 1 440 px, sans débordement horizontal de la page. Le rejet HTTP 400 et la coupure réseau volontaire sont les deux erreurs attendues. Aucune erreur de page ni alerte console imprévue.
- Le système interdit l’écoute sur un port TCP et l’accès au socket du moteur Docker. Le passage par les proxys Vite ou Nginx et le démarrage des conteneurs n’ont donc pas été validés. Docker, le Model Lab et les tests de responsivité ne sont pas des critères supplémentaires du PDF.
- Le rapport a été régénéré à partir du HTML courant, avec contrôle des marges, des 12 pages et du texte. La présentation contient 10 diapositives. Les limites géométriques et un aperçu HTML ont été contrôlés. Le rendu natif PowerPoint peut varier selon les polices installées.
- La vidéo est un montage légendé d’une session Chromium automatisée, sans piste audio. Lecture complète vérifiée dans Chromium, durée 138,05 s et accès aux 24 étapes. Le PDF ne prescrit ni narration ni format vidéo particulier.
- Les anciens ZIP et bundles de travail précèdent les corrections. Seule la nouvelle archive d’évaluation rassemble la livraison courante. Le dossier repo_check et les archives précédentes ont été conservés séparément. Aucun commit ou push.
