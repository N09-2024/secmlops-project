import pytest
import mlflow


@pytest.fixture()
def env(tmp_path, monkeypatch):
    """Registre MLflow jetable (SQLite + dossier d'artefacts) pour chaque test."""
    params = tmp_path / "params.yaml"
    params.write_text(
        "tuning:\n  n_trials: 3\n  timeout_s: 120\n  f1_floor: 0.3\n"
        "promotion:\n  min_recall: 0.3\n  min_f1: 0.3\n"
        "  min_recall_gain: -1.0\n  f1_tolerance: 1.0\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("MLFLOW_TRACKING_URI", f"sqlite:///{tmp_path}/mlflow.db")
    monkeypatch.setenv("MLFLOW_ARTIFACT_ROOT", str(tmp_path / "artifacts"))
    monkeypatch.setenv("AUDIT_LOG", str(tmp_path / "audit.jsonl"))
    monkeypatch.setenv("PARAMS_FILE", str(params))
    monkeypatch.setenv("P2_USE_SYNTHETIC", "1")
    monkeypatch.chdir(tmp_path)
    yield tmp_path
    mlflow.end_run()
