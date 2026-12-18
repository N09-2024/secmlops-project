import io
import json
import sys

import httpx

from src.drift import retrain


def test_cli_mlflow_output_cp1252(monkeypatch):
    buffer = io.BytesIO()
    stream = io.TextIOWrapper(buffer, encoding="cp1252")
    monkeypatch.setattr(sys, "stdout", stream)
    monkeypatch.setattr(sys, "argv", ["retrain", "--trigger", "schedule"])

    def simulate_mlflow(output, trigger):
        print("\U0001f3c3 View run", trigger)
        print("\U0001f9ea View experiment")

    monkeypatch.setattr(retrain, "retrain", simulate_mlflow)
    retrain.main()
    stream.flush()
    assert b"View run schedule" in buffer.getvalue()
    assert b"View experiment" in buffer.getvalue()


def alert(name="DataDrift", state="firing", start="2026-12-18T00:10:00Z"):
    return {"state": state, "activeAt": start, "labels": {"job": "drift", "alertname": name}}


def test_only_active_drift():
    assert retrain.active_episode([alert(state="pending"), alert("DriftReportUnavailable")]) == []
    assert retrain.active_episode([alert("PredictionDrift")])[0][0] == "PredictionDrift"


def test_once_per_episode(tmp_path, monkeypatch):
    alerts = [alert(), alert("PredictionDrift")]
    calls = []

    def get(url, **kwargs):
        return httpx.Response(200, request=httpx.Request("GET", url), json={"data": {"alerts": alerts}})

    monkeypatch.setattr(httpx, "get", get)
    monkeypatch.setattr(retrain, "retrain", lambda output, trigger: calls.append(trigger))
    retrain.check_alerts(tmp_path)
    retrain.check_alerts(tmp_path)
    alerts.pop()
    retrain.check_alerts(tmp_path)
    assert calls == ["alert"]
    alerts[0] = alert(start="2026-12-18T01:11:00Z")
    retrain.check_alerts(tmp_path)
    assert calls == ["alert", "alert"]


def test_p4_registry_isolation(tmp_path, monkeypatch):
    monkeypatch.delenv("P4_MLFLOW_TRACKING_URI", raising=False)
    monkeypatch.setenv("MLFLOW_TRACKING_URI", "http://invalid.invalid")
    monkeypatch.setenv("USE_SIMULATED", "true")
    monkeypatch.setenv("AUDIT_LOG", str(tmp_path / "shared.jsonl"))
    monkeypatch.setenv("MLFLOW_ARTIFACT_ROOT", str(tmp_path / "shared"))
    # Jeu minimal pour tester le registre hors ligne, sans accès DVC.
    from sklearn.dummy import DummyClassifier
    model = DummyClassifier().fit([[0], [1]], [0, 1])
    metrics = dict(accuracy=.8, precision=.8, recall=.8, f1=.8, model_sha256="demo")
    monkeypatch.setattr(retrain, "fit", lambda work, params: (model, metrics))
    original = retrain.mlflow.get_tracking_uri()
    try:
        retrain.retrain(tmp_path, "schedule")
        result = json.loads((tmp_path / "result.json").read_text(encoding="utf-8"))
        assert result["eligible"] and not result["promoted"]
        client = retrain.common.get_client()
        name = retrain.common.MODEL_NAME
        aliases = client.get_registered_model(name).aliases
        assert set(aliases) == {"p4-challenger"}
        client.set_registered_model_alias(name, "champion", result["version"])
        retrain.retrain(tmp_path, "manual")
        assert not json.loads((tmp_path / "result.json").read_text(encoding="utf-8"))["eligible"]
        assert str(client.get_registered_model(name).aliases["champion"]) == result["version"]
        assert not (tmp_path / "shared.jsonl").exists()
    finally:
        retrain.mlflow.set_tracking_uri(original)
