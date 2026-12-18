# Monitoring local P4

Prérequis : Docker Desktop avec les conteneurs Linux et une API P3 accessible
sur le port 8000 de la machine. Le projet Compose P4 peut démarrer sans l’API.
Dans ce cas, la collecte reste hors ligne.

## Démarrage depuis la racine

```powershell
docker compose -f docker-compose.monitoring.yml up -d
docker compose -f docker-compose.monitoring.yml ps
docker compose -f docker-compose.monitoring.yml exec -T prometheus promtool check config /etc/prometheus/prometheus.yml
```

1. Ouvrir [les cibles Prometheus](http://127.0.0.1:9090/targets). La cible
   `nids` doit passer à UP après le démarrage de P3. Docker Desktop utilise
   `host.docker.internal:8000` pour joindre la machine.
2. Vérifier [la disponibilité du modèle](http://127.0.0.1:8000/ready).
   Le succès de la collecte ne garantit pas que le modèle est chargé.
3. Ouvrir [Grafana](http://127.0.0.1:3000/) en lecture seule, sans connexion.
   Toute personne ayant accès à ces ports locaux peut consulter les métriques.
   Garder cette configuration sur le poste de développement.
4. Suivre le [guide du simulateur](p4-security-traffic.md) pour envoyer des
   observations à une instance de test. Observer les courbes pendant une minute.

Les compteurs et les proportions concernent le processus API courant. Le taux
d’erreurs inclut les réponses 4xx et 5xx de POST /predict. La part d’attaques
porte sur les prédictions réussies, sans mesurer leur exactitude. Le débit et
la latence utilisent une fenêtre glissante de 60 secondes. Le p95 est estimé
à partir de l’histogramme. Sans observations, la latence peut rester vide.

## Alertes de dérive

Le service interne `drift-exporter` lit `reports/drift.json` à chaque collecte.
Prometheus évalue les règles toutes les 5 secondes. Consulter
[les alertes](http://127.0.0.1:9090/alerts) et les trois panneaux en bas du
[dashboard](http://127.0.0.1:3000/d/secmlops-nids).

| Alerte | Condition persistante | Délai |
|---|---|---|
| DataDrift | Dérive globale des entrées | 15 s |
| PredictionDrift | Dérive des classes prédites | 15 s |
| DriftReportUnavailable | Exporteur indisponible ou rapport absent, invalide ou âgé de plus d’une heure | 30 s |

Les délais confirment la persistance du même signal, sans exiger plusieurs
analyses indépendantes. Un nouveau rapport stable résout l'alerte. En cas de
rapport périmé, les alertes de dérive sont suspendues et les panneaux indiquent
l'indisponibilité. La date évaluée est celle de génération du rapport.
Ces alertes restent locales, sans notification externe ni réentraînement.

Pour actualiser le rapport automatiquement, préparer le modèle, la référence et
les journaux comme dans le [guide Evidently](p4-drift.md). Depuis la racine,
laisser cette commande tourner dans un terminal distinct et l'arrêter avec Ctrl+C.

```powershell
.\.venv\drift\Scripts\python.exe -m src.drift.monitor_drift --watch
```

Le processus vérifie chaque minute si le fichier journal a changé depuis la
dernière analyse réussie et ignore les fichiers non modifiés depuis une heure.
Il utilise les mêmes paramètres que l'analyse ponctuelle. Docker Compose seul
surveille le dernier rapport disponible.

Pour rejouer les scénarios de test sans modifier les rapports, utiliser

```powershell
docker run --rm -v "${PWD}/monitoring/prometheus:/rules:ro" -w /rules --entrypoint /bin/promtool prom/prometheus:v3.5.0 test rules test-alerts.yml
```

## Arrêt du monitoring seul

```powershell
docker compose -f docker-compose.monitoring.yml down
```

Les volumes persistent. La commande ne gère ni l’API ni MLflow.
