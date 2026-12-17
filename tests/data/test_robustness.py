"""Robustness tests: determinism, invalid data rejection, SHA-256 check, MLflow toggle."""

from __future__ import annotations

from pathlib import Path

import joblib
import numpy as np
import pandera.errors as pa_errors
import pytest
import yaml

from src.data.prepare import generate_simulated_dataset, prepare_data
from src.data.schema import validate_dataframe
from src.evaluate import evaluate
from src.train import train

FEATURES_PATH = "docs/features.json"


def _write_sim_params(base_dir: Path, mlflow_logging: bool = False) -> Path:
    params = {
        "data": {
            "use_simulated": True,
            "simulated_dir": str(base_dir / "simulated"),
            "processed_dir": str(base_dir / "processed"),
            "features_path": FEATURES_PATH,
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
            "mlflow_logging": mlflow_logging,
            "mlflow_experiment": "secmlops",
            "mlflow_model_name": "secmlops_nids",
        },
    }
    params_file = base_dir / "params.yaml"
    params_file.write_text(yaml.safe_dump(params), encoding="utf-8")
    return params_file


def test_determinism_with_fixed_seed(tmp_path: Path) -> None:
    """Verify two runs with the same seed produce identical data and predictions."""
    run1_dir = tmp_path / "run1"
    run2_dir = tmp_path / "run2"
    run1_dir.mkdir()
    run2_dir.mkdir()

    p1 = _write_sim_params(run1_dir)
    p2 = _write_sim_params(run2_dir)

    prepare_data(p1)
    train(p1)
    m1 = evaluate(p1)

    prepare_data(p2)
    train(p2)
    m2 = evaluate(p2)

    assert m1["accuracy"] == m2["accuracy"]
    assert m1["precision"] == m2["precision"]
    assert m1["recall"] == m2["recall"]
    assert m1["f1"] == m2["f1"]

    pipe1 = joblib.load(run1_dir / "models" / "model.joblib")
    pipe2 = joblib.load(run2_dir / "models" / "model.joblib")
    sample = generate_simulated_dataset(FEATURES_PATH, n_samples=10, seed=99).drop(
        columns=["target"]
    )
    np.testing.assert_allclose(pipe1.predict_proba(sample), pipe2.predict_proba(sample))


def test_schema_rejects_nulls_and_missing_columns() -> None:
    """Verify Pandera rejects null values and missing required columns."""
    df = generate_simulated_dataset(FEATURES_PATH, n_samples=10, seed=42)

    df_null = df.copy()
    df_null.loc[0, "serror_rate"] = np.nan
    with pytest.raises(pa_errors.SchemaErrors):
        validate_dataframe(df_null, FEATURES_PATH, include_target=True)

    df_missing = df.drop(columns=["duration"])
    with pytest.raises(pa_errors.SchemaErrors):
        validate_dataframe(df_missing, FEATURES_PATH, include_target=True)


def test_evaluate_rejects_corrupted_sha256(tmp_path: Path) -> None:
    """Verify evaluate.py fails explicitly if model.sha256 does not match model.joblib."""
    params_file = _write_sim_params(tmp_path)
    prepare_data(params_file)
    train(params_file)

    sha_path = tmp_path / "models" / "model.sha256"
    sha_path.write_text("0" * 64 + "\n", encoding="utf-8")

    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        evaluate(params_file)


def test_mlflow_disabled_by_default(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify MLflow is not invoked when mlflow_logging is false."""
    monkeypatch.setenv("MLFLOW_TRACKING_URI", "http://127.0.0.1:59999")
    params_file = _write_sim_params(tmp_path, mlflow_logging=False)
    prepare_data(params_file)
    train(params_file)
    metrics = evaluate(params_file)
    assert "model_sha256" in metrics
