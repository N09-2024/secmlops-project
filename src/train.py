"""Model training entry point (python -m src.train)."""

from __future__ import annotations

import hashlib
import logging
from pathlib import Path
from typing import Any

import joblib
import pandas as pd
import yaml
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from src.data.schema import load_feature_specs

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger(__name__)


def load_params(params_path: str | Path = "params.yaml") -> dict[str, Any]:
    """Load parameters from params.yaml."""
    with Path(params_path).open("r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def compute_sha256(file_path: str | Path) -> str:
    """Compute hex SHA-256 digest of a file."""
    digest = hashlib.sha256()
    with Path(file_path).open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build_pipeline(
    features_path: str | Path, train_params: dict[str, Any]
) -> Pipeline:
    """Build a full scikit-learn preprocessing + classifier Pipeline."""
    specs = load_feature_specs(features_path)
    cat_cols = [f["name"] for f in specs if f["type"] == "string"]
    num_cols = [f["name"] for f in specs if f["type"] in ("int", "float")]

    numeric_transformer = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
        ]
    )
    categorical_transformer = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="most_frequent")),
            ("encoder", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
        ]
    )

    preprocessor = ColumnTransformer(
        transformers=[
            ("num", numeric_transformer, num_cols),
            ("cat", categorical_transformer, cat_cols),
        ],
        remainder="drop",
    )

    seed = int(train_params["seed"])
    model_type = train_params.get("model_type", "random_forest")

    if model_type == "random_forest":
        clf = RandomForestClassifier(
            n_estimators=int(train_params["n_estimators"]),
            max_depth=int(train_params["max_depth"]),
            class_weight=train_params.get("class_weight", "balanced"),
            random_state=seed,
            n_jobs=-1,
        )
    elif model_type == "hist_gradient_boosting":
        clf = HistGradientBoostingClassifier(
            max_depth=int(train_params["max_depth"]),
            class_weight=train_params.get("class_weight", "balanced"),
            random_state=seed,
        )
    else:
        raise ValueError(f"Unsupported model_type: {model_type}")

    return Pipeline(steps=[("preprocessor", preprocessor), ("classifier", clf)])


def train(params_path: str | Path = "params.yaml") -> None:
    """Train the model pipeline and write model.joblib and model.sha256."""
    params = load_params(params_path)
    data_params = params["data"]
    train_params = params["train"]

    train_csv = Path(data_params["processed_dir"]) / "train.csv"
    if not train_csv.exists():
        raise FileNotFoundError(
            f"Training data not found at {train_csv}. Run 'python -m src.data.prepare' first."
        )

    df = pd.read_csv(train_csv)
    feature_names = [f["name"] for f in load_feature_specs(data_params["features_path"])]
    X_train = df[feature_names]
    y_train = df["target"].astype(int)

    pipeline = build_pipeline(data_params["features_path"], train_params)
    logger.info(
        "Training %s pipeline on %d samples...",
        train_params.get("model_type", "random_forest"),
        len(X_train),
    )
    pipeline.fit(X_train, y_train)

    model_path = Path(train_params["model_path"])
    model_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(pipeline, model_path)

    sha256_hex = compute_sha256(model_path)
    sha_path = Path(train_params["sha256_path"])
    sha_path.write_text(f"{sha256_hex}\n", encoding="utf-8")

    logger.info("Saved model to %s (sha256=%s)", model_path, sha256_hex[:12])


if __name__ == "__main__":
    train()
