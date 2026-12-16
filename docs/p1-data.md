# P1 — Données, entraînement et évaluation

## 1. Dataset et cible
- **Source** : NSL-KDD (`NSL_Dataset/Train.txt` : 125 973 lignes ; `NSL_Dataset/Test.txt` : 22 544 lignes ; 43 colonnes brutes sans en-tête, 0 valeur manquante).
- **Cible binaire** : `0 = normal`, `1 = attack` (toute attaque hors `normal`).
- **Suppression des fuites de cible** : les colonnes `attack` (étiquette textuelle d'origine) et `last_flag` (score de difficulté NSL-KDD) sont exclues des features d'entrée. Les **41 features réseau brutes** sont spécifiées dans `docs/features.json`.

## 2. Journal des livrables (au fil de l'eau)
- **J1** : inspiré du lab données & pipeline sklearn, ajouté : audit du dépôt, déplacement du notebook dans `notebooks/`, spécification des 41 features (`docs/features.json`), schéma Pandera (`src/data/schema.py`), générateur de données simulées (`src/data/prepare.py`), pipeline sklearn stub (`src/train.py`), évaluation avec vérification SHA-256 (`src/evaluate.py`), et tests unitaires (`tests/data/`).
