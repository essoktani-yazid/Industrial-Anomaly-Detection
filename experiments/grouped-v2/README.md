# Protocole scientifique v2 — séparation par groupes visuels

Ce dossier documente une correction scientifique indépendante de la livraison initiale. Les artefacts de l'application historique restent inchangés jusqu'à validation du candidat et des livrables actualisés.

## Résultat vérifié du partitionnement

Les 1 344 JPEG ont été relus; les 1 344 masques PNG sont exclus. Les images ont été regroupées avant l'entraînement et avant le partitionnement, par composantes connexes de paires similaires. Seuils fixés à partir du diagnostic précédent : Pearson > 0,99 à 32 × 32, puis > 0,50 sur résidus haute fréquence à 224 × 224; les pixels exactement identiques sont également groupés. Les identifiants physiques de pièces ou de lots restent inconnus.

| Partition | Normal | Superficiel | Critique | Total |
|---|---:|---:|---:|---:|
| Train | 680 | 176 | 101 | 957 |
| Validation | 136 | 37 | 20 | 193 |
| Test | 136 | 37 | 21 | 194 |

- 1 167 groupes; plus grand groupe : 5 images.
- 208 paires signalées (948 candidates à basse résolution).
- **0 paire signalée et 0 groupe traversent les partitions.**
- Les fichiers de [preuve](protocol/) contiennent les empreintes et la répartition. Les six catégories sources sont présentes dans les trois partitions.
- Ce nouveau test n'est pas directement comparable au précédent : la partition a changé.

## Entraînement

Comparer le CNN entraîné de zéro et ResNet-18 affiné, **avec la même entropie croisée pondérée et label smoothing 0,03**, poids calculés uniquement sur le train. Les classes sont toutes prises en compte dans le macro-F1. Les architectures, optimisations et initialisations diffèrent, donc ce n'est pas une ablation causale isolée.

Les graines d'entraînement prédéfinies sont 42, 123 et 2027. La partition reste fixe (graine 42), et les checkpoints sont sélectionnés par macro-F1 de validation, puis rappel critique et perte. Le candidat de déploiement est **la graine 42**, désignée a priori. La température softmax est sélectionnée sur validation uniquement, puis NLL, Brier et ECE sont évalués sur test.

Commandes depuis la racine, avec les dépendances installées :

```bash
for seed in 42 123 2027; do
  python -m scripts.train_grouped --seed "$seed" --output ".local-training/seed-$seed"
done
python -m scripts.aggregate_grouped --runs .local-training --output experiments/grouped-v2
```

Les trois entraînements et le job de publication ont réussi. Consulter les [résultats vérifiés](RESULTS.md), [les métriques par graine](seed_metrics.csv) et [l’agrégation](aggregate.json). Les poids et figures du candidat prédésigné (graine 42) sont publiés dans [candidate/](candidate/). Les contrôles reproduisent les matrices et indicateurs à partir des prédictions, et vérifient les empreintes des poids et de la partition.

Le code de production et le rapport historique ne doivent pas être interprétés comme utilisant les nouveaux poids avant promotion. Toute évolution des résultats doit être reportée dans les captures, le PDF et la présentation.

## Exécution persistante (GitHub Actions)

Le workflow `scientific-training.yml` peut exécuter les trois graines en parallèle sur des CPU GitHub. Il est déclenché par un commit volontaire du fichier `RUN_TRAINING` sur `scientific-improvements`, ou manuellement si le workflow est installé sur la branche par défaut. Les poids et résultats vérifiés sont committés automatiquement sur cette seule branche une fois les trois jobs terminés. Cette exécution peut consommer plusieurs heures de minutes GitHub Actions ; vérifier le quota avant lancement.

## Lancer le candidat sans modifier la livraison historique

Après publication réussie des trois graines, depuis la racine du projet :

```bash
TILEVISION_ARTIFACT_ROOT="$PWD/experiments/grouped-v2/candidate" python -m uvicorn backend.app:app --host 127.0.0.1 --port 8000
npm --prefix frontend run dev -- --host 127.0.0.1 --port 5173
```

Le backend charge les poids du candidat, vérifie leurs empreintes SHA-256, utilise sa température ajustée sur validation et sert les nouvelles images et figures. Sa base SQLite est distincte de l'historique de la livraison initiale. Sans cette variable, l'application historique utilise ses poids d'origine. La promotion comme version de soutenance reste soumise à validation et à la mise à jour du rapport, des diapositives et de la démonstration.
