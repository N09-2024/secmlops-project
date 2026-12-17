"""Test de contrat P3 -> P4 : format des lignes dans logs/predictions.jsonl."""

from __future__ import annotations

import json

from api.schemas import load_feature_specs
from tests.contract.conftest import FEATURES_PATH, build_valid_payload

EXPECTED_LOG_KEYS = {
    "ts",
    "request_id",
    "model_version",
    "features",
    "prediction",
    "probability",
    "latency_ms",
}


def test_prediction_log_format_contract(api_client) -> None:
    """Vérifie que chaque ligne de predictions.jsonl respecte le contrat P3 -> P4."""
    client, log_path = api_client
    payload = build_valid_payload(request_id="req-log-001")

    resp = client.post(
        "/predict",
        json=payload,
        headers={"X-API-Key": "contract-secret-token"},
    )
    assert resp.status_code == 200
    assert log_path.exists()

    lines = [ln for ln in log_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert len(lines) == 1

    entry = json.loads(lines[0])
    assert set(entry.keys()) == EXPECTED_LOG_KEYS
    assert entry["request_id"] == "req-log-001"
    assert entry["prediction"] in (0, 1)
    assert isinstance(entry["probability"], float)
    assert isinstance(entry["latency_ms"], float)

    expected_feature_names = [spec["name"] for spec in load_feature_specs(FEATURES_PATH)]
    assert list(entry["features"].keys()) == expected_feature_names
