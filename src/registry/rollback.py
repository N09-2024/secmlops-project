"""Retour à un champion précédent. Seules des versions déjà promues sont éligibles."""

from __future__ import annotations

import argparse
import sys

from src.registry.audit import log_audit
from src.registry.common import ALIAS_CHAMPION, MODEL_NAME, get_client
from src.registry.verify_model import verify_version


def _promoted_versions(client) -> list[int]:
    versions = client.search_model_versions(f"name='{MODEL_NAME}'")
    return sorted(int(v.version) for v in versions if v.tags.get("promoted") == "true")


def main(target: str | None = None) -> bool:
    client = get_client()
    eligible = _promoted_versions(client)
    if not eligible:
        raise ValueError("Aucune version promue : rollback impossible.")

    try:
        current = int(client.get_model_version_by_alias(MODEL_NAME, ALIAS_CHAMPION).version)
    except Exception:
        current = None

    if target is not None:
        chosen = int(target)
        if chosen not in eligible:
            raise ValueError(f"v{chosen} n'a jamais été promue. Versions éligibles : {eligible}")
    else:
        earlier = [v for v in eligible if current is None or v < current]
        if not earlier:
            raise ValueError("Aucune version promue antérieure au champion actuel.")
        chosen = earlier[-1]

    mv = client.get_model_version(MODEL_NAME, str(chosen))
    intact, reason, actual = verify_version(client, chosen)
    if not intact:
        log_audit("rollback", "refused", version=chosen, run_id=mv.run_id,
                  model_sha256=actual, reason=reason)
        print(f"[REFUSÉ] rollback vers v{chosen} : {reason}")
        return False

    client.set_registered_model_alias(MODEL_NAME, ALIAS_CHAMPION, str(chosen))
    log_audit("rollback", "rolled_back", version=chosen, run_id=mv.run_id,
              model_sha256=actual, reason=f"champion v{current} -> v{chosen}")
    print(f"[OK] rollback : {MODEL_NAME}@{ALIAS_CHAMPION} v{current} -> v{chosen}")
    return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", help="Numéro de version promue à réactiver")
    args = parser.parse_args()
    try:
        sys.exit(0 if main(args.target) else 1)
    except (ValueError, FileNotFoundError) as exc:
        print(f"[ERREUR] {exc}", file=sys.stderr)
        sys.exit(2)
