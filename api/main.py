"""Point d'entrée de l'API FastAPI SecMLOps NIDS."""

from __future__ import annotations

import logging
import time
import uuid
from contextlib import asynccontextmanager

import pandas as pd
from fastapi import Depends, FastAPI, HTTPException, Request, Response, status

from api.config import get_settings
from api.logger import log_prediction
from api.metrics import (
    CONTENT_TYPE_LATEST,
    PREDICT_LATENCY_SECONDS,
    PREDICT_REQUESTS_TOTAL,
    PREDICTION_CLASS_TOTAL,
    generate_latest,
)
from api.model_loader import load_model
from api.schemas import PredictRequest, PredictResponse, load_feature_specs
from api.security import verify_api_key

logger = logging.getLogger(__name__)


def _ordered_feature_names() -> list[str]:
    return [spec["name"] for spec in load_feature_specs(get_settings().features_path)]


@asynccontextmanager
async def lifespan(application: FastAPI):
    """Charge le modèle au démarrage sans bloquer /health en cas d'indisponibilité."""
    application.state.model = None
    application.state.model_version = None
    application.state.feature_names = _ordered_feature_names()

    settings = get_settings()
    try:
        model, version = load_model(settings)
        application.state.model = model
        application.state.model_version = version
        logger.info("Modèle chargé (%s, version=%s)", settings.model_source, version)
    except Exception as exc:
        logger.warning("Impossible de charger le modèle au démarrage : %s", exc)
    yield


app = FastAPI(
    title="SecMLOps NIDS API",
    version="0.1.0",
    description="API de détection d'intrusions réseau (NSL-KDD)",
    lifespan=lifespan,
)


@app.middleware("http")
async def count_predict_requests(request: Request, call_next):
    """Comptabilise toutes les requêtes /predict (succès et erreurs) par code HTTP."""
    response = await call_next(request)
    if request.url.path == "/predict" and request.method == "POST":
        PREDICT_REQUESTS_TOTAL.labels(status=str(response.status_code)).inc()
    return response


@app.get("/health")
def health() -> dict[str, str]:
    """Vérifie que le processus API est vivant."""
    return {"status": "ok"}


@app.get("/ready")
def ready() -> dict[str, str]:
    """Vérifie que le modèle est chargé et prêt à servir."""
    if getattr(app.state, "model", None) is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Model not loaded",
        )
    return {
        "status": "ready",
        "model_version": str(getattr(app.state, "model_version", "unknown")),
    }


@app.get("/metrics")
def metrics() -> Response:
    """Expose les métriques au format Prometheus."""
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.post("/predict", response_model=PredictResponse)
def predict(
    payload: PredictRequest,
    _api_key: str = Depends(verify_api_key),
) -> PredictResponse:
    """Exécute la prédiction, journalise la requête et met à jour les métriques."""
    model = getattr(app.state, "model", None)
    if model is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Model not loaded",
        )

    settings = get_settings()
    feature_names = getattr(app.state, "feature_names", None) or _ordered_feature_names()
    raw_payload = payload.model_dump()
    request_id = raw_payload.pop("request_id") or str(uuid.uuid4())
    ordered_features = {name: raw_payload[name] for name in feature_names}

    start = time.perf_counter()
    df = pd.DataFrame([ordered_features], columns=feature_names)
    probability = round(float(model.predict_proba(df)[0, 1]), 6)
    elapsed_s = time.perf_counter() - start
    latency_ms = round(elapsed_s * 1000.0, 3)

    prediction = 1 if probability >= settings.threshold else 0
    label = "attack" if prediction == 1 else "normal"
    model_version = str(getattr(app.state, "model_version", "unknown"))

    PREDICT_LATENCY_SECONDS.observe(elapsed_s)
    PREDICTION_CLASS_TOTAL.labels(label=label).inc()

    log_prediction(
        settings.log_path,
        request_id=request_id,
        model_version=model_version,
        features=ordered_features,
        prediction=prediction,
        probability=probability,
        latency_ms=latency_ms,
    )

    return PredictResponse(
        request_id=request_id,
        prediction=prediction,
        label=label,
        probability=probability,
        model_version=model_version,
        latency_ms=latency_ms,
    )
