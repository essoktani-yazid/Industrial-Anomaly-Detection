# Architecture du système — TileVision AI

TileVision AI associe une interface React, un serveur FastAPI qui exécute les modèles PyTorch et une base SQLite locale. Les scripts d’entraînement et d’évaluation produisent les artefacts lus par le serveur au démarrage.

## 1. Vue d’ensemble

```mermaid
flowchart LR
    UI["React et TypeScript"] -->|"/api"| Proxy["Proxy Vite ou Nginx"]
    Proxy -->|"HTTP"| API["FastAPI"]
    API -->|"Image validée"| Model["Prétraitement et modèles PyTorch"]
    Model -->|"Scores et Grad-CAM"| API
    API <-->|"Inspections et avis"| DB[("SQLite")]
    Artifacts["Poids, classes et métriques"] -->|"Chargement au démarrage"| API
```

## 2. Composants principaux

| Composant | Responsabilité |
| --- | --- |
| [Interface React](../frontend/src/main.tsx) | Navigation par fragments, import et aperçu, résultat, suivi des inspections, laboratoire des modèles. |
| [Client HTTP](../frontend/src/services/api.ts) | Appelle les routes via le préfixe `/api` par défaut et transmet les fichiers en multipart. |
| [Application FastAPI](../backend/app.py) | Initialise les modèles et la base, contrôle les erreurs de requête et sert la documentation Swagger hors ligne. |
| [Service d’inférence](../backend/services/inference.py) | Valide l’image, prépare le tenseur partagé, calcule les scores et produit la superposition Grad-CAM à la demande. |
| [Persistance SQLite](../backend/database.py) | Conserve les résultats, fournit les filtres et les statistiques, enregistre les avis et produit l’export CSV. |

## 3. Flux d’une inspection

1. L’opérateur sélectionne une image. React l’envoie à `POST /predict` dans le champ multipart `file`.
2. Le service valide le format et la taille, convertit l’image en RGB, la redimensionne en 224 × 224 et applique la normalisation ImageNet. Le prétraitement d’évaluation est [partagé avec l’entraînement](../backend/preprocessing.py).
3. ResNet-18 calcule les scores. Lorsque `include_gradcam` est vrai, le service génère aussi une superposition pour la classe prédite.
4. L’API enregistre la prédiction et son aperçu PNG dans une transaction. Elle renvoie l’identifiant, les scores, les durées et la superposition éventuelle. React affiche la fiche.
5. L’opérateur peut enregistrer son avis via `PUT /history/{pk}/feedback`. Le résultat du modèle reste disponible pour consultation.

Le Playground envoie la même image à `POST /compare`. Les deux réseaux utilisent le même tenseur et renvoient leurs scores. La requête ne crée pas de fiche. La comparaison exige que les deux modèles soient chargés.

## 4. Stockage et artefacts

- **`predictions`** conserve l’heure, le nom de fichier, la classe, la confiance, le classement, les durées et les champs d’avis.
- **`analysis`** associe à la fiche le message, l’architecture et un aperçu PNG de 1 600 pixels au maximum par côté. La superposition est facultative. Les fiches créées avant l’ajout de cette table restent consultables.
- L’application vérifie la cohérence des métadonnées des poids avec `metrics.json`. Le dossier `models/` contient les poids historiques. Le protocole groupé possède [son propre dossier d’artefacts et sa commande de lancement](../experiments/grouped-v2/README.md#lancer-le-candidat-sans-modifier-la-livraison-historique). Pour ce candidat, le serveur contrôle aussi l’empreinte des poids et applique la température ajustée sur validation.

## 5. Déploiement

En développement, [Vite](../frontend/vite.config.ts) retire le préfixe `/api` puis transmet les requêtes à Uvicorn sur le port 8000. Avec [Docker Compose](../compose.yaml), [Nginx](../frontend/nginx.conf) sert le frontend compilé et joue le même rôle de proxy. Les ports hôte 5173 et 8000 sont liés à `127.0.0.1`. La base SQLite persiste dans le volume nommé `inspections`.

L’API est conçue pour un poste local de confiance. Elle n’implémente pas de comptes ni de contrôle d’accès. CORS autorise les origines définies par `CORS_ORIGINS`.

Le [workflow de vérification](../.github/workflows/checks.yml) exécute les tests Python et frontend, compile React et couvre le parcours navigateur ainsi que le proxy Vite.

[Retour au README](../README.md) · [Référence API](API.md)
