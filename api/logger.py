"""Journalisation des prédictions au format JSONL (contrat P3 -> P4)."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def log_prediction(
    log_path: Path,
    *,
    request_id: str,
    model_version: str,
    features: dict[str, Any],
    prediction: int,
    probability: float,
    latency_ms: float,
) -> None:
    """Ajoute une ligne JSONL conforme à docs/contracts.md."""
    log_path.parent.mkdir(parents=True, exist_ok=True)
    entry = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "request_id": request_id,
        "model_version": model_version,
        "features": features,
        "prediction": prediction,
        "probability": probability,
        "latency_ms": latency_ms,
    }
    with log_path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry, ensure_ascii=False) + "\n")
