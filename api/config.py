"""Configuration centralisée de l'API (variables d'environnement et chemins)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

import yaml

ROOT_DIR = Path(__file__).resolve().parents[1]


def _default_threshold() -> float:
    params_path = Path(os.getenv("PARAMS_FILE", ROOT_DIR / "params.yaml"))
    if params_path.exists():
        data = yaml.safe_load(params_path.read_text(encoding="utf-8")) or {}
        train_cfg = data.get("train") or {}
        if "threshold" in train_cfg:
            return float(train_cfg["threshold"])
    return 0.5


@dataclass(frozen=True)
class Settings:
    api_token: str
    model_source: str
    mlflow_tracking_uri: str
    mlflow_model_name: str
    mlflow_alias: str
    model_path: Path
    sha256_path: Path
    features_path: Path
    log_path: Path
    threshold: float


def get_settings() -> Settings:
    """Charge la configuration courante depuis l'environnement."""
    return Settings(
        api_token=os.getenv("API_TOKEN", ""),
        model_source=os.getenv("MODEL_SOURCE", "local").strip().lower(),
        mlflow_tracking_uri=os.getenv("MLFLOW_TRACKING_URI", "http://127.0.0.1:5000"),
        mlflow_model_name=os.getenv("MLFLOW_MODEL_NAME", "secmlops_nids"),
        mlflow_alias=os.getenv("MLFLOW_MODEL_ALIAS", "champion"),
        model_path=Path(os.getenv("MODEL_PATH", ROOT_DIR / "models" / "model.joblib")),
        sha256_path=Path(os.getenv("SHA256_PATH", ROOT_DIR / "models" / "model.sha256")),
        features_path=Path(os.getenv("FEATURES_PATH", ROOT_DIR / "docs" / "features.json")),
        log_path=Path(os.getenv("LOG_PATH", ROOT_DIR / "logs" / "predictions.jsonl")),
        threshold=float(os.getenv("PREDICTION_THRESHOLD", _default_threshold())),
    )
