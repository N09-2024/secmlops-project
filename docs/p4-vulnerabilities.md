# Suivi des vulnérabilités · 18 décembre 2026

Ce document conserve les résultats **avant correction**. Consulter le
[bilan après correction](p4-remediation.md) pour le statut actuel des contrôles.

Base Git `8b63af3` avec les ajouts locaux de P4. Les responsables proposés
ci-dessous correspondent aux composants du projet. P4 suit les preuves.
Les priorités indiquent un ordre de traitement, pas un score de gravité CVSS.

## Décisions avant intégration

| Réf. | Constat et état | Responsable proposé | Action et preuve de clôture |
|---|---|---|---|
| SEC-01 | **Urgent, ouvert** · clé DVC communiquée hors du gestionnaire de secrets | P1 | Révoquer la clé auprès du fournisseur, remplacer par un accès en lecture seule, confirmer la révocation sans copier la valeur. |
| SEC-02 | **À qualifier** · Bandit B104, niveau moyen, `app.py:71` écoute sur toutes les interfaces | P3 | Confirmer l’usage du serveur Flask historique, restreindre l’écoute ou retirer le point d’entrée après revue. Rejouer Bandit et les tests API. |
| SEC-03 | **Bloquant** · 48 couples paquet–avis sur 199 dépendances résolues | P1 à P4 | Tester les corrections par groupe ci-dessous, exécuter pip-audit sur Python 3.11 et 3.12 puis les tests de non-régression. |
| SEC-04 | **Ouvert** · pip 24.0, six avis distincts supplémentaires dans l’environnement local | P4 | Actualiser l’outillage dans un environnement séparé et réauditer. Ces avis ne font pas partie des 48. |
| SEC-05 | **À confirmer** · aucune limitation de débit trouvée dans `api/` | P3 | Vérifier la passerelle ou prévoir une limite, documenter un test HTTP 429. |
| SEC-06 | **À configurer** · contrôles obligatoires de fusion non vérifiés | Mainteneur GitHub | Exiger les quatre jobs sur la branche cible et conserver un exemple de PR bloquée. |
| SEC-07 | **Bloquant** · [image API](p4-avis-image.md), 7 occurrences critiques sur MLflow et 84 élevées | P2 et P3 | Prioriser MLflow, mettre à jour la base Debian et les dépendances, reconstruire puis rescanner et vérifier le chargement du modèle. |

Trivy recense 60 occurrences Debian et 31 Python. Ne pas les additionner aux
avis pip-audit, car les périmètres se recoupent. Maintenir la livraison en
attente tant que les contrôles bloquants échouent.

## Traitement des dépendances

Le [détail des avis](p4-avis-python.md) conserve les identifiants et propositions
du scanner. Les 88 signalements bruts ont été regroupés par nom, version et
identifiant. L’audit est local et n’établit pas l’exploitabilité de chaque avis.

| Paquet | Avis distincts | Responsable proposé | Vérifications après correction |
|---|---:|---|---|
| MLflow 2.21.3 | 31 | P2 | Tester le registre, les artefacts, la promotion, le rollback et le chargement API. |
| Starlette 0.46.2 | 7 | P3 | Revoir la contrainte FastAPI avec Starlette, vérifier 401, 422 et prédiction valide. |
| orjson 3.13.0 | 4 | P2 et P3 | Identifier les dépendances parentes et suivre les avis sans version indiquée. |
| Flask 3.1.0 | 2 | P3 | Vérifier les usages de Flask et la compatibilité MLflow. |
| Gunicorn 21.2.0 | 2 | P3 | Vérifier les points d’entrée de déploiement et reconstruire l’image. |
| PyArrow 19.0.1 | 1 | P1 et P2 | Vérifier la compatibilité pandas et les artefacts MLflow. |
| pytest 8.3.5 | 1 | P4 | Tester la collecte et l’exécution de la suite complète. |

## Preuves de blocage

- **Gitleaks v8.24.3** a détecté un jeton synthétique dans un dépôt temporaire
  contenant un seul commit, avec sortie 10. La revue des fichiers P4 locaux a
  renvoyé 0. Cette preuve ne couvre pas les conversations.
- **Bandit 1.9.4** a renvoyé 1 pour B104. Rapport local `reports/security/bandit.json`.
- **Trivy 0.69.3** a terminé l’analyse de l’image et renvoyé 10 pour les
  résultats HIGH et CRITICAL. Rapport local `reports/security/trivy.json`.
  Le conteneur isolé a confirmé un UID de 100, HTTP 200 sur `/health` et
  HTTP 401 sur `/predict` sans clé.
- **pip-audit 2.10.1** a renvoyé 1 sur les deux fichiers de dépendances.
  Rapport local `reports/security/pip-audit.json`.
- **Tests Python** — 42 réussites et deux tests d’intégration réexécutés avec
  succès dans la copie contenant le modèle réel. Les cinq tests du lanceur
  couvrent l’échec de chaque scanner et l’indisponibilité d’un outil.

Pour clôturer un constat, conserver la référence du changement, la date, le
responsable, le nouveau rapport et le résultat des tests. Une exception doit
indiquer son motif, sa durée et la mesure compensatoire. Aucune exception
n’a été appliquée. Voir le [guide d’exécution](p4-security-traffic.md).
