"""Promotion du challenger en champion, sous conditions.

Ordre des contrôles : 1) intégrité (hash)  2) règle recall + F1  3) alias + audit.
Codes de sortie : 0 = promu, 1 = refusé (décision normale), 2 = erreur technique.
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone

from src.registry.audit import log_audit
from src.registry.common import (
    ALIAS_CHALLENGER, ALIAS_CHAMPION, MODEL_NAME, PROMOTION_DEFAULTS,
    get_client, load_params,
)
from src.registry.verify_model import verify_version

KEYS = ("test_recall", "test_f1")


def decide(candidate: dict | None, champion: dict | None, rules: dict) -> tuple[bool, str]:
    """Règle pure (sans MLflow) : facile à tester et à expliquer dans le rapport."""
    if not candidate or any(k not in candidate for k in KEYS):
        return False, "métriques de test absentes pour le candidat"
    if champion is None:
        if candidate["test_recall"] < rules["min_recall"]:
            return False, (f"recall {candidate['test_recall']:.3f} < minimum "
                           f"{rules['min_recall']:.3f} (premier champion)")
        if candidate["test_f1"] < rules["min_f1"]:
            return False, (f"F1 {candidate['test_f1']:.3f} < minimum "
                           f"{rules['min_f1']:.3f} (premier champion)")
        return True, "premier champion : seuils minimaux atteints"
    if any(k not in champion for k in KEYS):
        return False, "métriques de test absentes pour le champion actuel"
    gain = candidate["test_recall"] - champion["test_recall"]
    if gain <= rules["min_recall_gain"]:
        return False, (f"recall non amélioré (gain {gain:+.3f}, "
                       f"requis > {rules['min_recall_gain']:+.3f})")
    floor = champion["test_f1"] - rules["f1_tolerance"]
    if candidate["test_f1"] < floor:
        return False, (f"F1 dégradé : {candidate['test_f1']:.3f} < {floor:.3f} "
                       f"(champion {champion['test_f1']:.3f} - tolérance {rules['f1_tolerance']})")
    return True, f"recall amélioré ({gain:+.3f}) sans dégradation de F1 au-delà de la tolérance"


def _metrics(client, mv) -> dict:
    data = client.get_run(mv.run_id).data.metrics
    return {k: data[k] for k in KEYS if k in data}


def main(version=None) -> bool:
    client = get_client()
    rules = load_params("promotion", PROMOTION_DEFAULTS)

    if version is None:
        try:
            version = client.get_model_version_by_alias(MODEL_NAME, ALIAS_CHALLENGER).version
        except Exception:
            raise SystemExit("Aucun challenger à promouvoir : lancez d'abord make tune.")
    mv = client.get_model_version(MODEL_NAME, str(version))
    cand = _metrics(client, mv)

    try:
        current = client.get_model_version_by_alias(MODEL_NAME, ALIAS_CHAMPION)
    except Exception:
        current = None
    if current is not None and str(current.version) == str(mv.version):
        print(f"[INFO] v{mv.version} est déjà champion.")
        return True

    # 1) Intégrité : un modèle altéré ne passe jamais, quelles que soient ses métriques.
    intact, reason, actual = verify_version(client, mv.version)
    if not intact:
        log_audit("promote", "refused", version=mv.version, run_id=mv.run_id,
                  model_sha256=actual, metrics=cand, reason=reason)
        print(f"[REFUSÉ] v{mv.version} : {reason}")
        return False

    # 2) Règle de performance.
    champ = _metrics(client, current) if current is not None else None
    ok, reason = decide(cand, champ, rules)
    if not ok:
        log_audit("promote", "refused", version=mv.version, run_id=mv.run_id,
                  model_sha256=actual, metrics=cand, reason=reason)
        print(f"[REFUSÉ] v{mv.version} : {reason}. Champion conservé.")
        return False

    # 3) Décision explicite : alias, marque « promu » (sert au rollback) et audit.
    client.set_registered_model_alias(MODEL_NAME, ALIAS_CHAMPION, str(mv.version))
    client.set_model_version_tag(MODEL_NAME, mv.version, "promoted", "true")
    client.set_model_version_tag(MODEL_NAME, mv.version, "promoted_at",
                                 datetime.now(timezone.utc).isoformat())
    try:
        client.delete_registered_model_alias(MODEL_NAME, ALIAS_CHALLENGER)
    except Exception:
        pass
    log_audit("promote", "promoted", version=mv.version, run_id=mv.run_id,
              model_sha256=actual, metrics=cand, reason=reason)
    print(f"[PROMU] {MODEL_NAME}@{ALIAS_CHAMPION} -> v{mv.version} ({reason})")
    return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", help="Version à promouvoir (défaut : alias challenger)")
    args = parser.parse_args()
    try:
        sys.exit(0 if main(args.version) else 1)
    except SystemExit:
        raise
    except Exception as exc:
        print(f"[ERREUR] {exc}", file=sys.stderr)
        sys.exit(2)
