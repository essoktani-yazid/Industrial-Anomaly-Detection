<div align="center">
  <img alt="TileVision AI" src="https://capsule-render.vercel.app/api?type=waving&amp;color=00B4D8&amp;height=150&amp;section=header&amp;text=TileVision%20AI&amp;fontSize=50&amp;fontAlignY=35&amp;fontColor=ffffff&amp;animation=fadeIn" width="100%" />
  <img alt="Inspection de tuiles magnétiques, visualisation Grad-CAM et suivi des inspections" src="https://readme-typing-svg.herokuapp.com?font=JetBrains+Mono&amp;weight=700&amp;size=20&amp;duration=3000&amp;pause=1000&amp;color=00B4D8&amp;center=true&amp;vCenter=true&amp;width=600&amp;lines=Inspection+de+tuiles+magn%C3%A9tiques;Visualisation+des+pr%C3%A9dictions+avec+Grad-CAM;Suivi+des+inspections+et+avis+op%C3%A9rateur" />
  <br />
  <p>
    <img alt="PyTorch" src="https://img.shields.io/badge/PyTorch-EE4C2C?style=for-the-badge&amp;logo=pytorch&amp;logoColor=white" />
    <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&amp;logo=fastapi&amp;logoColor=white" />
    <img alt="React" src="https://img.shields.io/badge/React-20232A?style=for-the-badge&amp;logo=react&amp;logoColor=61DAFB" />
  </p>
</div>

---

# TileVision AI

## À propos du projet

**TileVision AI** aide un opérateur à inspecter une photo de tuile magnétique. L’interface en français affiche les scores des trois classes (état normal, défaut superficiel, défaut critique) et un aperçu Grad-CAM des régions qui ont influencé la prédiction. L’opérateur peut ensuite confirmer ou corriger la classe proposée.

> [!NOTE]
> Le [guide d’architecture](docs/ARCHITECTURE.md) décrit le trajet d’une image, du navigateur à la fiche d’inspection.

### Aperçu en action

<div align="center">
  <img src="docs/screenshots/03-results.png" alt="Fiche d’inspection d’une tuile avec défaut critique, scores et comparaison de la photo avec la superposition Grad-CAM" width="85%" />
  <p><em>Résultat d’une inspection sur un échantillon réel.</em></p>
</div>

<details>
  <summary><b>Voir les captures d’écran</b></summary>

  <table width="100%">
    <tr>
      <td width="50%" align="center"><b>Import et aperçu</b><br /><img src="docs/screenshots/02-inspection.png" alt="Écran d’import avec aperçu de la tuile avant analyse" width="100%" /></td>
      <td width="50%" align="center"><b>Tableau de bord</b><br /><img src="docs/screenshots/04-dashboard.png" alt="Répartition des inspections par classe et par jour actif" width="100%" /></td>
    </tr>
    <tr>
      <td width="50%" align="center"><b>Historique</b><br /><img src="docs/screenshots/05-history.png" alt="Historique avec recherche, filtres et export CSV" width="100%" /></td>
      <td width="50%" align="center"><b>Model Lab</b><br /><img src="docs/screenshots/06-model.png" alt="Indicateurs et performances par classe des deux modèles" width="100%" /></td>
    </tr>
  </table>

</details>

[Vidéo de démonstration](docs/TileVision_Demo.mp4) · [Toutes les captures](docs/screenshots/)

## Pourquoi utiliser ce projet ?

- **Examiner une prédiction.** Comparer les trois scores, parcourir la superposition Grad-CAM et enregistrer l’avis de l’opérateur.
- **Retrouver les inspections.** Filtrer les fiches par classe, date ou nom de fichier, puis exporter la sélection en CSV.
- **Étudier les deux modèles.** Comparer BaselineCNN et ResNet-18 sur une même photo dans le Playground et consulter leurs matrices de confusion dans le Model Lab.

### Stack technique

| Couche | Technologies |
| --- | --- |
| Interface | React 18, TypeScript, Vite, Recharts, Lucide |
| API et persistance | Python 3.12, FastAPI, Pydantic, Uvicorn, SQLite |
| Apprentissage et vision | PyTorch, Torchvision, Pillow, scikit-learn, KaggleHub |
| Exécution et validation | Docker Compose, Nginx, Pytest, Vitest, Oxlint, Playwright, GitHub Actions |

