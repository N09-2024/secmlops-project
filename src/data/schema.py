"""Pandera validation schema built from docs/features.json."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd
import pandera as pa


def load_feature_specs(features_path: str | Path) -> list[dict[str, Any]]:
    """Load feature specifications from JSON."""
    with Path(features_path).open("r", encoding="utf-8") as f:
        return json.load(f)


def build_schema(
    features_path: str | Path, include_target: bool = True
) -> pa.DataFrameSchema:
    """Build a Pandera DataFrameSchema matching docs/features.json."""
    specs = load_feature_specs(features_path)
    columns: dict[str, pa.Column] = {}

    for feat in specs:
        name = feat["name"]
        ftype = feat["type"]
        if ftype == "string":
            columns[name] = pa.Column(
                str,
                checks=pa.Check.isin(feat["allowed_values"]),
                nullable=False,
                coerce=True,
            )
        elif ftype == "int":
            columns[name] = pa.Column(
                int,
                checks=[
                    pa.Check.greater_than_or_equal_to(feat["min"]),
                    pa.Check.less_than_or_equal_to(feat["max"]),
                ],
                nullable=False,
                coerce=True,
            )
        elif ftype == "float":
            columns[name] = pa.Column(
                float,
                checks=[
                    pa.Check.greater_than_or_equal_to(feat["min"]),
                    pa.Check.less_than_or_equal_to(feat["max"]),
                ],
                nullable=False,
                coerce=True,
            )
        else:
            raise ValueError(f"Unsupported feature type: {ftype} for {name}")

    if include_target:
        columns["target"] = pa.Column(
            int,
            checks=pa.Check.isin([0, 1]),
            nullable=False,
            coerce=True,
        )

    return pa.DataFrameSchema(columns, strict=True, coerce=True)


def validate_dataframe(
    df: pd.DataFrame, features_path: str | Path, include_target: bool = True
) -> pd.DataFrame:
    """Validate a DataFrame against the feature schema."""
    schema = build_schema(features_path, include_target=include_target)
    return schema.validate(df, lazy=True)
