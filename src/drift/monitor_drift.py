"""Compare les entrées et prédictions de P3 avec une référence NSL-KDD."""

import argparse
import json
import os
import time
from collections import deque
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from api.config import get_settings
from api.model_loader import load_model
from api.schemas import PredictRequest, load_feature_specs

SPECS = load_feature_specs()
FEATURES = [s["name"] for s in SPECS]
CATEGORIES = [s["name"] for s in SPECS if s["type"] == "string"]


def read_window(path, version, window):
    rows = deque(maxlen=window)
    with path.open(encoding="utf-8") as stream:
        for number, line in enumerate(stream, 1):
            if not line.strip():
                continue
            record = json.loads(line)
            if record["model_version"] != version:
                continue
            prediction = record["prediction"]
            if type(prediction) is not int or prediction not in (0, 1):
                raise ValueError(f"Prédiction invalide à la ligne {number}")
            features = PredictRequest.model_validate(record["features"])
            rows.append({**features.model_dump(exclude={"request_id"}), "prediction": prediction})
    if len(rows) < 50:
        raise ValueError(f"{len(rows)} observations pour {version}, minimum requis 50")
    return pd.DataFrame(rows)


def make_reference(path, model, threshold):
    frame = pd.read_csv(path, usecols=FEATURES)[FEATURES]
    if len(frame) < 50 or frame.isna().any().any():
        raise ValueError("Référence insuffisante ou incomplète")
    probabilities = model.predict_proba(frame)[:, 1]
    frame["prediction"] = [int(round(float(p), 6) >= threshold) for p in probabilities]
    return frame


def main():
    settings = get_settings()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", type=Path, default=Path("data/processed/train.csv"))
    parser.add_argument("--logs", type=Path, default=settings.log_path)
    parser.add_argument("--window", type=int, default=1000)
    parser.add_argument("--output", type=Path, default=Path("reports"))
    parser.add_argument("--watch", action="store_true", help="Analyser les nouveaux logs toutes les minutes")
    args = parser.parse_args()
    if args.window < 50:
        parser.error("La fenêtre doit contenir au moins 50 observations")
    if not args.watch:
        generate(args, settings)
        return
    previous = None
    while True:
        try:
            stamp = args.logs.stat().st_mtime_ns
            if stamp != previous and time.time() - stamp / 1e9 < 3600:
                generate(args, settings)
                previous = stamp
        except (OSError, ValueError, KeyError, TypeError) as exc:
            print(f"Analyse différée ({type(exc).__name__}). Vérifier modèle, référence et logs.", flush=True)
        time.sleep(60)


def generate(args, settings):
    model, version = load_model(settings)
    current = read_window(args.logs, version, args.window)
    reference = make_reference(args.reference, model, settings.threshold)
    report, result = analyze(reference, current)
    result.update(
        created_at=datetime.now(timezone.utc).isoformat(), model_version=version,
        classification_threshold=settings.threshold, reference_rows=len(reference),
        current_rows=len(current), reference_attack_rate=reference.prediction.mean(),
        current_attack_rate=current.prediction.mean(),
    )
    args.output.mkdir(parents=True, exist_ok=True)
    report.save_html(str(args.output / "drift.html"))
    output = args.output / "drift.json"
    temporary = output.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(result, indent=2, allow_nan=False), encoding="utf-8")
    temporary.replace(output)
    print(f"{output} | Data Drift = {result['data_drift']} | Prediction Drift = {result['prediction_drift']}")


def analyze(reference, current):
    os.environ.setdefault("DO_NOT_TRACK", "1")
    from evidently.legacy.metrics import ColumnDriftMetric, DataDriftTable, DatasetDriftMetric
    from evidently.legacy.pipeline.column_mapping import ColumnMapping
    from evidently.legacy.report import Report

    columns = [name for name in reference if name != "prediction"]
    mapping = ColumnMapping(
        target=None, prediction=None,
        categorical_features=[c for c in columns if c in CATEGORIES] + ["prediction"],
        numerical_features=[c for c in columns if c not in CATEGORIES],
    )
    method = "jensenshannon"
    threshold, share = 0.1, 0.5
    options = dict(columns=columns, stattest=method, stattest_threshold=threshold)
    report = Report(metrics=[
        DatasetDriftMetric(drift_share=share, **options),
        ColumnDriftMetric(column_name="prediction", stattest=method, stattest_threshold=threshold),
        DataDriftTable(**options),
    ])
    report.run(reference_data=reference, current_data=current, column_mapping=mapping)
    dataset, prediction, table = [m["result"] for m in report.as_dict()["metrics"]]
    data_flag = bool(dataset["dataset_drift"])
    pred_flag = bool(prediction["drift_detected"])
    scores = table["drift_by_columns"]
    return report, {
        "drift_detected": data_flag or pred_flag,
        "data_drift": data_flag,
        "prediction_drift": pred_flag,
        "method": method,
        "distance_threshold": threshold,
        "share_threshold": share,
        "prediction_score": prediction["drift_score"],
        "drifted_features": [c for c in columns if scores[c]["drift_detected"]],
        "feature_scores": {c: scores[c]["drift_score"] for c in columns},
    }


if __name__ == "__main__":
    main()
