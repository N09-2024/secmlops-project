"""Schémas Pydantic construits dynamiquement depuis docs/features.json."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, create_model

from api.config import get_settings


def load_feature_specs(features_path: Path | None = None) -> list[dict[str, Any]]:
    """Charge la spécification des 41 features depuis docs/features.json."""
    path = features_path or get_settings().features_path
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def build_predict_request_model(features_path: Path | None = None) -> type[BaseModel]:
    """Génère le modèle Pydantic PredictRequest à partir de docs/features.json."""
    specs = load_feature_specs(features_path)
    fields: dict[str, Any] = {}

    for spec in specs:
        name = spec["name"]
        ftype = spec["type"]
        if ftype == "int":
            fields[name] = (
                int,
                Field(..., ge=int(spec["min"]), le=int(spec["max"])),
            )
        elif ftype == "float":
            fields[name] = (
                float,
                Field(..., ge=float(spec["min"]), le=float(spec["max"])),
            )
        elif ftype == "string":
            allowed = tuple(spec["allowed_values"])
            literal_type = Literal.__getitem__(allowed)
            fields[name] = (literal_type, Field(...))
        else:
            raise ValueError(f"Type de feature non supporté : {ftype} ({name})")

    fields["request_id"] = (str | None, Field(default=None))

    return create_model(
        "PredictRequest",
        __config__=ConfigDict(extra="forbid"),
        **fields,
    )


PredictRequest = build_predict_request_model()


class PredictResponse(BaseModel):
    """Réponse normalisée de POST /predict."""

    request_id: str
    prediction: int
    label: Literal["normal", "attack"]
    probability: float
    model_version: str
    latency_ms: float
