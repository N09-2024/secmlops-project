"""Tests unitaires et fonctionnels pour l'API FastAPI (P3)."""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from api.config import Settings  # noqa: E402
from api.main import app  # noqa: E402
from api.model_loader import load_model, verify_local_sha256  # noqa: E402
from tests.contract.conftest import (  # noqa: E402
    FEATURES_PATH,
    api_client,  # noqa: F401
    build_valid_payload,
    simulated_artifacts,  # noqa: F401
)


def test_health_and_ready_endpoints(api_client) -> None:  # noqa: F811
    """GET /health retourne 200 ; GET /ready retourne 200 si chargé, 503 sinon."""
    client, _ = api_client
    health_resp = client.get("/health")
    assert health_resp.status_code == 200
    assert health_resp.json() == {"status": "ok"}

    ready_resp = client.get("/ready")
    assert ready_resp.status_code == 200
    assert ready_resp.json()["status"] == "ready"

    original_model = app.state.model
    try:
        app.state.model = None
        assert client.get("/ready").status_code == 503
    finally:
        app.state.model = original_model


def test_metrics_endpoint_exposes_prometheus_counters(api_client) -> None:  # noqa: F811
    """GET /metrics expose les 3 métriques Prometheus et compte succès + erreurs."""
    client, _ = api_client
    headers = {"X-API-Key": "contract-secret-token"}

    assert client.post("/predict", json=build_valid_payload(), headers=headers).status_code == 200
    assert client.post("/predict", json=build_valid_payload()).status_code == 401

    metrics_resp = client.get("/metrics")
    assert metrics_resp.status_code == 200
    body = metrics_resp.text
    assert "predict_requests_total" in body
    assert "predict_latency_seconds" in body
    assert "prediction_class_total" in body
    assert 'status="200"' in body
    assert 'status="401"' in body


def test_verify_local_sha256_rejects_tampered_hash(simulated_artifacts: dict[str, Path]) -> None:  # noqa: F811
    """verify_local_sha256 doit lever ValueError si model.sha256 ne correspond pas."""
    simulated_artifacts["sha256_path"].write_text("0" * 64 + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="SHA-256 invalide"):
        verify_local_sha256(
            simulated_artifacts["model_path"],
            simulated_artifacts["sha256_path"],
        )


def test_load_model_mlflow_uses_champion_alias(tmp_path: Path) -> None:
    """load_model(MODEL_SOURCE='mlflow') charge secmlops_nids@champion et sa version."""
    settings = Settings(
        api_token="t",
        model_source="mlflow",
        mlflow_tracking_uri="http://127.0.0.1:5000",
        mlflow_model_name="secmlops_nids",
        mlflow_alias="champion",
        model_path=tmp_path / "model.joblib",
        sha256_path=tmp_path / "model.sha256",
        features_path=FEATURES_PATH,
        log_path=tmp_path / "predictions.jsonl",
        threshold=0.5,
    )
    fake_model = MagicMock()
    fake_client = MagicMock()
    fake_client.get_model_version_by_alias.return_value = SimpleNamespace(version="7")

    with (
        patch("mlflow.set_tracking_uri") as mock_set_uri,
        patch("mlflow.tracking.MlflowClient", return_value=fake_client),
        patch("mlflow.sklearn.load_model", return_value=fake_model) as mock_load,
    ):
        model, version = load_model(settings)

    mock_set_uri.assert_called_once_with("http://127.0.0.1:5000")
    fake_client.get_model_version_by_alias.assert_called_once_with("secmlops_nids", "champion")
    mock_load.assert_called_once_with("models:/secmlops_nids@champion")
    assert model is fake_model
    assert version == "v7"
