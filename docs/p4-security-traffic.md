# P4 — Contrôles de sécurité et trafic de test

## 1. Valider les observations hors ligne

Depuis la racine, avec les dépendances du projet installées dans `.venv`, lancer dans PowerShell

```powershell
.\.venv\Scripts\python.exe -m pytest tests/monitoring -q
.\.venv\Scripts\python.exe -m monitoring.simulate_traffic --dry-run
.\.venv\Scripts\python.exe -m monitoring.simulate_traffic --dry-run --drift
```

Par défaut, le simulateur utilise le générateur de P1. Pour échantillonner avec remise
dans les données traitées, ajouter `--csv data/processed/test.csv` après préparation par P1.
La graine par défaut vaut 42. Chaque requête reçoit un identifiant unique préfixé par `p4-`.
La colonne cible est retirée avant validation par le schéma de P3.

## 2. Alimenter une API locale de test

Utiliser une instance de test avec un modèle chargé et un journal dédié.
Vérifier que `/ready` renvoie HTTP 200. Définir dans le terminal du simulateur
la même variable d’environnement `API_TOKEN` que pour FastAPI.
Les identifiants du stockage DVC ne servent pas à authentifier les prédictions.

```powershell
Invoke-RestMethod http://127.0.0.1:8000/ready
.\.venv\Scripts\python.exe -m monitoring.simulate_traffic --count 30 --interval 0.5
.\.venv\Scripts\python.exe -m monitoring.simulate_traffic --count 30 --interval 0.5 --drift
Invoke-RestMethod http://127.0.0.1:8000/metrics
```

Comparer les deux séries dans le journal JSONL de P3. Le second lot impose UDP
à toutes les observations sans modifier les autres variables. C’est un scénario
artificiel pour tester la dérive, sans garantie de changement de classe prédite.
Le simulateur envoie uniquement des requêtes HTTP à FastAPI. Il s'arrête à la
première erreur. Les requêtes déjà traitées restent comptabilisées.

## 3. Lire les résultats de Security dans GitHub Actions

Le workflow s'exécute sur les pull requests, sur les push vers main, develop ou
feat/p4-monitoring-security et sur déclenchement manuel lorsque disponible.

| Job | Condition d’échec | Suite à donner |
|---|---|---|
| Gitleaks | Secret détecté dans l’historique | Révoquer la clé et coordonner le nettoyage avec l’équipe |
| Bandit | Gravité moyenne ou élevée | Examiner le contexte et réduire l’exposition |
| pip-audit | Vulnérabilité connue ou résolution impossible | Évaluer les mises à jour et rejouer les tests |
| Trivy | Vulnérabilité élevée ou critique dans l’image | Examiner le paquet et reconstruire l’image corrigée |

Un job en échec rend le workflow rouge. Le blocage de fusion dépend des règles
de protection configurées sur GitHub.

## 4. Rejouer les contrôles localement

Depuis la racine avec Docker Desktop démarré et un environnement de scan séparé

```powershell
python -m venv .venv/scan
.\.venv\scan\Scripts\python.exe -m pip install bandit==1.9.4 pip-audit==2.10.1
mingw32-make scan PY=.venv/scan/Scripts/python.exe
```

Avec GNU Make, utiliser `make scan` dans l’environnement de scan activé.
Sans Make, lancer `python -m monitoring.scan`. Pour isoler un contrôle, ajouter
`--only` suivi de `gitleaks`, `bandit`, `pip-audit` ou `trivy`.
Pour le rapport Evidently, utiliser `make drift` dans l’environnement de dérive
avec les [prérequis du rapport](p4-drift.md).

Le lanceur exécute tous les contrôles même après un premier échec, puis renvoie
1 si au moins un contrôle échoue. Un outil indisponible bloque également.
Gitleaks inspecte les commits. Le scan des changements non commités nécessite
un contrôle séparé avant publication. Les rapports JSON sont dans
`reports/security/`. Vérifier leur date et le journal de chaque commande.
GitHub conserve les rapports des trois derniers outils 14 jours par exécution.
Les résultats Gitleaks restent dans la console avec masquage activé.

Consulter le [modèle de menaces](threat-model.md) et le
[suivi de remédiation](p4-vulnerabilities.md) avant toute demande de fusion.
