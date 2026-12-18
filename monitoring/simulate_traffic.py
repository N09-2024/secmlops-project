"""Envoie des observations NSL-KDD à l'API locale de P3."""

import argparse
import os
import time
from collections import Counter
from pathlib import Path
from uuid import uuid4

import httpx
import pandas as pd

from api.schemas import PredictRequest, PredictResponse
from src.data.prepare import generate_simulated_dataset

FEATURES = Path(__file__).resolve().parents[1] / "docs/features.json"


def samples(count, seed, csv=None, drift=False):
    if csv is None:
        frame = generate_simulated_dataset(FEATURES, count, seed)
    else:
        frame = pd.read_csv(csv).sample(n=count, replace=True, random_state=seed)
    if drift:
        # Scénario contrôlé de dérive d'une variable, sans trafic réseau réel.
        frame["protocol_type"] = "udp"
    for row in frame.drop(columns="target", errors="ignore").to_dict("records"):
        row["request_id"] = f"p4-{uuid4()}"
        yield PredictRequest.model_validate(row).model_dump()


def send(client, rows, interval):
    totals = Counter()
    for index, row in enumerate(rows):
        if index:
            time.sleep(interval)
        response = client.post("/predict", json=row)
        response.raise_for_status()
        result = PredictResponse.model_validate(response.json())
        if result.request_id != row["request_id"]:
            raise ValueError("Identifiant de réponse inattendu")
        totals[result.label] += 1
    return totals


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--count", type=int, default=20)
    parser.add_argument("--interval", type=float, default=1.0, help="Pause en secondes")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--csv", type=Path, help="CSV traité par P1")
    parser.add_argument("--drift", action="store_true", help="Forcer 100 %% UDP")
    parser.add_argument("--dry-run", action="store_true", help="Valider sans envoi")
    args = parser.parse_args()
    if not 1 <= args.count <= 1000 or not 0.1 <= args.interval <= 60:
        parser.error("Utiliser 1 à 1000 requêtes et une pause de 0.1 à 60 secondes.")
    token = os.getenv("API_TOKEN")
    if not args.dry_run and not token:
        parser.error("Définir API_TOKEN comme pour l'API de P3.")
    rows = samples(args.count, args.seed, args.csv, args.drift)
    if args.dry_run:
        print("Protocoles validés sans envoi", dict(Counter(r["protocol_type"] for r in rows)))
        return
    try:
        with httpx.Client(
            base_url="http://127.0.0.1:8000", trust_env=False,
            headers={"X-API-Key": token}, timeout=10,
        ) as client:
            totals = send(client, rows, args.interval)
    except httpx.HTTPStatusError as exc:
        parser.exit(1, f"Prédiction refusée (HTTP {exc.response.status_code}).\n")
    except httpx.RequestError:
        parser.exit(1, "API locale inaccessible ou délai dépassé. Vérifier /ready.\n")
    print(f"{sum(totals.values())} prédictions : normal={totals['normal']}, attack={totals['attack']}")


if __name__ == "__main__":
    main()
