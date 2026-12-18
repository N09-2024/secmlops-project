# Vérification des corrections de sécurité de P4

Le [registre initial](p4-vulnerabilities.md) décrit le commit `721e17f`.
Les contrôles ci-dessous sont locaux. Les seuils et les conditions d’échec
de la CI restent inchangés. Les anciens rapports JSON ont été conservés sur
le poste de validation sous `reports/before-721e17f/`.

| Contrôle | Avant | Après | Décision locale |
|---|---|---|---|
| Gitleaks | Aucun secret détecté | Aucun secret détecté sur les changements analysés | Conforme sur ce périmètre |
| Bandit | 1 alerte moyenne | 0 alerte moyenne ou élevée | Conforme |
| pip-audit | 48 avis distincts sur 7 paquets | 4 avis sur orjson | Bloquant |
| Trivy, image API | 7 critiques et 84 élevées | 0 critique et 49 élevées | Bloquant |

Les quatre avis PYSEC-2026-4403 à PYSEC-2026-4406 affectent orjson 3.13.0,
dépendance transitive de DVC. Le scanner ne propose pas de version corrigée.
Les 49 occurrences élevées concernent les paquets Debian. Aucun correctif
n’est indiqué dans le rapport Trivy de l’image `cfd7e8bd60a1`. La partie
Python de cette image ne présente plus d’occurrence HIGH ou CRITICAL.
Réexaminer les nouveaux avis, mettre à jour les paquets dès disponibilité
des correctifs et reconstruire avec une base actualisée avant livraison.

Dans un conteneur de test sans réseau, le modèle local était prêt, les routes
de santé et de prédiction authentifiée ont répondu 200 et une prédiction sans
clé a reçu 401. Sur une observation de test, le modèle MLflow rechargé a
produit la même classe que l’API.

## Modifications et compatibilité

- **SEC-02**. Le serveur de développement Flask écoute uniquement sur
  `127.0.0.1`. Le service FastAPI conserve son interface Docker.
- **SEC-03**. Les dépendances de développement et d’entraînement sont
  actualisées dans `requirements.txt`. Les versions du modèle scikit-learn
  et du prétraitement restent alignées avec l’image de prédiction.
- **SEC-07**. La construction Docker sépare l’installation de l’exécution.
  L’API utilise le client MLflow, skops et XGBoost CPU. Les outils DVC,
  pytest, Optuna et le serveur de suivi restent hors de l’image API.
  Le scan de cette image ne couvre pas le serveur MLflow séparé.

## Passage à MLflow 3

Avant de démarrer la nouvelle version sur un registre existant, sauvegarder
la base SQLite et les artefacts. Valider la migration sur une copie du volume,
vérifier les versions et alias puis tester le chargement du champion. Aucune
migration du registre partagé n’a été effectuée pendant les essais P4.

Les pipelines P1 et P4 enregistrent les modèles sklearn avec skops. La liste
des types admis est explicite et dépend de l’estimateur construit localement.
Le contrôle de hash lit le nom du fichier sklearn dans les métadonnées et
n’accepte que `model.pkl` ou `model.skops`. Les modèles cloudpickle existants
nécessitent toujours un registre de confiance.

## Reproduction

Utiliser un environnement neuf pour éviter de mélanger les clients 2.x et 3.x.
Depuis la racine du dépôt sous PowerShell avec Docker Desktop démarré

```powershell
python -m venv .venv/validation
$py = ".venv/validation/Scripts/python.exe"
& $py -m pip install -r requirements.txt -r src/drift/requirements.txt
& $py -m pytest tests -q -rs
.venv/scan/Scripts/python.exe -m monitoring.scan --only bandit
.venv/scan/Scripts/python.exe -m monitoring.scan --only pip-audit
.venv/scan/Scripts/python.exe -m monitoring.scan --only trivy
```

L’environnement de scan est décrit dans [le guide des contrôles](p4-security-traffic.md).
La suite complète a validé les 46 tests dans une copie contenant les artefacts P1.
Le candidat enregistré sur les données réelles a obtenu un rappel de 62,92 %
et un F1 de 76,29 %. Il n’a pas été promu.