### Résultats expérimentaux

Le ResNet-18 fourni par défaut classe correctement 197 des 202 images du test historique, dont 19 des 21 cas critiques. Deux ruptures ont été classées comme normales. Les scores par classe, les images d’erreur et les conditions du test sont détaillés dans la [documentation d’évaluation](docs/EVALUATION.md).

L’[expérience à trois graines avec séparation par groupes visuels](experiments/grouped-v2/README.md) utilise un autre jeu de test de 194 images. Elle fournit un candidat calibré à lancer explicitement. Les [résultats vérifiés](experiments/grouped-v2/RESULTS.md) documentent ce protocole et ses limites.

## Pour commencer

### Prérequis

- Git pour cloner le dépôt.
- Docker avec Compose, **ou** Python 3.12 et Node.js 24 avec npm pour une exécution locale.
- Les poids et les échantillons sont fournis. L’inférence sur CPU fonctionne avec ces fichiers, sans accès à Kaggle ni téléchargement de poids ImageNet.

### Installation

Cloner le dépôt et exécuter les commandes depuis sa racine. Si vous disposez de l’archive de soutenance, ouvrez directement son dossier projet.

```bash
git clone https://github.com/essoktani-yazid/Industrial-Anomaly-Detection.git
cd Industrial-Anomaly-Detection
```

#### Avec Docker Compose

```bash
docker compose up --build -d
docker compose ps
curl --fail http://127.0.0.1:8000/health
```

