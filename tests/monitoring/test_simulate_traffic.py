import json
import secrets

import httpx
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from api.main import app
from monitoring.simulate_traffic import samples, send
from tests.contract.conftest import simulated_artifacts


def test_csv_and_drift(tmp_path):
    row = next(samples(1, 42))
    row.pop("request_id")
    csv = tmp_path / "test.csv"
    pd.DataFrame([{**row, "target": 1}]).to_csv(csv, index=False)
    rows = list(samples(3, 42, csv, drift=True))
    assert len({r["request_id"] for r in rows}) == 3
    assert all(r["protocol_type"] == "udp" and "target" not in r for r in rows)


def test_local_predictions(simulated_artifacts, tmp_path, monkeypatch):
    token = secrets.token_hex()
    log = tmp_path / "traffic.jsonl"
    monkeypatch.setenv("API_TOKEN", token)
    monkeypatch.setenv("MODEL_SOURCE", "local")
    monkeypatch.setenv("MODEL_PATH", str(simulated_artifacts["model_path"]))
    monkeypatch.setenv("SHA256_PATH", str(simulated_artifacts["sha256_path"]))
    monkeypatch.setenv("LOG_PATH", str(log))
    with TestClient(app) as client:
        with pytest.raises(httpx.HTTPStatusError) as error:
            send(client, samples(1, 42), 0)
        assert error.value.response.status_code == 401
        client.headers["X-API-Key"] = token
        rows = list(samples(4, 42))
        assert sum(send(client, rows, 0).values()) == 4
        assert "prediction_class_total" in client.get("/metrics").text
    entries = [json.loads(line) for line in log.read_text().splitlines()]
    assert [e["request_id"] for e in entries] == [r["request_id"] for r in rows]
