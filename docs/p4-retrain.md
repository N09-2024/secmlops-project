# Réentraînement P4

Le même programme traite les alertes du poste de démonstration et les exécutions
planifiées sur GitHub. Il utilise les fichiers étiquetés de la révision DVC
courante. Les prédictions de l’API ne sont jamais utilisées comme étiquettes.
À données et paramètres identiques, le réentraînement peut reproduire les mêmes
scores. Pour adapter le modèle, intégrer une nouvelle version étiquetée et
validée du jeu d’entraînement avec P1.

## Exécution locale

Depuis la racine, installer les dépendances du projet et récupérer
`NSL_Dataset.dvc` via DVC si le dossier NSL_Dataset manque. Le mode local
utilise SQLite dans `reports/retrain` lorsque `P4_MLFLOW_TRACKING_URI` est
absente. L’adresse MLflow habituelle de l’équipe est ignorée.

```powershell
# Entraînement ponctuel, indépendamment des alertes
.\.venv\Scripts\python.exe -m src.drift.retrain

# Ou surveillance continue, dans un seul terminal dédié
.\.venv\Scripts\python.exe -m src.drift.retrain --trigger alert --watch
```

Le [monitoring P4](p4-monitoring.md) et la génération des rapports Evidently
doivent fonctionner pour le second mode. Retirer `--watch` pour une vérification
unique. Arrêter avec Ctrl+C. Chaque minute le programme lit Prometheus local.
Seules DataDrift et PredictionDrift en état firing sont retenues. Les alertes
simultanées sont regroupées. Le fichier `episode.json` mémorise le début de
chaque alerte traitée avec succès. Un redémarrage de Prometheus peut changer
cette date. Ne lancer qu’un seul observateur par répertoire de sortie.

## Contrôles P1 et P2

1. P1 prépare et valide les données, entraîne puis vérifie le SHA-256 avant
   évaluation. Les sorties intermédiaires sont temporaires.
2. MLflow conserve le modèle, les scores de test, les paramètres et le pointeur
   DVC dans un même run de l’expérience secmlops.
3. P2 recalcule le SHA-256 du modèle MLflow puis applique les règles de
   `params.yaml` au candidat et au champion du registre choisi. Sans champion,
   les seuils minimaux de rappel et F1 sont utilisés.
4. Seul un candidat admissible reçoit l’alias `p4-challenger`. Les alias
   `champion` et `challenger` ne sont pas modifiés. Une décision défavorable
   conserve la version pour inspection et ne constitue pas une panne technique.
5. Consulter `reports/retrain/result.json` et `reports/retrain/audit.jsonl`.
   Un refus laisse l’alias P4 sur le précédent candidat admissible.

## GitHub Actions

Le workflow `retrain.yml` accepte un lancement manuel et une planification
le lundi à 03 h 17 UTC une fois présent sur la branche par défaut.
La planification nécessite la variable de dépôt `P4_RETRAIN_ENABLED=true`.
Le runner hébergé utilise un registre MLflow P4 persistant et accessible depuis
GitHub. Configurer les secrets suivants avant le premier lancement.

| Secret | Usage |
|---|---|
| P4_DVC_ACCESS_KEY_ID et P4_DVC_SECRET_ACCESS_KEY | Accès en lecture au stockage DVC avec une clé renouvelée |
| P4_MLFLOW_TRACKING_URI | Adresse HTTPS du serveur MLflow dédié à P4 |
| P4_MLFLOW_TRACKING_TOKEN | Jeton du serveur si authentification par jeton |

Le serveur doit permettre le transfert des artefacts via MLflow. Le runner
publie le résultat et l’audit en artefacts GitHub. Les alertes du poste local
déclenchent le programme local, sans appel GitHub. Le modèle servi par P3
reste inchangé. La promotion relève du processus de revue de P2.
