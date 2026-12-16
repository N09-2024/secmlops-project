"""Model evaluation entry point (python -m src.evaluate)."""

from __future__ import annotations

import json
import logging
import os
import uuid
from pathlib import Path
from typing import Any

import joblib
import pandas as pd
import yaml
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score

from src.data.schema import load_feature_specs
from src.train import compute_sha256

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger(__name__)


def load_params(params_path: str | Path = "params.yaml") -> dict[str, Any]:
    """Load parameters from params.yaml."""
    with Path(params_path).open("r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def verify_model_sha256(model_path: Path, sha_path: Path) -> str:
    """Recompute SHA-256 of model_path and verify it matches sha_path."""
    if not model_path.exists():
        raise FileNotFoundError(f"Model file not found: {model_path}")
    if not sha_path.exists():
        raise FileNotFoundError(f"Checksum file not found: {sha_path}")

    expected_sha = sha_path.read_text(encoding="utf-8").strip().splitlines()[0].strip()
    actual_sha = compute_sha256(model_path)
    if actual_sha != expected_sha:
        raise ValueError(
            f"SHA-256 mismatch for {model_path}: expected {expected_sha}, got {actual_sha}"
        )
    return actual_sha


def evaluate(params_path: str | Path = "params.yaml") -> dict[str, Any]:
    """Evaluate the trained pipeline on the test split and save metrics.json."""
    params = load_params(params_path)
    data_params = params["data"]
    train_params = params["train"]

    model_path = Path(train_params["model_path"])
    sha_path = Path(train_params["sha256_path"])
    model_sha256 = verify_model_sha256(model_path, sha_path)

    test_csv = Path(data_params["processed_dir"]) / "test.csv"
    if not test_csv.exists():
        raise FileNotFoundError(f"Test data not found at {test_csv}")

    df = pd.read_csv(test_csv)
    feature_names = [f["name"] for f in load_feature_specs(data_params["features_path"])]
    X_test = df[feature_names]
    y_test = df["target"].astype(int)

    pipeline = joblib.load(model_path)
    threshold = float(train_params["threshold"])
    probs = pipeline.predict_proba(X_test)[:, 1]
    y_pred = (probs >= threshold).astype(int)

    metrics = {
        "run_id": uuid.uuid4().hex,
        "model_sha256": model_sha256,
        "accuracy": round(float(accuracy_score(y_test, y_pred)), 6),
        "precision": round(float(precision_score(y_test, y_pred, zero_division=0)), 6),
        "recall": round(float(recall_score(y_test, y_pred, zero_division=0)), 6),
        "f1": round(float(f1_score(y_test, y_pred, zero_division=0)), 6),
        "threshold": threshold,
    }

    metrics_path = Path(train_params["metrics_path"])
    metrics_path.parent.mkdir(parents=True, exist_ok=True)
    with metrics_path.open("w", encoding="utf-8") as f:
        json.dump(metrics, f, indent=2)
        f.write("\n")

    logger.info("Evaluation metrics saved to %s: %s", metrics_path, metrics)
    _log_metrics_to_mlflow(train_params, metrics)
    return metrics


def _log_metrics_to_mlflow(
    train_params: dict[str, Any], metrics: dict[str, Any]
) -> None:
    """Log evaluation metrics to MLflow if enabled and configured."""
    if not train_params.get("mlflow_logging", False):
        return
    tracking_uri = os.environ.get("MLFLOW_TRACKING_URI")
    if not tracking_uri:
        logger.warning("mlflow_logging is enabled but MLFLOW_TRACKING_URI is unset; skipping.")
        return

    import mlflow

    mlflow.set_tracking_uri(tracking_uri)
    mlflow.set_experiment(train_params.get("mlflow_experiment", "secmlops"))
    with mlflow.start_run(run_name="evaluate"):
        mlflow.log_metrics(
            {
                "accuracy": metrics["accuracy"],
                "precision": metrics["precision"],
                "recall": metrics["recall"],
                "f1": metrics["f1"],
                "threshold": metrics["threshold"],
            }
        )
        mlflow.set_tag("model_sha256", metrics["model_sha256"])
        mlflow.set_tag("eval_run_id", metrics["run_id"])
    logger.info("Logged evaluation metrics to MLflow (%s)", tracking_uri)


if __name__ == "__main__":
    evaluate()
