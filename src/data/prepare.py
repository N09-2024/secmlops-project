"""Data preparation entry point (python -m src.data.prepare)."""

from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml
from sklearn.model_selection import train_test_split

from src.data.schema import load_feature_specs, validate_dataframe

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger(__name__)


def load_params(params_path: str | Path = "params.yaml") -> dict[str, Any]:
    """Load parameters from params.yaml."""
    with Path(params_path).open("r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def generate_simulated_dataset(
    features_path: str | Path, n_samples: int, seed: int
) -> pd.DataFrame:
    """Generate a synthetic dataset conforming to docs/features.json."""
    rng = np.random.default_rng(seed)
    specs = load_feature_specs(features_path)
    data: dict[str, Any] = {}

    target = rng.integers(0, 2, size=n_samples, dtype=int)

    for feat in specs:
        name = feat["name"]
        ftype = feat["type"]
        if ftype == "string":
            values = feat["allowed_values"]
            data[name] = rng.choice(values, size=n_samples)
        elif ftype == "int":
            low, high = int(feat["min"]), int(feat["max"])
            if high == low:
                data[name] = np.full(n_samples, low, dtype=int)
            else:
                effective_high = min(high, low + 1000)
                data[name] = rng.integers(low, effective_high + 1, size=n_samples)
        elif ftype == "float":
            low, high = float(feat["min"]), float(feat["max"])
            data[name] = np.round(rng.uniform(low, high, size=n_samples), 4)
        else:
            raise ValueError(f"Unsupported feature type: {ftype}")

    if "serror_rate" in data:
        data["serror_rate"] = np.where(
            target == 1,
            np.round(rng.uniform(0.5, 1.0, size=n_samples), 4),
            np.round(rng.uniform(0.0, 0.3, size=n_samples), 4),
        )
    if "logged_in" in data:
        data["logged_in"] = np.where(target == 0, 1, 0)

    data["target"] = target
    return pd.DataFrame(data)


def load_raw_nslkdd(raw_path: str | Path, feature_names: list[str]) -> pd.DataFrame:
    """Load a raw NSL-KDD file and convert it to binary classification format."""
    path = Path(raw_path)
    if not path.exists():
        raise FileNotFoundError(f"Raw NSL-KDD dataset not found at {path}")

    columns = feature_names + ["attack", "last_flag"]
    df = pd.read_csv(path, names=columns, header=None)
    df["target"] = (df["attack"].astype(str).str.strip() != "normal").astype(int)
    return df.drop(columns=["attack", "last_flag"])


def _should_use_simulated(data_params: dict[str, Any]) -> bool:
    """Determine whether to use simulated data (env override takes precedence)."""
    env_val = os.environ.get("USE_SIMULATED")
    if env_val is not None:
        return env_val.strip().lower() in {"1", "true", "yes"}
    return bool(data_params.get("use_simulated", True))


def prepare_data(params_path: str | Path = "params.yaml") -> None:
    """Prepare, split, validate, and persist train/test datasets."""
    params = load_params(params_path)["data"]
    features_path = params["features_path"]
    feature_names = [f["name"] for f in load_feature_specs(features_path)]
    seed = int(params["seed"])
    test_size = float(params["test_size"])

    if _should_use_simulated(params):
        logger.info(
            "Generating simulated dataset (%d samples, seed=%d)",
            params["n_simulated_samples"],
            seed,
        )
        df = generate_simulated_dataset(
            features_path=features_path,
            n_samples=int(params["n_simulated_samples"]),
            seed=seed,
        )
        train_df, test_df = train_test_split(
            df, test_size=test_size, random_state=seed, stratify=df["target"]
        )
        sim_dir = Path(params["simulated_dir"])
        sim_dir.mkdir(parents=True, exist_ok=True)
        train_df.to_csv(sim_dir / "train.csv", index=False)
        test_df.to_csv(sim_dir / "test.csv", index=False)
        logger.info("Saved simulated splits to %s", sim_dir)
    else:
        logger.info(
            "Loading raw NSL-KDD datasets from %s and %s",
            params["raw_train_path"],
            params["raw_test_path"],
        )
        train_df = load_raw_nslkdd(params["raw_train_path"], feature_names)
        test_df = load_raw_nslkdd(params["raw_test_path"], feature_names)

    train_valid = validate_dataframe(train_df, features_path, include_target=True)
    test_valid = validate_dataframe(test_df, features_path, include_target=True)

    proc_dir = Path(params["processed_dir"])
    proc_dir.mkdir(parents=True, exist_ok=True)
    train_valid.to_csv(proc_dir / "train.csv", index=False)
    test_valid.to_csv(proc_dir / "test.csv", index=False)
    logger.info(
        "Validated and saved processed splits to %s (train=%d, test=%d)",
        proc_dir,
        len(train_valid),
        len(test_valid),
    )


if __name__ == "__main__":
    prepare_data()
