# P1 — Données, entraînement et évaluation

## 1. Dataset et cible
- **Source** : NSL-KDD (`NSL_Dataset/Train.txt` : 125 973 lignes ; `NSL_Dataset/Test.txt` : 22 544 lignes ; 43 colonnes brutes sans en-tête, 0 valeur manquante).
- **Cible binaire** : `0 = normal`, `1 = attack` (toute attaque hors `normal`).
- **Suppression des fuites de cible** : les colonnes `attack` (étiquette textuelle d'origine) et `last_flag` (score de difficulté NSL-KDD) sont exclues des features d'entrée. Les **41 features réseau brutes** sont spécifiées dans `docs/features.json`.

## 2. Baseline J2 sur NSL-KDD réel
- Modèle : `RandomForestClassifier` (`n_estimators=100`, `max_depth=16`, `class_weight=balanced`, `seed=42`, `threshold=0.5`).
- Métriques sur `Test.txt` (22 544 échantillons) : `accuracy=0.7773`, `precision=0.9687`, `recall=0.6292`, `f1=0.7629`.
- Note : le seuil (`threshold`) et `model_type` (`hist_gradient_boosting` disponible) sont configurables dans `params.yaml` pour augmenter le recall en J3.

## 3. Journal des livrables (au fil de l'eau)
- **J1** : inspiré du lab données & pipeline sklearn, ajouté : audit du dépôt, déplacement du notebook dans `notebooks/`, spécification des 41 features (`docs/features.json`), schéma Pandera (`src/data/schema.py`), générateur de données simulées (`src/data/prepare.py`), pipeline sklearn stub (`src/train.py`), évaluation avec vérification SHA-256 (`src/evaluate.py`), et tests unitaires (`tests/data/`).
- **J2** : inspiré du lab DVC & pipeline sklearn, ajouté : chargement réel de `NSL_Dataset/Train.txt` et `Test.txt` avec bascule `USE_SIMULATED`, entraînement du vrai modèle RandomForest, et pipeline DVC `dvc.yaml` (`data` → `train` → `evaluate`).
- **J3** : inspiré du lab MLflow & tests de contrat, ajouté : logging MLflow optionnel derrière `train.mlflow_logging` (`MLFLOW_TRACKING_URI` via env), tests de déterminisme par seed, de refus de données invalides (nulles/colonnes manquantes) et de rejet de hash SHA-256 corrompu.
- **J4** : inspiré du lab CI/CD GitHub Actions, ajouté : workflow `.github/workflows/ml.yml` (Python 3.11, `compileall`, `pytest tests/data`, exécution du pipeline sur `USE_SIMULATED=true`, upload de `models/metrics.json` en artefact). Gel des fonctionnalités P1.
