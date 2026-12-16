"""Tests for feature contract, Pandera schema, simulated data, and pipeline."""

from __future__ import annotations

import json
from pathlib import Path

import joblib
import pandera.errors as pa_errors
import pytest
import yaml

from src.data.prepare import generate_simulated_dataset, prepare_data
from src.data.schema import load_feature_specs, validate_dataframe
from src.evaluate import evaluate
from src.train import train

FEATURES_PATH = "docs/features.json"


def test_features_json_contract() -> None:
    """Ensure docs/features.json defines the 41 NSL-KDD features without leakage."""
    specs = load_feature_specs(FEATURES_PATH)
    names = [f["name"] for f in specs]
    assert len(specs) == 41
    assert "attack" not in names
    assert "last_flag" not in names
    for feat in specs:
        assert feat["type"] in {"int", "float", "string"}
        if feat["type"] == "string":
            assert len(feat["allowed_values"]) > 0
        else:
            assert feat["min"] <= feat["max"]


def test_simulated_dataset_validates_against_schema() -> None:
    """Ensure simulated data passes Pandera validation with expected shape."""
    df = generate_simulated_dataset(FEATURES_PATH, n_samples=40, seed=42)
    assert df.shape == (40, 42)
    validated = validate_dataframe(df, FEATURES_PATH, include_target=True)
    assert set(validated["target"].unique()).issubset({0, 1})


def test_schema_rejects_invalid_values() -> None:
    """Ensure Pandera rejects out-of-range values and invalid labels."""
    df = generate_simulated_dataset(FEATURES_PATH, n_samples=10, seed=42)

    bad_target = df.copy()
    bad_target.loc[0, "target"] = 2
    with pytest.raises(pa_errors.SchemaErrors):
        validate_dataframe(bad_target, FEATURES_PATH, include_target=True)

    bad_cat = df.copy()
    bad_cat.loc[0, "protocol_type"] = "invalid_proto"
    with pytest.raises(pa_errors.SchemaErrors):
        validate_dataframe(bad_cat, FEATURES_PATH, include_target=True)

    bad_range = df.copy()
    bad_range.loc[0, "serror_rate"] = 1.5
    with pytest.raises(pa_errors.SchemaErrors):
        validate_dataframe(bad_range, FEATURES_PATH, include_target=True)


def test_end_to_end_simulated_pipeline(tmp_path: Path) -> None:
    """Run prepare -> train -> evaluate on simulated data and verify contracts."""
    params = {
        "data": {
            "use_simulated": True,
            "simulated_dir": str(tmp_path / "simulated"),
            "processed_dir": str(tmp_path / "processed"),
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
            "model_path": str(tmp_path / "models" / "model.joblib"),
            "sha256_path": str(tmp_path / "models" / "model.sha256"),
            "metrics_path": str(tmp_path / "models" / "metrics.json"),
            "mlflow_logging": False,
        },
    }
    params_file = tmp_path / "params.yaml"
    params_file.write_text(yaml.safe_dump(params), encoding="utf-8")

    prepare_data(params_file)
    train(params_file)
    metrics = evaluate(params_file)

    expected_keys = {
        "run_id",
        "model_sha256",
        "accuracy",
        "precision",
        "recall",
        "f1",
        "threshold",
    }
    assert set(metrics.keys()) == expected_keys

    pipeline = joblib.load(tmp_path / "models" / "model.joblib")
    sample_df = generate_simulated_dataset(FEATURES_PATH, n_samples=2, seed=7).drop(
        columns=["target"]
    )
    probs = pipeline.predict_proba(sample_df)
    assert probs.shape == (2, 2)
    assert json.loads((tmp_path / "models" / "metrics.json").read_text(encoding="utf-8")) == metrics
