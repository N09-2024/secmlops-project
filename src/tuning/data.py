"""Chargement des données pour le tuning.

Contrat avec P1 : `load_train_val()` ne renvoie JAMAIS le jeu de test.
Le test n'est lu que par `load_test()`, une seule fois, pour l'évaluation finale.
Lit `data/processed/{train,test}.csv` générés par `src.data.prepare` (colonne `target`)
et découpe une validation stratifiée depuis `train.csv`. À défaut, replie sur `data/splits/`
ou sur des données synthétiques provisoires (`data_source=synthetic`).
"""

from __future__ import annotations

import os
import warnings

import pandas as pd
from sklearn.datasets import make_classification
from sklearn.model_selection import train_test_split

from src.registry.common import ROOT, load_params

SPLITS = ROOT / "data" / "splits"


def _data_cfg() -> dict:
    return load_params("data", {
        "processed_dir": "data/processed",
        "test_size": 0.2,
        "seed": 42,
        "target": "target",
    })


def _processed_dir():
    return ROOT / _data_cfg()["processed_dir"]


def _have_processed() -> bool:
    proc = _processed_dir()
    return (proc / "train.csv").exists() and (proc / "test.csv").exists()


def _have_real_splits() -> bool:
    return all((SPLITS / f"{n}.csv").exists() for n in ("train", "validation", "test"))


def _synthetic(seed: int = 7):
    """Données provisoires déséquilibrées (80 % normal / 20 % attaque)."""
    X, y = make_classification(
        n_samples=4000, n_features=12, n_informative=6, weights=[0.8, 0.2],
        flip_y=0.03, class_sep=0.8, random_state=seed,
    )
    X = pd.DataFrame(X, columns=[f"f{i}" for i in range(X.shape[1])])
    y = pd.Series(y, name="target")
    X_dev, X_te, y_dev, y_te = train_test_split(X, y, test_size=0.2, stratify=y, random_state=seed)
    X_tr, X_va, y_tr, y_va = train_test_split(X_dev, y_dev, test_size=0.25, stratify=y_dev, random_state=seed)
    return (X_tr, y_tr), (X_va, y_va), (X_te, y_te)


def _read_csv(path, preferred_target: str):
    df = pd.read_csv(path)
    target = preferred_target if preferred_target in df.columns else "label"
    return df.drop(columns=[target]), df[target].astype(int)


def load_train_val():
    """Retourne ((X_train, y_train), (X_val, y_val), data_source)."""
    if os.getenv("P2_USE_SYNTHETIC") == "1":
        train, val, _ = _synthetic()
        return train, val, "synthetic"
    cfg = _data_cfg()
    if _have_processed():
        X, y = _read_csv(_processed_dir() / "train.csv", cfg["target"])
        X_tr, X_va, y_tr, y_va = train_test_split(
            X, y, test_size=float(cfg["test_size"]), stratify=y, random_state=int(cfg["seed"]),
        )
        return (X_tr, y_tr), (X_va, y_va), "p1_processed"
    if _have_real_splits():
        return _read_csv(SPLITS / "train.csv", cfg["target"]), _read_csv(SPLITS / "validation.csv", cfg["target"]), "p1_splits"
    warnings.warn("data/processed absent : données synthétiques provisoires utilisées.")
    train, val, _ = _synthetic()
    return train, val, "synthetic"


def load_test():
    """Jeu de test, réservé à l'évaluation finale du modèle retenu."""
    if os.getenv("P2_USE_SYNTHETIC") == "1":
        return _synthetic()[2]
    cfg = _data_cfg()
    if _have_processed():
        return _read_csv(_processed_dir() / "test.csv", cfg["target"])
    if _have_real_splits():
        return _read_csv(SPLITS / "test.csv", cfg["target"])
    return _synthetic()[2]
