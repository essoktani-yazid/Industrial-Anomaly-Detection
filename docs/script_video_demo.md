# Démonstration de TileVision AI

[Lire la vidéo WebM](video_demo.webm) dans Chromium. Durée de 2 min 18 s, format 1 440 × 1 050, légendes françaises intégrées, sans piste audio.

Le montage reprend des étapes d’une session automatisée dans le navigateur, avec des pauses de lecture. Le premier écran reprend le journal réel de démarrage et la réponse de santé. Les durées à l’écran sont celles de cette exécution. Les autres captures utilisent une base temporaire distincte avec trois inspections. Aucun historique personnel n’est inclus.

| Repère | Action et résultat |
| --- | --- |
| 00:00 | Démarrage de FastAPI et contrôle de disponibilité du réseau. |
| 00:07 | Ouverture du build React et accès à l’inspection. |
| 00:18 | Import de la photo exemple_2.jpg et vérification de l’aperçu. |
| 00:23 | Envoi de POST /predict et réponse HTTP 200. Le modèle prédit un état normal avec 89,33 % de confiance. |
| 00:30 | Import de la cassure exemple_1.jpg. La réponse indique un défaut critique avec 98,3 % de confiance. |
| 00:42 | Déplacement du curseur Grad-CAM, puis enregistrement de l’avis. |
| 00:54 | Filtre sur la classe critique, téléchargement CSV puis tableau de bord. |
| 01:10 | Comparaison des scores, des matrices en effectifs et en pourcentages et des courbes d’origine. |
| 01:44 | Essai de la même cassure dans le Playground. Les deux modèles divergent. |
| 01:55 | Import de données illisibles portant l’extension JPG. Le serveur renvoie HTTP 400 à 02:00 et aucune nouvelle ligne n’est créée. |
| 02:11 | Limites du jeu de données et rôle du contrôle humain. |

## Reproduire la capture

Depuis la racine du projet, avec l’environnement Python actif et les dépendances du README installées, exécuter les commandes suivantes.

```bash
npm --prefix frontend run build
python -m playwright install chromium
python -m scripts.demo
```

Le script ferme les services temporaires après la capture. Il vérifie la durée et le décodage des 24 étapes dans Chromium avant de remplacer le fichier. Il utilise le protocole HTTP/1.1 d’Uvicorn sur une paire de sockets locales et relaie les requêtes du navigateur avec Playwright. Les écrans de démarrage et de prédiction reprennent les journaux et les réponses que le script a obtenus.

## Présenter en direct

Démarrer l’API puis Vite selon le [README](../README.md). Vérifier la disponibilité de l’API et ouvrir l’accueil. Suivre les repères ci-dessus. Pour reproduire le rejet sans endommager une photo, créer un nouveau fichier avec un nom réservé à l’essai.

```bash
python -c "from pathlib import Path; Path('illisible.tmp.jpg').open('xb').write(b'corrupt')"
```

Importer ce fichier dans Inspection. Le serveur doit refuser son contenu et l’historique doit rester inchangé.
