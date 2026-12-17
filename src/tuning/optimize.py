"""Recherche d'hyperparamètres avec Optuna, tracée dans MLflow.

Déroulé : étude Optuna (un run MLflow enfant par essai) -> meilleur jeu de
réglages -> entraînement final sur le train -> évaluation sur le test (une fois)
-> enregistrement dans le registre comme 'challenger', avec le hash du modèle.

Sécurité : optimisation sur la validation uniquement ; essais et durée bornés ;
espace de recherche écrit en dur ; graine fixe pour la reproductibilité.
"""

from __future__ import annotations

import argparse
import importlib
import json
from datetime import datetime, timezone

import mlflow
import mlflow.sklearn
import optuna
import sklearn
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from src.registry.audit import log_audit
from src.registry.common import (
    ALIAS_CHALLENGER, MODEL_NAME, ROOT, TUNING_DEFAULTS, ensure_experiment,
    get_client, hash_of_run_model, load_params,
)
from src.tuning.data import load_test, load_train_val

optuna.logging.set_verbosity(optuna.logging.WARNING)
BEST_PARAMS_PATH = ROOT / "reports" / "best_params.json"


def _available_models() -> list[str]:
    models = ["random_forest", "hist_gradient_boosting", "logistic_regression"]
    if importlib.util.find_spec("xgboost") is not None:
        models.append("xgboost")
    return models


def _suggest_params(trial: optuna.Trial, model_types: list[str]) -> dict:
    """Espace de recherche borné par type de modèle (préfixé pour Optuna)."""
    model_type = trial.suggest_categorical("model_type", model_types)
    if model_type == "random_forest":
        return {
            "model_type": model_type,
            "rf_n_estimators": trial.suggest_int("rf_n_estimators", 20, 150),
            "rf_max_depth": trial.suggest_int("rf_max_depth", 3, 20),
            "rf_min_samples_leaf": trial.suggest_int("rf_min_samples_leaf", 1, 10),
            "rf_class_weight": trial.suggest_categorical("rf_class_weight", ["balanced", None]),
        }
    if model_type == "hist_gradient_boosting":
        return {
            "model_type": model_type,
            "hgb_max_depth": trial.suggest_int("hgb_max_depth", 3, 15),
            "hgb_learning_rate": trial.suggest_float("hgb_learning_rate", 0.03, 0.3, log=True),
            "hgb_max_iter": trial.suggest_int("hgb_max_iter", 50, 200),
            "hgb_min_samples_leaf": trial.suggest_int("hgb_min_samples_leaf", 10, 50),
            "hgb_class_weight": trial.suggest_categorical("hgb_class_weight", ["balanced", None]),
        }
    if model_type == "logistic_regression":
        return {
            "model_type": model_type,
            "lr_c": trial.suggest_float("lr_c", 0.01, 10.0, log=True),
            "lr_class_weight": trial.suggest_categorical("lr_class_weight", ["balanced", None]),
        }
    if model_type == "xgboost":
        return {
            "model_type": model_type,
            "xgb_n_estimators": trial.suggest_int("xgb_n_estimators", 30, 150),
            "xgb_max_depth": trial.suggest_int("xgb_max_depth", 3, 10),
            "xgb_learning_rate": trial.suggest_float("xgb_learning_rate", 0.03, 0.3, log=True),
            "xgb_subsample": trial.suggest_float("xgb_subsample", 0.7, 1.0),
        }
    raise ValueError(f"Modèle inconnu : {model_type}")


def _build_classifier(hp: dict, seed: int):
    model_type = hp.get("model_type", "random_forest")
    if model_type == "random_forest":
        return RandomForestClassifier(
            n_estimators=hp["rf_n_estimators"],
            max_depth=hp["rf_max_depth"],
            min_samples_leaf=hp["rf_min_samples_leaf"],
            class_weight=hp["rf_class_weight"],
            random_state=seed,
            n_jobs=1,
        )
    if model_type == "hist_gradient_boosting":
        return HistGradientBoostingClassifier(
            max_depth=hp["hgb_max_depth"],
            learning_rate=hp["hgb_learning_rate"],
            max_iter=hp["hgb_max_iter"],
            min_samples_leaf=hp["hgb_min_samples_leaf"],
            class_weight=hp["hgb_class_weight"],
            random_state=seed,
        )
    if model_type == "logistic_regression":
        return LogisticRegression(
            C=hp["lr_c"],
            class_weight=hp["lr_class_weight"],
            max_iter=1000,
            random_state=seed,
        )
    if model_type == "xgboost":
        xgb = importlib.import_module("xgboost")
        return xgb.XGBClassifier(
            n_estimators=hp["xgb_n_estimators"],
            max_depth=hp["xgb_max_depth"],
            learning_rate=hp["xgb_learning_rate"],
            subsample=hp["xgb_subsample"],
            eval_metric="logloss",
            random_state=seed,
            n_jobs=1,
        )
    raise ValueError(f"Modèle inconnu : {model_type}")


