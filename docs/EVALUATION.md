# Évaluation des modèles — TileVision AI

## Jeu de données et partition historique

Le jeu [Magnetic Tile Surface Defects](https://www.kaggle.com/datasets/alex000kim/magnetic-tile-surface-defects) contient 1 344 photographies de surface et 1 344 masques PNG. L’évaluation utilise les photographies. L’équipe a défini la correspondance de gravité pour le projet, sans validation par des mesures de résistance ni par une norme de contrôle industriel.

| Classe cible | Dossiers sources | Entraînement | Validation | Test | Total |
| --- | --- | ---: | ---: | ---: | ---: |
| `etat_normal` | MT_Free | 666 | 143 | 143 | 952 |
| `defaut_superficiel` | MT_Blowhole, MT_Fray, MT_Uneven | 174 | 38 | 38 | 250 |
| `defaut_critique` | MT_Crack, MT_Break | 100 | 21 | 21 | 142 |
| **Total** | **6 catégories** | **940** | **202** | **202** | **1 344** |

Deux tirages stratifiés sur les six catégories d’origine utilisent la graine 42. Le [manifeste](../results/split.csv) conserve les noms, catégories, classes cibles, empreintes MD5 et partitions. La vérification a détecté 1 344 images décodées distinctes. Des vues proches peuvent traverser les partitions.

L’[audit exploratoire de similarité](../results/similarity.csv) a identifié 431 paires entre partitions avec une corrélation de Pearson supérieure à 0,99 après redimensionnement bilinéaire en niveaux de gris à 32 × 32. Un second seuil de 0,50 sur les détails haute fréquence (image 224 × 224 moins un flou gaussien de rayon 3) retient 89 paires, dont 41 images de test proches du train ou de la validation. Sur les 161 autres images, les prédictions figées donnent 157 bonnes classifications, un macro-F1 de 0,9512 et 14 cas critiques sur 16 détectés pour ResNet-18. BaselineCNN obtient 117 bonnes classifications, un macro-F1 de 0,2806 et aucun cas critique détecté. Cette analyse a posteriori ne permet pas d’identifier les pièces physiques ni d’établir l’indépendance des lots.

## Méthode d’entraînement

- **Entrée commune.** Conversion RGB, redimensionnement bilinéaire à 224 × 224, mise à l’échelle sur [0, 1], puis normalisation avec les moyennes ImageNet (0,485, 0,456, 0,406) et les écarts types (0,229, 0,224, 0,225). L’entraînement ajoute des retournements horizontaux et verticaux, une rotation jusqu’à ±15° et des variations de luminosité et de contraste jusqu’à 15 %.
- **BaselineCNN.** Trois blocs convolutifs de 32, 64 et 128 canaux, moyenne spatiale globale et classificateur dense. Adam, taux de 0,001, entropie croisée non pondérée, 16 époques.
- **ResNet-18.** Initialisation ImageNet, tête à 128 unités et dropout de 0,4 et 0,3. Quatre époques avec les paramètres du réseau de base gelés et les statistiques BatchNorm mises à jour précèdent 20 époques de fine-tuning. AdamW utilise des taux de 0,00015 pour le réseau de base et de 0,0005 pour la tête, une décroissance cosinus et un écrêtage des gradients. Les poids de classes (0,4705, 1,8008 et 3,1333) proviennent de l’entraînement seul. Le lissage des étiquettes vaut 0,03.
- **Sélection.** Les lots contiennent 32 images. Le meilleur macro-F1 de validation de ResNet-18 (0,9621) est atteint à l’époque 21. Le rappel critique puis la perte départagent les égalités. La sélection des poids utilise la validation.

## Reproduire l’évaluation

L’entraînement historique a utilisé PyTorch 2.16 sur MPS. Le rejeu CPU a utilisé PyTorch 2.15 et Torchvision 0.29.2 avec Python 3.12. Les [métadonnées d’entraînement](../models/metrics.json) et l’[audit de rejeu avec empreintes des poids](../results/audit.json) sont disponibles.

```bash
python -m scripts.evaluate
```

Le script cherche `data/magnetic-tile-surface-defects/MT_*/Imgs`, le cache KaggleHub ou le téléchargement de la version 1. L’option `--data-dir /chemin/vers/dataset` accepte un répertoire contenant les six dossiers `MT_*`. Le script vérifie notamment la partition, les classes, leurs poids, les échantillons, les métriques et le macro-F1 de validation. Il exporte l’analyse des erreurs, les cartes Grad-CAM et l’audit de similarité. La perte de test de ResNet-18 utilise les poids de classes sans le lissage d’entraînement. Pour reproduire sa valeur, conserver les lots de 32 et pondérer la moyenne des pertes par la taille effective de chaque lot.

L’entraînement remplace les poids, les échantillons, les figures et les métriques. Utiliser une copie de travail dédiée et prévoir les poids ImageNet préentraînés en cache ou un accès réseau.

```bash
python train.py --batch-size 32 --baseline-epochs 16 --warmup-epochs 4 --finetune-epochs 20
jupyter notebook notebooks/entrainement_evaluation.ipynb
```

Le Model Lab présente les [courbes historiques](../results/training_curves.png) à partir du PNG conservé. Les nouveaux entraînements produisent les séries numériques dans `models/metrics.json`.

## Performances du test historique

| Modèle | Exactitude | Macro-F1 | Rappel critique | Précision critique | Inférence CPU moyenne |
| --- | ---: | ---: | ---: | ---: | ---: |
| BaselineCNN | 70,79 % | 0,2763 | 0,00 % | 0,00 % | 3,98 ms |
| ResNet-18 | 97,52 % | 0,9573 | 90,48 % | 95,00 % | 10,93 ms |

Les durées du [CSV historique](../results/comparison.csv) mesurent le modèle seul. L’interface distingue la durée d’inférence et celle du traitement de la requête.

![Matrices de confusion sur les mêmes 202 images de test](../results/confusion_matrix.png)

BaselineCNN prédit la classe normale, majoritaire, pour les 202 images. La moyenne spatiale peut aussi atténuer les signaux localisés. L’architecture, l’initialisation et la perte diffèrent entre les deux modèles, ce qui empêche d’attribuer l’écart à un seul facteur.

ResNet-18 classe deux défauts superficiels comme normaux, un comme critique et deux ruptures critiques comme normales. Le rappel de 19 cas sur 21 reste incertain sur une autre ligne de production.

### Grad-CAM et analyse des erreurs

Grad-CAM pondère les cartes du dernier bloc résiduel par les gradients moyens du logit de la classe prédite. La superposition indique les régions qui contribuent à cette classe. Les contours du défaut et les causes physiques nécessitent une analyse distincte.

| Rupture réelle | Grad-CAM de la prédiction normale | Score de la classe normale |
| --- | --- | ---: |
| ![Rupture du cas exp1_num_98080](../results/errors/exp1_num_98080.jpg) | ![Grad-CAM du cas exp1_num_98080](../results/errors/exp1_num_98080.png) | 79,54 % |
| ![Rupture du cas exp3_num_116981](../results/errors/exp3_num_116981.jpg) | ![Grad-CAM du cas exp3_num_116981](../results/errors/exp3_num_116981.png) | 76,96 % |

La [galerie d’erreurs](../results/errors/) couvre les cinq erreurs. Les scores softmax historiques sont non calibrés et le seuil de 85 % est une heuristique de relecture. L’avis humain reste nécessaire même lorsque le score est élevé. Les matériaux et conditions d’éclairage sont peu variés et le redimensionnement peut masquer les fissures fines.

## Expérience groupée à trois graines

Le [protocole groupé](../experiments/grouped-v2/README.md) maintient les groupes d’images visuellement similaires dans une même partition. Les trois graines partagent le test de 194 images. L’écart type mesure donc la variation entre entraînements sur ce test. Les résultats dépendent de la partition utilisée et les groupes visuels ne prouvent pas l’indépendance physique des pièces ou lots.

| Modèle | Exactitude moyenne ± écart type | Macro-F1 moyen ± écart type | Rappel critique moyen ± écart type |
| --- | ---: | ---: | ---: |
| CNN de référence pondéré | 37,97 % ± 20,02 points | 26,50 % ± 7,87 points | 19,05 % ± 9,53 points |
| ResNet-18 affiné | 97,25 % ± 2,14 points | 96,06 % ± 2,76 points | 90,48 % ± 4,77 points |

Le candidat prédésigné de graine 42 atteint 97,94 % d’exactitude, 96,63 % de macro-F1 et 90,48 % de rappel critique (19/21). L’ajustement de la température sur la validation réduit l’erreur de calibration attendue (ECE) de 5,96 % à 1,71 % sur le test. Le candidat doit être activé explicitement avec la commande du protocole.

[Résultats vérifiés](../experiments/grouped-v2/RESULTS.md) · [Métriques par graine](../experiments/grouped-v2/seed_metrics.csv) · [Agrégat](../experiments/grouped-v2/aggregate.json) · [Exécution GitHub Actions](https://github.com/essoktani-yazid/Industrial-Anomaly-Detection/actions/runs/52768409457)

[Retour au README](../README.md)
