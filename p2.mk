# Cibles de P2. À inclure dans le Makefile de P3 avec : include p2.mk
PY ?= python

.PHONY: tune promote rollback verify-model audit-check test-p2

tune:            ## Recherche Optuna + enregistrement du challenger
	$(PY) -m src.tuning.optimize

promote:         ## Promeut le challenger si hash et règle recall+F1 sont OK (0=promu, 1=refusé, 2=erreur)
	$(PY) -m src.registry.promote

rollback:        ## Revient au champion précédent (ou : make rollback TARGET=1)
	$(PY) -m src.registry.rollback $(if $(TARGET),--target $(TARGET),)

verify-model:    ## Vérifie le hash du champion (appelé par security.yml de P4)
	$(PY) -m src.registry.verify_model --alias champion

audit-check:     ## Vérifie que le journal d audit n a pas été modifié
	$(PY) -m src.registry.audit

test-p2:
	$(PY) -m pytest tests/registry -q