def build_pipeline(X, hp: dict, seed: int) -> Pipeline:
    numeric = X.select_dtypes(include="number").columns.tolist()
    categorical = [c for c in X.columns if c not in numeric]
    prep = ColumnTransformer([
        ("num", Pipeline([
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
        ]), numeric),
        ("cat", Pipeline([
            ("imputer", SimpleImputer(strategy="most_frequent")),
            ("encoder", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
        ]), categorical),
    ])
    return Pipeline([("preprocessor", prep), ("classifier", _build_classifier(hp, seed))])


def scores(pipe, X, y, prefix: str, threshold: float = 0.5) -> dict:
    probs = pipe.predict_proba(X)[:, 1]
    pred = (probs >= threshold).astype(int)
    return {
        f"{prefix}_recall": float(recall_score(y, pred, zero_division=0)),
        f"{prefix}_precision": float(precision_score(y, pred, zero_division=0)),
        f"{prefix}_f1": float(f1_score(y, pred, zero_division=0)),
        f"{prefix}_accuracy": float(accuracy_score(y, pred)),
    }


def make_objective(train, val, seed: int, f1_floor: float, threshold: float, model_types: list[str]):
    (X_tr, y_tr), (X_va, y_va) = train, val

    def objective(trial: optuna.Trial) -> float:
        hp = _suggest_params(trial, model_types)
        with mlflow.start_run(run_name=f"trial-{trial.number}", nested=True):
            pipe = build_pipeline(X_tr, hp, seed).fit(X_tr, y_tr)
            val_metrics = scores(pipe, X_va, y_va, "val", threshold)
            # Objectif : maximiser le recall (attaque) tant que le F1 reste acceptable.
            score = (
                val_metrics["val_recall"]
                if val_metrics["val_f1"] >= f1_floor
                else val_metrics["val_recall"] - 1.0
            )
            mlflow.log_params(hp)
            mlflow.log_metrics({**val_metrics, "objective": score})
        return score

    return objective


def main(n_trials=None, timeout=None, seed=None, register: bool = True) -> dict:
    cfg = load_params("tuning", TUNING_DEFAULTS)
    train_cfg = load_params("train", {"threshold": 0.5})
    n_trials = n_trials or int(cfg["n_trials"])
    timeout = timeout or int(cfg["timeout_s"])
    seed = int(cfg["seed"] if seed is None else seed)
    f1_floor = float(cfg["f1_floor"])
    threshold = float(train_cfg.get("threshold", 0.5))
    model_types = list(cfg.get("model_types") or _available_models())

    ensure_experiment()
    train, val, source = load_train_val()
    study = optuna.create_study(direction="maximize", sampler=optuna.samplers.TPESampler(seed=seed))
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")

    with mlflow.start_run(run_name=f"study-{stamp}") as parent:
        mlflow.log_params({
            "seed": seed, "n_trials": n_trials, "timeout_s": timeout,
            "f1_floor": f1_floor, "threshold": threshold,
            "model_types": ",".join(model_types),
            "sklearn_version": sklearn.__version__,
        })
        mlflow.set_tag("data_source", source)
        study.optimize(
            make_objective(train, val, seed, f1_floor, threshold, model_types),
            n_trials=n_trials, timeout=timeout,
        )

        best = study.best_trial
        if best.value < 0:
            raise RuntimeError(f"Aucun essai ne respecte le plancher F1 ({f1_floor}).")
        best_params = dict(best.params)

        # Entraînement final sur le train seul ; le test n'est lu qu'ici.
        (X_tr, y_tr), (X_va, y_va) = train, val
        pipe = build_pipeline(X_tr, best_params, seed).fit(X_tr, y_tr)
        X_te, y_te = load_test()
        metrics = {
            **scores(pipe, X_va, y_va, "val", threshold),
            **scores(pipe, X_te, y_te, "test", threshold),
        }

        BEST_PARAMS_PATH.parent.mkdir(parents=True, exist_ok=True)
        BEST_PARAMS_PATH.write_text(json.dumps(
            {"params": best_params, "seed": seed, "threshold": threshold,
             "val_recall": metrics["val_recall"], "val_f1": metrics["val_f1"],
             "study_run_id": parent.info.run_id, "data_source": source},
            indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

        result = {"best_params": best_params, "metrics": metrics, "version": None}
        with mlflow.start_run(run_name="final-model", nested=True) as final:
            mlflow.log_params({f"best_{k}": v for k, v in best_params.items()})
            mlflow.log_metrics(metrics)
            mlflow.set_tag("data_source", source)
            mlflow.set_tag("model_type", best_params["model_type"])
            info = mlflow.sklearn.log_model(
                pipe, artifact_path="model", serialization_format="cloudpickle",
                registered_model_name=MODEL_NAME if register else None,
            )
            if register:
                version = info.registered_model_version
                digest = hash_of_run_model(final.info.run_id)
                client = get_client()
                client.set_model_version_tag(MODEL_NAME, version, "model_sha256", digest)
                client.set_model_version_tag(MODEL_NAME, version, "data_source", source)
                client.set_model_version_tag(MODEL_NAME, version, "model_type", best_params["model_type"])
                client.set_registered_model_alias(MODEL_NAME, ALIAS_CHALLENGER, str(version))
                log_audit("register", "registered", version=version, run_id=final.info.run_id,
                          model_sha256=digest, metrics={k: metrics[k] for k in ("test_recall", "test_f1")},
                          reason=f"challenger {best_params['model_type']} issu de {len(study.trials)} essais Optuna")
                result["version"] = int(version)
                print(f"[OK] {MODEL_NAME} v{version} ({best_params['model_type']}) enregistré comme '{ALIAS_CHALLENGER}' "
                      f"(test recall={metrics['test_recall']:.3f}, F1={metrics['test_f1']:.3f})")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--n-trials", type=int)
    parser.add_argument("--timeout", type=int, help="secondes")
    parser.add_argument("--seed", type=int)
    parser.add_argument("--no-register", action="store_true")
    a = parser.parse_args()
    main(a.n_trials, a.timeout, a.seed, register=not a.no_register)
