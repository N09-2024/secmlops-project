"""Fixtures partagées pour les tests de contrat (autonomes et intégration)."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import pandas as pd
import pytest
import yaml
from fastapi.testclient import TestClient

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from api.main import app  # noqa: E402
from api.schemas import load_feature_specs  # noqa: E402
from src.data.prepare import generate_simulated_dataset, prepare_data  # noqa: E402
from src.evaluate import evaluate  # noqa: E402
from src.train import train  # noqa: E402

FEATURES_PATH = ROOT_DIR / "docs" / "features.json"


def build_valid_payload(request_id: str | None = "req-contract-001") -> dict[str, Any]:
    """Construit une requête valide conforme aux 41 features de docs/features.json."""
    df = generate_simulated_dataset(FEATURES_PATH, n_samples=1, seed=42).drop(
        columns=["target"]
    )
    payload = df.iloc[0].to_dict()
    for key, val in list(payload.items()):
        if hasattr(val, "item"):
            payload[key] = val.item()
    if request_id is not None:
        payload["request_id"] = request_id
    return payload


def create_simulated_artifacts(base_dir: Path) -> dict[str, Path]:
    """Exécute le pipeline P1 en mode simulé dans un répertoire temporaire."""
    params = {
        "data": {
            "use_simulated": True,
            "simulated_dir": str(base_dir / "simulated"),
            "processed_dir": str(base_dir / "processed"),
            "features_path": str(FEATURES_PATH),
            "n_simulated_samples": 60,
            "test_size": 0.2,
            "seed": 42,
        },
        "train": {
            "seed": 42,
            "model_type": "random_forest",
            "class_weight": "balanced",
            "n_estimators": 10,
            "max_depth": 5,
            "threshold": 0.5,
            "model_path": str(base_dir / "models" / "model.joblib"),
            "sha256_path": str(base_dir / "models" / "model.sha256"),
            "metrics_path": str(base_dir / "models" / "metrics.json"),
            "mlflow_logging": False,
        },
    }
    params_file = base_dir / "params.yaml"
    params_file.write_text(yaml.safe_dump(params), encoding="utf-8")
    prepare_data(params_file)
    train(params_file)
    evaluate(params_file)
    return {
        "model_path": base_dir / "models" / "model.joblib",
        "sha256_path": base_dir / "models" / "model.sha256",
        "metrics_path": base_dir / "models" / "metrics.json",
    }


@pytest.fixture()
def simulated_artifacts(tmp_path: Path) -> dict[str, Path]:
    """Artefacts P1 générés de manière autonome pour la CI."""
    return create_simulated_artifacts(tmp_path)


@pytest.fixture()
def api_client(tmp_path: Path, simulated_artifacts: dict[str, Path], monkeypatch: pytest.MonkeyPatch):
    """Client FastAPI autonome utilisant un modèle simulé et un log temporaire."""
    log_path = tmp_path / "logs" / "predictions.jsonl"
    monkeypatch.setenv("API_TOKEN", "contract-secret-token")
    monkeypatch.setenv("MODEL_SOURCE", "local")
    monkeypatch.setenv("MODEL_PATH", str(simulated_artifacts["model_path"]))
    monkeypatch.setenv("SHA256_PATH", str(simulated_artifacts["sha256_path"]))
    monkeypatch.setenv("FEATURES_PATH", str(FEATURES_PATH))
    monkeypatch.setenv("LOG_PATH", str(log_path))

    with TestClient(app) as client:
        yield client, log_path


def load_real_test_observation() -> dict[str, Any]:
    """Charge une vraie observation (41 features) depuis data/processed/test.csv."""
    test_csv = ROOT_DIR / "data" / "processed" / "test.csv"
    df = pd.read_csv(test_csv, nrows=1)
    feature_names = [spec["name"] for spec in load_feature_specs(FEATURES_PATH)]
    row = df[feature_names].iloc[0].to_dict()
    for key, val in list(row.items()):
        if hasattr(val, "item"):
            row[key] = val.item()
    return row
