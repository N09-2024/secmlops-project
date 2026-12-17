"""Test de contrat P1 -> P2, P3 : artefacts modèle, SHA-256 et metrics.json."""

from __future__ import annotations

import json
from pathlib import Path

import joblib
import pytest

from api.model_loader import verify_local_sha256
from tests.contract.conftest import ROOT_DIR, build_valid_payload

EXPECTED_METRICS_KEYS = {
    "run_id",
    "model_sha256",
    "accuracy",
    "precision",
    "recall",
    "f1",
    "threshold",
}

REAL_MODEL = ROOT_DIR / "models" / "model.joblib"
REAL_SHA = ROOT_DIR / "models" / "model.sha256"
REAL_METRICS = ROOT_DIR / "models" / "metrics.json"


def _assert_artifacts_contract(model_path: Path, sha_path: Path, metrics_path: Path) -> None:
    actual_sha = verify_local_sha256(model_path, sha_path)
    pipeline = joblib.load(model_path)
    assert hasattr(pipeline, "predict_proba")

    metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
    assert EXPECTED_METRICS_KEYS.issubset(metrics.keys())
    assert metrics["model_sha256"] == actual_sha

    payload = build_valid_payload(request_id=None)
    import pandas as pd

    probs = pipeline.predict_proba(pd.DataFrame([payload]))
    assert probs.shape == (1, 2)


def test_artifacts_contract_autonomous(simulated_artifacts: dict[str, Path]) -> None:
    """Test autonome (CI) : vérifie le contrat d'artefacts sur le pipeline simulé."""
    _assert_artifacts_contract(
        simulated_artifacts["model_path"],
        simulated_artifacts["sha256_path"],
        simulated_artifacts["metrics_path"],
    )


@pytest.mark.skipif(
    not (REAL_MODEL.exists() and REAL_SHA.exists() and REAL_METRICS.exists()),
    reason="Artefacts réels P1 absents (exécuter dvc pull && dvc repro).",
)
def test_artifacts_contract_real_model() -> None:
    """Test d'intégration : vérifie le vrai modèle P1 et son empreinte SHA-256."""
    _assert_artifacts_contract(REAL_MODEL, REAL_SHA, REAL_METRICS)