Ouvrir [l’interface](http://127.0.0.1:5173). La base SQLite utilise le volume nommé `inspections`. Consulter les journaux avec `docker compose logs --follow` et arrêter les services avec `docker compose down`.

#### En local

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
npm --prefix frontend ci
python -m uvicorn backend.app:app --host 127.0.0.1 --port 8000
```

Sous PowerShell, activer l’environnement avec `.venv\Scripts\Activate.ps1`. Le fichier `backend/requirements.txt` suffit pour installer l’API seule.

Dans un autre terminal, depuis la racine du projet :

```bash
npm --prefix frontend run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

Ouvrir [l’interface](http://127.0.0.1:5173) et vérifier que [l’état de l’API](http://127.0.0.1:8000/health) indique `model_loaded: true`.

### Configuration

Les valeurs d’exemple sont dans [`.env.example`](.env.example). Pour Uvicorn, définir les variables dans l’environnement du processus avant le démarrage. Pour Vite, définir `VITE_API_URL` dans l’environnement ou dans `frontend/.env.local`.

| Variable | Valeur par défaut et rôle |
| --- | --- |
| `TILEVISION_ARTIFACT_ROOT` | Racine du dépôt. Peut désigner le dossier des artefacts du candidat groupé. |
| `MODEL_PATH` / `BASELINE_PATH` | `models/best_model.pth` / `models/baseline_model.pth` sous la racine des artefacts. La référence est facultative. |
| `METRICS_PATH` | `models/metrics.json` sous la racine des artefacts. |
| `MAPPING_PATH` | `models/class_mapping.json` sous la racine du dépôt. |
| `DATABASE_PATH` | `results/predictions.db` sous la racine des artefacts. Compose utilise `/srv/data/inspections.db`. |
| `INFERENCE_DEVICE` | `cpu`, appareil utilisé par PyTorch. |
| `CORS_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173`, origines séparées par des virgules. |
| `VITE_API_URL` | `/api`, préfixe utilisé par le client web. |

### Exemple d’utilisation

Depuis l’interface, ouvrir **Inspection**, choisir `exemple_1.jpg` et lancer l’analyse pour examiner la classe, les scores et la carte Grad-CAM. Les échantillons `exemple_2.jpg` et `exemple_3.jpg` illustrent respectivement une tuile normale et une surface irrégulière.

Pour envoyer ce premier échantillon à l’API et créer une fiche sans générer la carte :

```bash
curl --fail-with-body -F 'file=@samples/exemple_1.jpg' \
  'http://127.0.0.1:8000/predict?include_gradcam=false'
```

La réponse contient l’identifiant de l’inspection, la classe prédite et les trois scores. Consulter la [référence API](docs/API.md) ou [Swagger UI](http://127.0.0.1:8000/docs) une fois le backend démarré.

### Structure du projet

```text
.
├── backend/       # API, validation d’images, inférence et SQLite
├── frontend/      # Interface React et client HTTP
├── models/        # Poids, classes et métriques historiques
├── samples/       # Trois photographies de test
├── results/       # Partition, audit, figures et erreurs du test historique
├── experiments/   # Protocole groupé, résultats et artefacts du candidat
├── notebooks/     # Notebook d’entraînement et d’évaluation
├── scripts/       # Évaluation, vérifications navigateur et génération des supports
├── tests/         # Tests Pytest
├── docs/          # Documentation, captures et démonstration
└── compose.yaml   # Services locaux et volume de persistance
```

### Tests et vérifications

Depuis la racine, après installation des dépendances :

```bash
python -m pytest -q
npm --prefix frontend run lint
npm --prefix frontend run typecheck
npm --prefix frontend test
npm --prefix frontend run build
python -m playwright install chromium
python -m scripts.browser
python -m scripts.browser --http
docker compose config --quiet
```

Les vérifications navigateur couvrent l’inférence, la persistance SQLite temporaire, l’export CSV, les fichiers invalides, les erreurs réseau et l’affichage adaptatif. Le script utilise par défaut un client ASGI. Le mode `--http` utilise le transport HTTP et l’option `--screenshots` permet de produire des captures. Le [workflow de CI](.github/workflows/checks.yml) ajoute une vérification du proxy Vite avec Uvicorn.

## Aide et support

| Ressource | Contenu |
| --- | --- |
| [Architecture](docs/ARCHITECTURE.md) et [référence API](docs/API.md) | Composants, flux de données, routes et contrats HTTP |
| [Évaluation](docs/EVALUATION.md) et [résultats vérifiés](experiments/grouped-v2/RESULTS.md) | Jeu de données, résultats et preuves de validation |
| [Rapport scientifique](docs/TileVision_Rapport.pdf), [présentation PowerPoint](docs/TileVision_Presentation.pptx) et [vidéo](docs/TileVision_Demo.mp4) | Livrables de soutenance |

Après installation des dépendances Python et de Chromium pour Playwright, les scripts historiques suivants permettent de régénérer les supports expérimentaux à partir des artefacts fournis ; les livrables finaux de soutenance sont conservés séparément dans `docs/` :

```bash
python -m scripts.report
python -m scripts.slides
python -m scripts.demo
```

La livraison de soutenance comprend le [rapport PDF](docs/TileVision_Rapport.pdf) (12 pages), la [présentation PowerPoint](docs/TileVision_Presentation.pptx) (10 diapositives modifiables) et la [vidéo de démonstration de 2 min 33 s](docs/TileVision_Demo.mp4) avec commentaires visuels en français. Les [polices Inter](frontend/src/styles/fonts/) peuvent être installées pour éviter leur substitution dans PowerPoint. Le thème partagé est défini dans [`theme.css`](frontend/src/styles/theme.css).

## Contribuer

Pour proposer une modification, ouvrir une pull request depuis une branche dédiée et indiquer les vérifications exécutées.

## Équipe

Projet intégrateur Deep Learning et Machine Learning du master Systèmes distribués et Intelligence artificielle (SDIA).

**Imane Mekkaoui · Yazid Essoktani · Ahmed Douyry**

Encadrement académique par la Pr Asmae Ouhmida.

## Références et remerciements

- Huang, Qiu et Yuan. [Surface defect saliency of magnetic tile](https://doi.org/10.1007/s00371-018-1588-5). Merci aux [auteurs du jeu de données](https://github.com/abin24/Magnetic-tile-defect-datasets.) et au [responsable du miroir Kaggle](https://www.kaggle.com/datasets/alex000kim/magnetic-tile-surface-defects).
- He et al. CVPR 2016. [Deep Residual Learning for Image Recognition](https://arxiv.org/abs/1512.03385).
- Selvaraju et al. ICCV 2017. [Grad-CAM: Visual Explanations from Deep Networks via Gradient-Based Localization](https://arxiv.org/abs/1610.02391).
