"""Vérifie la relecture des deux pipelines locaux avec MLflow 3 / skops."""

from pathlib import Path

import numpy as np
import pytest
import skops.io
import yaml

from src.data.prepare import generate_simulated_dataset
from src.train import build_pipeline, skops_types_for_training


@pytest.mark.parametrize("model_type", ["random_forest", "hist_gradient_boosting"])
def test_local_model_roundtrip(model_type):
    config = yaml.safe_load(Path("params.yaml").read_text(encoding="utf-8"))
    features = config["data"]["features_path"]
    data = generate_simulated_dataset(features, n_samples=120, seed=42)
    labels = data.pop("target")
    params = dict(config["train"], model_type=model_type, n_estimators=3)
    model = build_pipeline(features, params).fit(data, labels)
    restored = skops.io.loads(
        skops.io.dumps(model), trusted=skops_types_for_training(model_type)
    )
    np.testing.assert_allclose(restored.predict_proba(data), model.predict_proba(data))
