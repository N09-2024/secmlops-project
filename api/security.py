"""Authentification par en-tête X-API-Key."""

from __future__ import annotations

import hmac

from fastapi import Header, HTTPException, status

from api.config import get_settings


def verify_api_key(x_api_key: str | None = Header(default=None, alias="X-API-Key")) -> str:
    """Valide l'en-tête X-API-Key par rapport à la variable API_TOKEN."""
    expected_token = get_settings().api_token
    if not expected_token or not x_api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid API key",
        )
    if not hmac.compare_digest(x_api_key, expected_token):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid API key",
        )
    return x_api_key
