# SecMLOps — Network Intrusion Detection System (NIDS)

Pipeline **MLOps sécurisé** pour la détection d'intrusions réseau (**NSL-KDD**, classification binaire `0 = normal`, `1 = attack`), construit à partir du dépôt d'origine [vicky60629/Network-Intrusion-Detection-System](https://github.com/vicky60629/Network-Intrusion-Detection-System).

---

## État d'avancement du projet

| Rôle | Périmètre | Statut |
|---|---|---|
| **P1** | Audit des données, validation Pandera, pipeline scikit-learn, évaluation SHA-256, DVC & CI | ✅ Intégré (`develop`) |
| **P2** | Optimisation multi-modèles Optuna, registre MLflow, promotion, intégrité, rollback & audit | ✅ Intégré (`feat/p2-registry`) |
| **P3** | API FastAPI de prédiction (remplacement de l'ancien `app.py`), conteneurisation & Makefile global | ⏳ En attente d'intégration |
| **P4** | Monitoring de dérive (Evidently), sécurité supply-chain & automatisation CI/CD | ⏳ En attente d'intégration |

---

## Architecture réalisée (P1 + P2)

```text
NSL_Dataset/ (ou USE_SIMULATED=true)
   │
   ▼  [P1] python -m src.data.prepare  (validation Pandera + docs/features.json)
data/processed/{train,test}.csv
   │
   ├──► [P1] python -m src.train     ──► models/model.joblib + models/model.sha256
   │         python -m src.evaluate  ──► vérifie SHA-256 ──► models/metrics.json
   │
   └──► [P2] python -m src.tuning.optimize
                ├─ Optuna compare 4 familles (random_forest, hist_gradient_boosting,
                │  logistic_regression, xgboost) sur validation stratifiée
                ├─ Enregistre les essais + modèle final dans MLflow (secmlops_nids@challenger)
                └─ Calcule et stocke le tag model_sha256 + journal d'audit
                   │
                   ▼  [P2] python -m src.registry.promote
                      ├─ 1) Vérifie l'intégrité SHA-256 (refus immédiat si altéré)
                      ├─ 2) Applique la règle recall + tolérance F1 (params.yaml)
                      └─ 3) Assigne l'alias @champion + journalise dans audit_log.jsonl
```

---

## Détail des livrables intégrés

### Partie P1 — Données, Entraînement, Évaluation & CI
- **Assainissement et schéma ([docs/features.json](docs/features.json), [src/data/schema.py](src/data/schema.py), [src/data/prepare.py](src/data/prepare.py)) :**
  - Tâche normalisée en classification binaire (`target` : `0 = normal`, `1 = attack`), suppression des colonnes à fuite de cible (`attack`, `last_flag`).
  - Validation stricte Pandera des **41 features réseau** (types, bornes min/max, valeurs catégorielles autorisées).
  - Mode simulé (`USE_SIMULATED=true`) permettant d'exécuter les tests et la CI sans le dataset brut `NSL_Dataset/`.
- **Entraînement et intégrité ([src/train.py](src/train.py), [src/evaluate.py](src/evaluate.py)) :**
  - Pipeline scikit-learn autonome (`SimpleImputer` + `StandardScaler` sur les numériques, `SimpleImputer` + `OneHotEncoder(handle_unknown="ignore", sparse_output=False)` sur les catégorielles) avec graine fixe (`seed=42`).
  - Sauvegarde de `models/model.joblib` et de son empreinte `models/model.sha256`.
  - Vérification obligatoire du hash SHA-256 avant évaluation et génération de `models/metrics.json`.
- **Orchestration & CI ([dvc.yaml](dvc.yaml), [.github/workflows/ml.yml](.github/workflows/ml.yml), [tests/data/](tests/data/)) :**
  - Pipeline DVC en 3 étapes (`data` $\rightarrow$ `train` $\rightarrow$ `evaluate`).
  - 8 tests automatisés (contrat `features.json`, rejet des valeurs invalides/nulles, déterminisme par seed, rejet d'un hash corrompu, interrupteur MLflow).
  - Workflow GitHub Actions exécuté en Python 3.11 sur données simulées.
- **Scores de référence P1 (NSL-KDD réel `Test.txt`, `RandomForestClassifier`, `seed=42`, `threshold=0.5`) :**
  - Accuracy : `0.7773` · Precision : `0.9687` · Recall : `0.6292` · F1-score : `0.7629`

### Partie P2 — Optimisation Optuna, Registre MLflow & Gouvernance
- **Tuning multi-modèles ([src/tuning/data.py](src/tuning/data.py), [src/tuning/optimize.py](src/tuning/optimize.py)) :**
  - Lit `data/processed/{train,test}.csv` (colonne `target`) sans jamais exposer `test.csv` pendant l'optimisation (validation stratifiée depuis `train.csv`).
  - Compare avec Optuna (trials et durée bornés dans [params.yaml](params.yaml)) : `random_forest`, `hist_gradient_boosting`, `logistic_regression` et `xgboost`.
  - Maximise le `recall` tout en imposant un plancher `f1_floor`, puis enregistre le meilleur modèle comme `secmlops_nids@challenger` avec son tag `model_sha256`.
- **Promotion, vérification, rollback & audit ([src/registry/](src/registry/)) :**
  - [promote.py](src/registry/promote.py) : contrôle d'intégrité SHA-256 avant toute décision, puis promotion en `@champion` uniquement si les seuils ou l'amélioration du `recall` (avec tolérance `f1_tolerance`) sont respectés (`0 = promu`, `1 = refusé`, `2 = erreur`).
  - [verify_model.py](src/registry/verify_model.py) : recalcule l'empreinte SHA-256 du modèle servi et la compare au registre.
  - [rollback.py](src/registry/rollback.py) : permet de revenir uniquement vers une version déjà promue et intègre.
  - [audit.py](src/registry/audit.py) : journal JSONL chaîné par hash (`reports/audit_log.jsonl`) détectant toute falsification d'historique.
- **Infra, Make & Tests ([docker-compose.mlflow.yml](docker-compose.mlflow.yml), [p2.mk](p2.mk), [tests/registry/](tests/registry/)) :**
  - Serveur MLflow 3.18.2 conteneurisé, lié à `127.0.0.1:5000` avec volume persistant `mlflow_data`. Avant de réutiliser une base 2.x, consulter les [précautions de migration](docs/p4-remediation.md).
  - 7 tests automatisés (règles de promotion, chaîne d'audit, rejet d'un modèle modifié d'un bit, rollback).

---

## Structure du dépôt

```text
├── .github/workflows/ml.yml      # CI GitHub Actions (Python 3.11)
├── docs/features.json            # Contrat des 41 features NSL-KDD
├── notebooks/                    # Notebook exploratoire d'origine
├── src/
│   ├── data/                     # [P1] Préparation & schéma Pandera
│   ├── train.py                  # [P1] Entraînement & empreinte SHA-256
│   ├── evaluate.py               # [P1] Évaluation & vérification SHA-256
│   ├── tuning/                   # [P2] Chargement splits & Optuna multi-modèles
│   └── registry/                 # [P2] Promotion, verify_model, rollback, audit
├── tests/
│   ├── data/                     # [P1] 8 tests données & pipeline
│   └── registry/                 # [P2] 7 tests registre & sécurité
├── params.yaml                   # Configuration centralisée (data, train, tuning, promotion)
├── dvc.yaml                      # Pipeline DVC (data -> train -> evaluate)
├── docker-compose.mlflow.yml     # Serveur MLflow local avec persistance
├── p2.mk                         # Cibles Make pour P2 (tune, promote, rollback, verify-model)
├── requirements.txt              # Dépendances Python communes
└── app.py                        # Prototype Flask d'origine (à remplacer par l'API P3)
```

---

## Installation et utilisation

### 1. Environnement Python (3.11 / 3.12)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. Lancer tous les tests (P1 + P2)

```powershell
python -m pytest tests/data tests/registry -v -p no:warnings
```

### 3. Exécuter le pipeline P1 (données + modèle de référence)

- **Avec le dataset réel** (`NSL_Dataset/Train.txt` et `NSL_Dataset/Test.txt` présents) :
```powershell
python -m src.data.prepare
python -m src.train
python -m src.evaluate
```

- **Sans dataset brut (mode simulé)** :
```powershell
$env:USE_SIMULATED = "true"
python -m src.data.prepare
python -m src.train
python -m src.evaluate
```

### 4. Exécuter le cycle P2 (Optuna + Registre MLflow)

- **Option A — Tracking local SQLite :**
```powershell
$env:MLFLOW_TRACKING_URI = "sqlite:///mlflow.db"
$env:MLFLOW_ARTIFACT_ROOT = "$PWD\mlflow_artifacts"
python -m src.tuning.optimize --n-trials 10
python -m src.registry.promote
python -m src.registry.verify_model
python -m src.registry.audit
```

- **Option B — Serveur MLflow Docker :**
```powershell
docker compose -f docker-compose.mlflow.yml up -d
$env:MLFLOW_TRACKING_URI = "http://127.0.0.1:5000"
Remove-Item Env:MLFLOW_ARTIFACT_ROOT -ErrorAction SilentlyContinue
python -m src.tuning.optimize --n-trials 10
python -m src.registry.promote
python -m src.registry.verify_model
```
Interface web MLflow disponible sur `http://127.0.0.1:5000`.

---

## Licence

Projet sous licence MIT (voir [LICENSE](LICENSE)), basé sur le dépôt initial [Network-Intrusion-Detection-System](https://github.com/vicky60629/Network-Intrusion-Detection-System).
