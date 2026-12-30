# Résultats du protocole groupé v2

Les trois entraînements utilisent le même jeu de test, séparé par groupes visuels.
La graine 42 est désignée à l'avance pour le candidat. Aucun classement par métrique test.
Ces groupes ne sont pas des identifiants de pièces physiques.

| Modèle | Graine | Accuracy | Macro-F1 | Rappel critique | ECE avant/après |
|---|---:|---:|---:|---:|---:|
| baseline_cnn | 42 | 31.96% | 0.2409 | 19.05% | 0.0275 / 0.0691 |
| resnet18_improved | 42 | 97.94% | 0.9663 | 90.48% | 0.0596 / 0.0171 |
| baseline_cnn | 123 | 21.65% | 0.2011 | 28.57% | 0.1437 / 0.1890 |
| resnet18_improved | 123 | 94.85% | 0.9306 | 85.71% | 0.0598 / 0.0418 |
| baseline_cnn | 2027 | 60.31% | 0.3529 | 9.52% | 0.2588 / 0.2423 |
| resnet18_improved | 2027 | 98.97% | 0.9850 | 95.24% | 0.0638 / 0.0070 |

## Variabilité (moyenne ± écart-type échantillonnal sur 3 graines)

| Modèle | Accuracy | Macro-F1 | Rappel critique |
|---|---:|---:|---:|
| baseline_cnn | 0.3797 ± 0.2002 | 0.2650 ± 0.0787 | 0.1905 ± 0.0953 |
| resnet18_improved | 0.9725 ± 0.0214 | 0.9606 ± 0.0276 | 0.9048 ± 0.0477 |

La température est ajustée exclusivement sur les logits de validation. ECE (15 intervalles), NLL et Brier sont disponibles par graine.
Un score calibré sur ce corpus ne prouve pas sa calibration sur des lots externes.

## Cas concrets du candidat (graine 42)

Les trois images exportées sont des exemples du jeu de test, et non une sélection de prédictions nécessairement correctes. Le fichier `candidate/results/predictions.csv` conserve les résultats authentiques.

| Image | Classe réelle | Prédiction ResNet-18 | Probabilité calibrée |
|---|---|---|---:|
| exemple_1.jpg | Défaut critique | Défaut critique | 99,90 % |
| exemple_2.jpg | État normal | Défaut superficiel | 99,99 % |
| exemple_3.jpg | Défaut superficiel | Défaut superficiel | 100,00 % (arrondi) |

L'image normale mal classée constitue un faux positif avec confiance élevée, malgré une amélioration de l'ECE globale. La calibration n'élimine donc pas les erreurs individuelles. Le test d'intégration doit reproduire ces prédictions enregistrées, pas présupposer l'exactitude de toutes les images.

Le candidat et les checkpoints d'origine sont séparés. Ne remplacer la livraison historique qu'après validation de la nouvelle intégration et régénération de ses livrables.
