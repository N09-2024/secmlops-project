# SecMLOps · Modèle de menaces

**Périmètre** — De la collecte NSL-KDD à la décision de réentraînement. Les actifs à protéger sont les données étiquetées, les clés, les modèles, les journaux et la disponibilité du service. Les frontières de confiance séparent le stockage DVC, les runners GitHub, MLflow, les clients de FastAPI et le réseau de supervision.

| Menace et impact | Contrôle et responsable | Preuve vérifiable | Risque restant |
|---|---|---|---|
| Données empoisonnées → décisions biaisées | P1 versionne avec DVC et valide schéma, domaines et cible avec Pandera | [Tests de données](../tests/data/test_robustness.py) et [schéma](../src/data/schema.py) | Un exemple mal étiqueté mais conforme peut passer. Revoir la provenance avant ingestion. |
| Modèle substitué → prédictions compromises | P1/P3 vérifient le SHA-256 local. P2 vérifie la version enregistrée avant promotion. | [Test de hash local](../tests/api/test_api.py), [test de modèle altéré](../tests/registry/test_registry.py) | Le hash ne protège pas si sa référence est modifiée aussi. Restreindre les écritures au registre. |
| Promotion abusive → baisse du rappel | P2 conditionne la promotion au rappel et au F1. P4 limite son écriture à un candidat distinct. | [Décision P2](../src/registry/promote.py), [test d’isolation](../tests/monitoring/test_retrain.py) | La pertinence du jeu de test doit être revue après dérive. |
| Appels non autorisés ou entrées invalides → abus de l’API | P3 vérifie la clé et les 41 champs avant prédiction. | [Contrats 401 et 422](../tests/contract/test_api_contract.py) | Limitation du débit non constatée dans l’API. Tester une protection en amont. |
| Secret divulgué → accès au stockage | P4 lance Gitleaks avec masquage. Secrets injectés à l’exécution. | [Workflow](../.github/workflows/security.yml), [registre des constats](p4-vulnerabilities.md) | Un scan Git ne couvre pas les conversations. Révoquer toute clé divulguée. |
| Code, dépendance ou image vulnérable → service compromis | P4 impose Bandit, pip-audit et Trivy. P3 exécute le service sans privilèges root. | [Scanners](../monitoring/scan.py), [Dockerfile](../Dockerfile) | Les constats ouverts nécessitent correction. Rendre les jobs obligatoires avant fusion. |
| Dérive ou évasion progressive → attaques manquées | P4 compare les entrées et prédictions, surveille la fraîcheur du rapport et filtre les alertes répétées. | [Tests Evidently](../tests/monitoring/test_drift.py), [règles testées](../monitoring/prometheus/test-alerts.yml) | Une évasion ponctuelle peut rester invisible. Contrôler les faux négatifs avec des données étiquetées. |
| Exposition des journaux → divulgation de caractéristiques réseau | P4 expose des métriques agrégées. Grafana et Prometheus sont liés à la boucle locale. | [Compose P4](../docker-compose.monitoring.yml), [exporteur](../monitoring/drift_exporter.py) | Les fichiers JSONL restent sensibles. Définir droits et durée de conservation. |

**En cas d’incident** — Suspendre la promotion, conserver les preuves expurgées, prévenir le responsable du composant, corriger puis rejouer le contrôle. P4 consigne la décision et la preuve de clôture.
