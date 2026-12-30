# Référence API — TileVision AI

- **URL de base en local** `http://127.0.0.1:8000`
- **Accès via l’interface** `http://127.0.0.1:5173/api`, via Vite ou Nginx
- **Documentation interactive** [Swagger UI](http://127.0.0.1:8000/docs) · [OpenAPI](http://127.0.0.1:8000/openapi.json)

## Authentification

L’API locale ne demande ni compte ni jeton. Les images, les fiches et les avis sont accessibles à tout client qui peut joindre le service.

## Endpoints

| Méthode | Chemin | Réponse |
| --- | --- | --- |
| GET | `/` | Nom de l’application et chemin de Swagger UI. |
| GET | `/health` | `status`, `model_loaded`, `architecture`, `device`, `classes_count` et `error`. Peut répondre 200 avec `status: "degraded"`. |
| GET | `/model-info` | Classes, prétraitement, métriques, limites et disponibilité de la comparaison. |
| POST | `/predict` | Crée une fiche d’inspection et retourne la prédiction. |
| POST | `/compare` | Retourne les résultats des deux modèles sans créer de fiche. |
| GET | `/history` | `total` et `items`, triés par identifiant décroissant. |
| GET | `/history/{pk}` | Détail d’une inspection à partir de son identifiant entier. |
| PUT | `/history/{pk}/feedback` | Enregistre l’avis et retourne le résumé mis à jour. |
| GET | `/stats` | `total`, `counts` par classe, `average_ms` et `timeline` par jour actif. |
| GET | `/export.csv` | Télécharge les fiches filtrées ou une fiche indiquée par `id`. |
| GET | `/assets/{name}` | Sert `exemple_1.jpg`, `exemple_2.jpg`, `exemple_3.jpg`, `example_cam.png`, `confusion_matrix.png` ou `training_curves.png`. |

### Envoyer une image

`POST /predict` et `POST /compare` attendent un champ obligatoire `file` en `multipart/form-data`. Le fichier doit être une image fixe JPEG, PNG, WebP, BMP ou TIFF, avec une extension cohérente avec le contenu. Les limites sont de 10 Mio, 12 millions de pixels et 8 192 pixels par côté.

```bash
curl --fail-with-body -F 'file=@samples/exemple_1.jpg' \
  'http://127.0.0.1:8000/predict?include_gradcam=false'
```

`include_gradcam` est un booléen en paramètre de requête, activé par défaut pour `/predict`. La réponse HTTP 200 comprend notamment `id`, `created_at`, `predicted_class`, `predicted_label`, `confidence` (de 0 à 1), `confidence_percent`, `top_3`, `probabilities`, les durées en millisecondes, `image_info` et `gradcam_base64` (PNG en base64 ou `null`).

Pour `/compare`, la réponse contient une entrée par architecture (`resnet18_improved` et `baseline_cnn`) avec `predicted_class`, `confidence`, `top_3` et `inference_time_ms`.

### Consulter et exporter les fiches

| Paramètre | Routes | Valeurs |
| --- | --- | --- |
| `q` | Historique et export | Recherche d’une partie du nom de fichier, sans distinction de casse, 150 caractères au maximum. |
| `label` | Historique et export | `etat_normal`, `defaut_superficiel` ou `defaut_critique`. |
| `start`, `end` | Historique et export | Dates inclusives au format `AAAA-MM-JJ`. |
| `limit`, `offset` | Historique | `limit` de 1 à 100 (25 par défaut), `offset` positif ou nul (0 par défaut). |
| `id` | Export | Identifiant entier qui sélectionne une fiche à la place des filtres de recherche. |

```bash
curl --fail 'http://127.0.0.1:8000/history?label=defaut_critique&limit=10'
```

Le détail ajoute au résumé le top 3, les images en base64 lorsqu’elles sont disponibles, le message et l’architecture. L’export `tilevision.csv` contient les champs du résumé et le classement dans `top3_json`.

### Enregistrer un avis

Envoyer un objet JSON à `PUT /history/{pk}/feedback` avec `status` égal à `correct` ou `incorrect`. Pour `incorrect`, `true_class` doit indiquer une classe différente de la prédiction. Pour `correct`, le serveur enregistre la classe prédite comme classe confirmée. Le commentaire est facultatif et limité à 500 caractères.

```json
{
  "status": "incorrect",
  "true_class": "defaut_superficiel",
  "comment": "Irrégularité de surface observée."
}
```

## Codes de statut et erreurs

| Code | Cas |
| --- | --- |
| `200` | Succès, y compris après création ou mise à jour d’une fiche. |
| `400` | Fichier vide, corrompu, animé ou trop volumineux. |
| `404` | Inspection ou nom d’illustration inconnu. |
| `415` | Format, extension ou type MIME incompatible. |
| `422` | Champ absent ou invalide, période inversée ou correction incohérente. |
| `500` | Modèle principal indisponible sur une route qui en dépend, ou erreur interne. |
| `503` | Modèle principal disponible et modèle de référence manquant pour `/compare`. |

Les erreurs de l’application contiennent un champ JSON `detail`. Les contrats complets sont définis dans les [schémas Pydantic](../backend/schemas.py) et les [routes FastAPI](../backend/api/routes.py).

[Retour au README](../README.md) · [Architecture](ARCHITECTURE.md)
