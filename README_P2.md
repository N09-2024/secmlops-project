# Partie P2 — Expérimentation et cycle de vie du modèle

## Lancer (depuis la racine du dépôt, Python 3.11/3.12)
    pip install -r requirements.txt
    docker compose -f docker-compose.mlflow.yml up -d
    export MLFLOW_TRACKING_URI=http://127.0.0.1:5000
    make -f p2.mk tune          # Optuna multi-modèles -> challenger (python -m src.tuning.optimize)
    make -f p2.mk promote       # challenger -> champion si OK (code 0 promu, 1 refusé, 2 erreur)
    make -f p2.mk rollback      # champion précédent
    make -f p2.mk verify-model  # contrôle du hash du champion
    make -f p2.mk audit-check   # contrôle de la chaîne du journal
    make -f p2.mk test-p2

## Fichiers
| Fichier | Rôle |
| --- | --- |
| src/tuning/optimize.py | Étude Optuna multi-modèles (`random_forest`, `hist_gradient_boosting`, `logistic_regression`, `xgboost`), suivi MLflow, enregistrement du challenger + hash |
| src/tuning/data.py | `load_train_val()` (jamais le test) et `load_test()` ; lit `data/processed/{train,test}.csv` (colonne `target`) générés par P1 |
| src/registry/promote.py | Contrôle du hash, règle recall + F1, alias champion, audit |
| src/registry/rollback.py | Retour à une version déjà promue, contrôle du hash, audit |
| src/registry/verify_model.py | Contrôle d'intégrité (utilisable seul, appelable par security.yml) |
| src/registry/audit.py | Journal JSONL chaîné par hash |
| params.yaml | Sections `tuning` et `promotion` fusionnées avec P1 |
| p2.mk, docker-compose.mlflow.yml | Cibles make et service MLflow (testé avec persistance de volume) |

## À brancher avec les autres
- **P1** : déjà intégré via `data/processed/{train,test}.csv` (`target`) et `params.yaml` (`data`, `train.threshold`).
- **P3** : `include p2.mk` dans le Makefile ; l'API charge `models:/secmlops_nids@champion`.
- **P4** : appeler `make verify-model` dans security.yml ; dans retrain.yml, `make tune && make promote` (le code 1 de `promote` est un refus normal, pas une panne).

## Limites connues (à écrire dans le rapport)
- Les métriques de test du champion datent de son propre jeu de test : si les données changent (réentraînement après dérive), la comparaison n'est pas strictement à jeu égal.
- Le journal d'audit détecte une modification, il ne l'empêche pas ; il est local au dépôt de travail.
- Le serveur MLflow n'a pas d'authentification : il est lié à 127.0.0.1.
- CML (commentaire automatique de PR) est optionnel et non activé.
