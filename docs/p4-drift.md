# Détection de dérive avec Evidently

Depuis la racine, utiliser un environnement Python dédié avec les dépendances
du dépôt et celles de P4. Sur un nouveau poste Windows, exécuter une fois

```powershell
python -m venv .venv/drift
.\.venv\drift\Scripts\python.exe -m pip install -r requirements.txt -r src/drift/requirements.txt
```

## Analyser le trafic de P3

Avec le modèle P1 et son empreinte dans `models/`, les données de référence
dans `data/processed/train.csv` et le journal dans `logs/predictions.jsonl`, lancer

```powershell
.\.venv\drift\Scripts\python.exe -m src.drift.monitor_drift
.\.venv\drift\Scripts\python.exe -m pytest tests/monitoring/test_drift.py -q
```

Le script utilise la configuration de P3. Conserver le même modèle, seuil de
classification et prétraitement que lors de la journalisation. Les événements
d'autres versions sont exclus. La fenêtre prend les 1 000 dernières observations
compatibles dans l’ordre du fichier. Ajuster avec `--window` (minimum 50).
Changer les chemins avec `--logs`, `--reference` et `--output`.

## Rejouer la démonstration locale

Cette commande utilise les artefacts temporaires du diagnostic initial.

```powershell
& {
    $oldModel = $env:MODEL_PATH
    $oldSha = $env:SHA256_PATH
    try {
        $env:MODEL_PATH = ".venv/baseline/models/model.joblib"
        $env:SHA256_PATH = ".venv/baseline/models/model.sha256"
        .\.venv\drift\Scripts\python.exe -m src.drift.monitor_drift --reference .venv/baseline/data/processed/train.csv --logs .venv/p4-local.jsonl
    } finally {
        $env:MODEL_PATH = $oldModel
        $env:SHA256_PATH = $oldSha
    }
}
```

## Interprétation

Evidently calcule la distance de Jensen-Shannon pour chaque variable puis
pour les classes prédites. Le seuil initial de 0,10 est une distance, pas une
probabilité. Le signal global des entrées demande au moins 50 % des variables
en dérive. Une variable isolée reste visible dans `drifted_features`.
Le signal des prédictions compare les classes journalisées aux classes calculées
par le même modèle sur la référence. Il ne mesure pas la précision du modèle.

Le fichier `reports/drift.html` contient les distributions. Dans
`reports/drift.json`, `drift_detected` vaut vrai si `data_drift` ou
`prediction_drift` vaut vrai. Vérifier le succès de la commande et la date
du rapport avant de le consommer. Les rapports locaux sont ignorés par Git.
Calibrer les seuils sur plusieurs fenêtres de trafic stable avant automatisation.
