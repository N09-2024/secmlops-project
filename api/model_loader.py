"""Chargement sécurisé du modèle (source locale ou registre MLflow)."""

from __future__ import annotations

import hashlib
import hmac
from pathlib import Path
from typing import Any

import joblib

from api.config import Settings


def compute_sha256(file_path: Path) -> str:
    """Calcule l'empreinte SHA-256 hexadécimale d'un fichier."""
    digest = hashlib.sha256()
    with file_path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_local_sha256(model_path: Path, sha_path: Path) -> str:
    """Vérifie le hash SHA-256 du modèle local avant son chargement."""
    if not model_path.exists():
        raise FileNotFoundError(f"Modèle local introuvable : {model_path}")
    if not sha_path.exists():
        raise FileNotFoundError(f"Fichier SHA-256 introuvable : {sha_path}")

    expected_lines = sha_path.read_text(encoding="utf-8").strip().splitlines()
    if not expected_lines:
        raise ValueError(f"Fichier SHA-256 vide : {sha_path}")
    expected_sha = expected_lines[0].strip()
    actual_sha = compute_sha256(model_path)

    if not hmac.compare_digest(expected_sha, actual_sha):
        raise ValueError(
            f"SHA-256 invalide pour {model_path} : attendu {expected_sha}, obtenu {actual_sha}"
        )
    return actual_sha


def load_model(settings: Settings) -> tuple[Any, str]:
    """Charge le pipeline scikit-learn selon MODEL_SOURCE ('local' ou 'mlflow')."""
    source = settings.model_source

    if source == "local":
        sha256_hex = verify_local_sha256(settings.model_path, settings.sha256_path)
        model = joblib.load(settings.model_path)
        return model, f"local-{sha256_hex[:12]}"

    if source == "mlflow":
        import mlflow
        import mlflow.sklearn
        from mlflow.tracking import MlflowClient

        mlflow.set_tracking_uri(settings.mlflow_tracking_uri)
        client = MlflowClient(tracking_uri=settings.mlflow_tracking_uri)
        mv = client.get_model_version_by_alias(
            settings.mlflow_model_name, settings.mlflow_alias
        )
        model_uri = f"models:/{settings.mlflow_model_name}@{settings.mlflow_alias}"
        model = mlflow.sklearn.load_model(model_uri)
        return model, f"v{mv.version}"

    raise ValueError(f"MODEL_SOURCE non supporté : {source!r} (attendu 'local' ou 'mlflow')")
