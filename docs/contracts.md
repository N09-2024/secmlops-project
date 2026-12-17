# Contrats d'interface â€” SecMLOps NIDS

Ce document est la rÃ©fÃ©rence partagÃ©e entre **P1**, **P2**, **P3** et **P4**.
Toute modification d'un contrat doit Ãªtre annoncÃ©e Ã  l'Ã©quipe, faire l'objet d'une PR dÃ©diÃ©e relue par les personnes concernÃ©es, et Ãªtre accompagnÃ©e de la mise Ã  jour des tests de contrat dans `tests/contract/`.

---

## 1. Commandes communes (`Makefile`)

| Cible | RÃ´le | Responsable |
|---|---|---|
| `make data` | PrÃ©pare et valide les donnÃ©es (`data/processed/{train,test}.csv`) | P1 |
| `make train` | EntraÃ®ne et produit `models/model.joblib` et `models/model.sha256` | P1 |
| `make evaluate` | VÃ©rifie le SHA-256 et produit `models/metrics.json` | P1 |
| `make promote` | Compare le challenger au champion et met Ã  jour l'alias | P2 |
| `make rollback` | Revient Ã  la version champion prÃ©cÃ©dente promue | P2 |
| `make serve` | Lance l'API FastAPI en local (port `8000`) | P3 |
| `make test` | Lance tous les tests, y compris `tests/contract/` | P3 |
| `make drift` | Produit le rapport Evidently (`reports/drift.html` et `reports/drift.json`) | P4 |
| `make scan` | Lance les scans de sÃ©curitÃ© en local | P4 |

*(Les cibles additionnelles de P2 sont incluses via `include p2.mk` : `tune`, `verify-model`, `audit-check`, `test-p2`.)*

---

## 2. Artefacts et formats

| Ã‰lÃ©ment | Chemin & Format fixÃ© | Producteur â†’ Consommateurs |
|---|---|---|
| **ModÃ¨le** | `models/model.joblib` (pipeline scikit-learn complet) | P1 â†’ P2, P3 |
| **Empreinte** | `models/model.sha256` (une ligne : hash SHA-256 hexadÃ©cimal du modÃ¨le) | P1 â†’ P2, P3 |
| **MÃ©triques** | `models/metrics.json` avec les clÃ©s : `run_id`, `model_sha256`, `accuracy`, `precision`, `recall`, `f1`, `threshold` | P1 â†’ P2, P3 |
| **Liste des features** | `docs/features.json` (41 features NSL-KDD : `name`, `type`, `min`/`max` ou `allowed_values`) | P1 â†’ P2, P3, P4 |
| **Logs de prÃ©diction** | `logs/predictions.jsonl` (une ligne JSON par requÃªte : `ts`, `request_id`, `model_version`, `features` (objet), `prediction`, `probability`, `latency_ms`) | P3 â†’ P4 |
| **Rapport de dÃ©rive** | `reports/drift.html` et `reports/drift.json` (clÃ© `drift_detected`: boolÃ©en) | P4 |

---

## 3. Contrat de l'API (P3)

* **Authentification :** en-tÃªte `X-API-Key`, dont la valeur est comparÃ©e Ã  la variable d'environnement `API_TOKEN`.
* **Endpoints :**
  * `POST /predict`
    * **EntrÃ©e :** objet JSON contenant les 41 features dÃ©finies dans `docs/features.json` + `request_id` optionnel.
    * **Sortie :** `request_id`, `prediction` (`0` ou `1`), `label` (`"normal"` ou `"attack"`), `probability` (float), `model_version` (string), `latency_ms` (float).
  * `GET /health` : vÃ©rifie que le processus API est vivant.
  * `GET /ready` : vÃ©rifie que le modÃ¨le est chargÃ© et prÃªt Ã  servir.
  * `GET /metrics` : expose les mÃ©triques au format Prometheus.
* **Codes d'erreur HTTP :**
  * `401` : en-tÃªte `X-API-Key` absent ou invalide.
  * `422` : entrÃ©e invalide (features manquantes, type incorrect ou hors bornes).
  * `503` : modÃ¨le indisponible ou non chargÃ©.
* **MÃ©triques Prometheus obligatoires :**
  * `predict_requests_total`
  * `predict_latency_seconds`
  * `prediction_class_total`

---

## 4. Contrat MLflow (P2)

* **Nom du modÃ¨le enregistrÃ© :** `secmlops_nids`
* **ExpÃ©rience :** `secmlops`
* **Alias :**
  * `champion` : modÃ¨le validÃ© pour la production (servi par l'API lorsque `MODEL_SOURCE=mlflow` via `models:/secmlops_nids@champion`)
  * `challenger` : modÃ¨le candidat issu de l'optimisation Optuna
* **Tracking URI :** toujours lu depuis la variable d'environnement `MLFLOW_TRACKING_URI` :
  * `http://127.0.0.1:5000` en local
  * `http://mlflow:5000` dans Docker Compose

---

## 5. Variables d'environnement, services, ports et versions

* **Variables d'environnement :** `API_TOKEN`, `MLFLOW_TRACKING_URI`, `MODEL_SOURCE` (`local` ou `mlflow`), `LOG_PATH`
* **Services Docker Compose et ports :**
  * `api` : `8000`
  * `mlflow` : `5000`
  * `prometheus` : `9090`
  * `grafana` : `3000`
* **Orchestration multi-fichiers :**
  ```bash
  docker compose -f docker-compose.yml -f docker-compose.mlflow.yml -f docker-compose.monitoring.yml up
  ```
* **Image Docker API :** `secmlops-api:<tag>` (ne jamais utiliser `latest`)
* **Version Python :** `3.11` partout
