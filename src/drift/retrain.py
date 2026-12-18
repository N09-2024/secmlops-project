"""Réentraîner P1, enregistrer et vérifier un candidat P2 sans promotion."""

import argparse
import json
import math
import os
import sys
import tempfile
import time
from pathlib import Path

import httpx
import joblib
import mlflow
import mlflow.sklearn
import yaml

from src.data.prepare import prepare_data
from src.evaluate import evaluate
from src.registry import common
from src.registry.audit import log_audit
from src.registry.promote import decide
from src.registry.verify_model import verify_version
from src.train import skops_types_for_training, train


def active_episode(alerts):
    """Une alerte persistante conserve le même instant de début."""
    return sorted(
        (alert["labels"]["alertname"], alert["activeAt"])
        for alert in alerts
        if alert["state"] == "firing"
        and alert["labels"].get("job") == "drift"
        and alert["labels"]["alertname"] in {"DataDrift", "PredictionDrift"}
    )


def fit(work, params):
    params["data"].update(processed_dir=str(work / "processed"), use_simulated=False)
    model = work / "model.joblib"
    params["train"].update(
        model_path=str(model), sha256_path=str(work / "model.sha256"),
        metrics_path=str(work / "metrics.json"), mlflow_logging=False,
    )
    config = work / "params.yaml"
    config.write_text(yaml.safe_dump(params), encoding="utf-8")
    prepare_data(config)
    train(config)
    metrics = evaluate(config)
    return joblib.load(model), metrics


def retrain(output, trigger):
    output = output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    # Ne jamais hériter du serveur MLflow ou du journal d'audit de l'équipe.
    os.environ["USE_SIMULATED"] = "false"
    os.environ["AUDIT_LOG"] = str(output / "audit.jsonl")
    os.environ["MLFLOW_TRACKING_URI"] = os.getenv("P4_MLFLOW_TRACKING_URI") or (
        "sqlite:///" + (output / "registry.db").as_posix()
    )
    os.environ.pop("MLFLOW_ARTIFACT_ROOT", None)
    if not os.getenv("P4_MLFLOW_TRACKING_URI"):
        os.environ["MLFLOW_ARTIFACT_ROOT"] = (output / "artifacts").as_uri()
    params = yaml.safe_load(Path("params.yaml").read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory(dir=output) as directory:
        pipeline, metrics = fit(Path(directory), params)
    scores = {"test_" + k: metrics[k] for k in ("accuracy", "precision", "recall", "f1")}
    if not all(math.isfinite(v) and 0 <= v <= 1 for v in scores.values()):
        raise ValueError("Métriques invalides")
    common.ensure_experiment()
    client = common.get_client()
    name = common.MODEL_NAME
    with mlflow.start_run(run_name="p4-retrain") as run:
        run_id = run.info.run_id
        mlflow.log_metrics(scores)
        mlflow.log_params({k: params["train"][k] for k in (
            "model_type", "seed", "n_estimators", "max_depth", "class_weight", "threshold"
        )})
        mlflow.set_tags({"trigger": trigger, "p1_sha256": metrics["model_sha256"],
                         "data_source": "NSL_Dataset", "commit": os.getenv("GITHUB_SHA", "local")})
        mlflow.log_artifact("NSL_Dataset.dvc")
        info = mlflow.sklearn.log_model(
            pipeline, artifact_path="model", registered_model_name=name,
            serialization_format="skops",
            skops_trusted_types=skops_types_for_training(params["train"]["model_type"]),
            pip_requirements=["scikit-learn==1.6.1", "pandas==2.2.3", "numpy==2.1.3", "skops==0.16.0"],
        )
        version = str(info.registered_model_version)
        digest = common.hash_of_run_model(run_id)
        client.set_model_version_tag(name, version, "model_sha256", digest)
        ok, message, _ = verify_version(client, version)
        if not ok:
            raise RuntimeError(message)
        champion = client.get_registered_model(name).aliases.get(common.ALIAS_CHAMPION)
        baseline = None
        if champion:
            current = client.get_model_version(name, champion)
            baseline = client.get_run(current.run_id).data.metrics
        rules = {**common.PROMOTION_DEFAULTS, **params.get("promotion", {})}
        eligible, reason = decide(scores, baseline, rules)
        if eligible:
            client.set_registered_model_alias(name, "p4-challenger", version)
        mlflow.set_tag("p4_eligible", str(eligible))
        log_audit("register", "eligible" if eligible else "refused", version=version,
                  run_id=run_id, model_sha256=digest, metrics=scores, reason=reason)
        result = dict(trigger=trigger, run_id=run_id, version=version, scores=scores,
                      model_sha256=digest, champion=champion, eligible=eligible,
                      reason=reason, promoted=False)
    # Ne publier le résultat qu'après la clôture du run MLflow.
    content = json.dumps(result, indent=2, ensure_ascii=False)
    (output / "result.json").write_text(content, encoding="utf-8")
    print(content)


def check_alerts(output):
    response = httpx.get("http://127.0.0.1:9090/api/v1/alerts", trust_env=False, timeout=10)
    response.raise_for_status()
    episode = active_episode(response.json()["data"]["alerts"])
    marker = output / "episode.json"
    seen = json.loads(marker.read_text(encoding="utf-8")) if marker.exists() else {}
    if not any(seen.get(name) != start for name, start in episode):
        print("Aucune nouvelle alerte de dérive active.")
        return
    retrain(output, "alert")
    seen.update(episode)
    marker.write_text(json.dumps(seen), encoding="utf-8")


def main():
    # MLflow affiche des emoji avant de clôturer un run HTTP, même sur CP1252.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="backslashreplace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trigger", choices=["manual", "schedule", "alert"], default="manual")
    parser.add_argument("--output", type=Path, default=Path("reports/retrain"))
    parser.add_argument("--watch", action="store_true", help="Interroger Prometheus chaque minute")
    args = parser.parse_args()
    if args.watch and args.trigger != "alert":
        parser.error("--watch nécessite --trigger alert")
    if args.trigger != "alert":
        retrain(args.output, args.trigger)
        return
    if not args.watch:
        check_alerts(args.output)
        return
    while True:
        try:
            check_alerts(args.output)
        except httpx.HTTPError:
            print("Prometheus indisponible, nouvel essai dans une minute.", flush=True)
        time.sleep(60)


if __name__ == "__main__":
    main()
