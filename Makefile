PY ?= python
.DEFAULT_GOAL := help

include p2.mk

.PHONY: help data train evaluate serve test drift scan

help:            ## Affiche les cibles disponibles
	@echo "Cibles P1 : data, train, evaluate"
	@echo "Cibles P2 : tune, promote, rollback, verify-model, audit-check, test-p2"
	@echo "Cibles P3 : serve, test"
	@echo "Cibles P4 : drift, scan"

# --- P1 : Données, entraînement & évaluation ---
data:            ## Prépare et valide les données (src.data.prepare)
	$(PY) -m src.data.prepare

train:           ## Entraîne et produit models/model.joblib + models/model.sha256
	$(PY) -m src.train

evaluate:        ## Vérifie SHA-256 et produit models/metrics.json
	$(PY) -m src.evaluate

# --- P3 : API FastAPI & suite de tests complète ---
serve:           ## Lance l'API FastAPI en local sur le port 8000
	$(PY) -m uvicorn api.main:app --host 0.0.0.0 --port 8000

test:            ## Lance tous les tests (data, registry, api, contract)
	$(PY) -m pytest tests/ -v -p no:warnings

# --- P4 : Monitoring & sécurité ---
drift:           ## Rapport Evidently
	$(PY) -m src.drift.monitor_drift

scan:            ## Contrôles bloquants de sécurité
	$(PY) -m monitoring.scan
