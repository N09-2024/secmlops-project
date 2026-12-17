"""Métriques Prometheus exposées par l'API (contrat P3 -> P4)."""

from __future__ import annotations

from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

PREDICT_REQUESTS_TOTAL = Counter(
    "predict_requests_total",
    "Nombre total de requêtes reçues sur POST /predict",
    ["status"],
)

PREDICT_LATENCY_SECONDS = Histogram(
    "predict_latency_seconds",
    "Latence des prédictions sur POST /predict en secondes",
)

PREDICTION_CLASS_TOTAL = Counter(
    "prediction_class_total",
    "Nombre total de prédictions effectuées par classe",
    ["label"],
)

__all__ = [
    "CONTENT_TYPE_LATEST",
    "PREDICT_LATENCY_SECONDS",
    "PREDICT_REQUESTS_TOTAL",
    "PREDICTION_CLASS_TOTAL",
    "generate_latest",
]
