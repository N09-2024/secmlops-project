# P3 — API FastAPI, Conteneurisation, Contrats & CD

## 1. Périmètre et architecture (`api/`)
L'API FastAPI remplace le prototype Flask (`app.py`) sur le port `8000` :
- `api/config.py` : lecture centralisée des variables d'environnement (`API_TOKEN`, `MODEL_SOURCE`, `MLFLOW_TRACKING_URI`, `LOG_PATH`, etc.) et du seuil `train.threshold` depuis `params.yaml`.
- `api/schemas.py` : génération dynamique du schéma Pydantic `PredictRequest` depuis `docs/features.json` (41 features réseau NSL-KDD typées et bornées + `request_id` optionnel, `extra="forbid"`) et `PredictResponse`.
- `api/security.py` : authentification par en-tête `X-API-Key` comparé à `API_TOKEN` via `hmac.compare_digest` (`401` si absent ou invalide).
- `api/model_loader.py` :
  - `MODEL_SOURCE=local` : vérifie obligatoirement l'empreinte SHA-256 de `models/model.joblib` contre `models/model.sha256` avant `joblib.load()`.
  - `MODEL_SOURCE=mlflow` : interroge `MlflowClient` sur `MLFLOW_TRACKING_URI`, récupère la version de l'alias `champion` de `secmlops_nids`, et charge `models:/secmlops_nids@champion`.
- `api/logger.py` : journalise chaque prédiction dans `LOG_PATH` (`logs/predictions.jsonl`) avec les clés `ts`, `request_id`, `model_version`, `features`, `prediction`, `probability`, `latency_ms`.
- `api/metrics.py` : expose les métriques Prometheus `predict_requests_total`, `predict_latency_seconds` et `prediction_class_total` sur `GET /metrics`.
- `api/main.py` : cycle de vie `lifespan`, endpoints `GET /health`, `GET /ready` (`503` si modèle absent), `GET /metrics` et `POST /predict`.

## 2. Conteneurisation et orchestration
- `Dockerfile` : construction en deux étapes sur `python:3.12-slim-trixie`, dépendances CPU d'inférence dans `requirements-api.txt`, utilisateur non-root `appuser`, port `8000` avec `python -m uvicorn api.main:app`.
- `docker-compose.yml` : service `api` tagué `secmlops-api:${IMAGE_TAG:-0.1.0}` (jamais `latest`), montage `./models:/app/models:ro` et `./logs:/app/logs`, sans token par défaut en dur.
- `Makefile` : centralise les commandes P1 (`data`, `train`, `evaluate`), P2 (`include p2.mk`), P3 (`serve`, `test`) et les stubs P4 (`drift`, `scan`).
- `.github/CODEOWNERS` : protège la propriété de chaque répertoire et fichier entre P1, P2, P3 et P4.

## 3. Tests et intégration continue (`tests/api/`, `tests/contract/`, `.github/workflows/cd.yml`)
- `tests/contract/` :
  - `test_artifacts.py` : vérifie le chargement de `model.joblib`, son SHA-256 et les 7 clés de `metrics.json` (autonome sur pipeline simulé + intégration sur modèle réel).
  - `test_api_contract.py` : vérifie `POST /predict` (`200`, `401`, `422`, `503`) en autonome et sur le vrai modèle P1 avec une vraie observation de `data/processed/test.csv`.
  - `test_log_format.py` : vérifie le format JSONL de `logs/predictions.jsonl` pour P4.
- `tests/api/test_api.py` : tests de `/health`, `/ready`, `/metrics` (succès et erreurs), rejet de hash altéré et chargement MLflow mocké (`@champion`).
- `.github/workflows/cd.yml` : exécute `make test` en Python 3.11, construit `secmlops-api:<short-sha>` et réalise un smoke test (`/health` → `200`, `/ready` sans modèle → `503`) avec nettoyage garanti du conteneur.
