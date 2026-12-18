"""Constantes et outils partagés par les scripts du registre (P2)."""

from __future__ import annotations

import hashlib
import os
import tempfile
from pathlib import Path

import mlflow
import yaml
from mlflow.tracking import MlflowClient

ROOT = Path(__file__).resolve().parents[2]

# --- Contrat fixé avec l'équipe (docs/contracts.md) -------------------------
MODEL_NAME = "secmlops_nids"
EXPERIMENT = "secmlops"
ALIAS_CHAMPION = "champion"
ALIAS_CHALLENGER = "challenger"

TUNING_DEFAULTS = {
    "n_trials": 20,
    "timeout_s": 300,
    "seed": 42,
    "f1_floor": 0.50,
}
PROMOTION_DEFAULTS = {
    "min_recall": 0.60,       # seuils du tout premier champion
    "min_f1": 0.60,
    "min_recall_gain": 0.0,   # le recall doit dépasser celui du champion de plus que ça
    "f1_tolerance": 0.02,     # baisse de F1 acceptée par rapport au champion
}


def tracking_uri() -> str:
    return os.getenv("MLFLOW_TRACKING_URI", "http://127.0.0.1:5000")


def get_client() -> MlflowClient:
    mlflow.set_tracking_uri(tracking_uri())
    return MlflowClient()


def ensure_experiment() -> None:
    """Sélectionne l'expérience ; MLFLOW_ARTIFACT_ROOT sert aux tests locaux."""
    mlflow.set_tracking_uri(tracking_uri())
    root = os.getenv("MLFLOW_ARTIFACT_ROOT")
    if root and mlflow.get_experiment_by_name(EXPERIMENT) is None:
        # Windows : "c:\\..." serait lu comme le schéma "c", d'où l'URI file:///
        if "://" not in root:
            root = Path(root).resolve().as_uri()
        mlflow.create_experiment(EXPERIMENT, artifact_location=root)
    mlflow.set_experiment(EXPERIMENT)


def load_params(section: str, defaults: dict | None = None) -> dict:
    """Lit une section de params.yaml (une section par personne)."""
    path = Path(os.getenv("PARAMS_FILE", ROOT / "params.yaml"))
    data = yaml.safe_load(path.read_text(encoding="utf-8")) if path.exists() else {}
    return {**(defaults or {}), **((data or {}).get(section) or {})}


def sha256_file(path: str | Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def hash_of_run_model(run_id: str) -> str:
    """Télécharge le modèle tel que servi par l'API et calcule son SHA-256."""
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(mlflow.artifacts.download_artifacts(
            artifact_uri=f"runs:/{run_id}/model", dst_path=tmp
        ))
        # MLflow 3 utilise skops par défaut. P2 conserve aussi des modèles cloudpickle.
        metadata = yaml.safe_load((folder / "MLmodel").read_text(encoding="utf-8"))
        filename = metadata["flavors"]["sklearn"]["pickled_model"]
        if filename not in {"model.pkl", "model.skops"}:
            raise ValueError("Nom d’artefact sklearn inattendu")
        return sha256_file(folder / filename)
