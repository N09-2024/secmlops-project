"""Test de contrat API : /predict (schéma, 401, 422, 503) en autonome et sur modèle réel."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from api.main import app
from tests.contract.conftest import (
    FEATURES_PATH,
    ROOT_DIR,
    build_valid_payload,
    load_real_test_observation,
)

REAL_MODEL = ROOT_DIR / "models" / "model.joblib"
REAL_SHA = ROOT_DIR / "models" / "model.sha256"
REAL_TEST_CSV = ROOT_DIR / "data" / "processed" / "test.csv"


def test_predict_contract_valid_request(api_client) -> None:
    """Test autonome : /predict accepte les 41 features et renvoie le contrat exact."""
    client, _ = api_client
    payload = build_valid_payload(request_id="req-valid-001")
    resp = client.post(
        "/predict",
        json=payload,
        headers={"X-API-Key": "contract-secret-token"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert set(body.keys()) == {
        "request_id",
        "prediction",
        "label",
        "probability",
        "model_version",
        "latency_ms",
    }
    assert body["request_id"] == "req-valid-001"
    assert body["prediction"] in (0, 1)
    assert body["label"] == ("attack" if body["prediction"] == 1 else "normal")
    assert 0.0 <= body["probability"] <= 1.0
    assert body["latency_ms"] >= 0.0


def test_predict_contract_401_missing_or_wrong_token(api_client) -> None:
    """Test autonome : 401 si X-API-Key absent ou invalide."""
    client, _ = api_client
    payload = build_valid_payload()

    resp_missing = client.post("/predict", json=payload)
    assert resp_missing.status_code == 401

    resp_wrong = client.post(
        "/predict",
        json=payload,
        headers={"X-API-Key": "wrong-token"},
    )
    assert resp_wrong.status_code == 401


def test_predict_contract_422_invalid_input(api_client) -> None:
    """Test autonome : 422 si feature manquante, hors bornes, catégorie invalide ou champ inconnu."""
    client, _ = api_client
    headers = {"X-API-Key": "contract-secret-token"}

    missing = build_valid_payload()
    missing.pop("duration")
    assert client.post("/predict", json=missing, headers=headers).status_code == 422

    out_of_range = build_valid_payload()
    out_of_range["serror_rate"] = 1.5
    assert client.post("/predict", json=out_of_range, headers=headers).status_code == 422

    bad_category = build_valid_payload()
    bad_category["protocol_type"] = "icmpv99"
    assert client.post("/predict", json=bad_category, headers=headers).status_code == 422

    extra_field = build_valid_payload()
    extra_field["unexpected_col"] = 123
    assert client.post("/predict", json=extra_field, headers=headers).status_code == 422


def test_predict_contract_503_when_model_unavailable(api_client) -> None:
    """Test autonome : 503 si aucun modèle n'est chargé."""
    client, _ = api_client
    original_model = app.state.model
    try:
        app.state.model = None
        resp = client.post(
            "/predict",
            json=build_valid_payload(),
            headers={"X-API-Key": "contract-secret-token"},
        )
        assert resp.status_code == 503
    finally:
        app.state.model = original_model


@pytest.mark.skipif(
    not (REAL_MODEL.exists() and REAL_SHA.exists() and REAL_TEST_CSV.exists()),
    reason="Modèle réel P1 ou data/processed/test.csv absent.",
)
def test_predict_integration_real_model_and_observation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Test d'intégration : POST /predict avec le vrai modèle P1 et une vraie observation NSL-KDD."""
    log_path = tmp_path / "predictions_real.jsonl"
    monkeypatch.setenv("API_TOKEN", "integration-token")
    monkeypatch.setenv("MODEL_SOURCE", "local")
    monkeypatch.setenv("MODEL_PATH", str(REAL_MODEL))
    monkeypatch.setenv("SHA256_PATH", str(REAL_SHA))
    monkeypatch.setenv("FEATURES_PATH", str(FEATURES_PATH))
    monkeypatch.setenv("LOG_PATH", str(log_path))

    real_features = load_real_test_observation()
    real_features["request_id"] = "req-real-integration-001"

    with TestClient(app) as client:
        resp = client.post(
            "/predict",
            json=real_features,
            headers={"X-API-Key": "integration-token"},
        )
    assert resp.status_code == 200
    body = resp.json()
    assert body["request_id"] == "req-real-integration-001"
    assert body["prediction"] in (0, 1)
    assert body["label"] in ("normal", "attack")
    assert 0.0 <= body["probability"] <= 1.0
    assert body["model_version"].startswith("local-")
    assert log_path.exists()
