"""Vérifie que le modèle du registre n'a pas été modifié depuis son enregistrement."""

from __future__ import annotations

import argparse
import hmac
import sys

from src.registry.common import ALIAS_CHAMPION, MODEL_NAME, get_client, hash_of_run_model


def verify_version(client, version) -> tuple[bool, str, str | None]:
    """Retourne (ok, raison, hash_recalculé)."""
    mv = client.get_model_version(MODEL_NAME, str(version))
    expected = mv.tags.get("model_sha256")
    if not expected:
        return False, "hash de référence absent du registre", None
    try:
        actual = hash_of_run_model(mv.run_id)
    except Exception as exc:  # artefact supprimé ou illisible
        return False, f"modèle illisible : {exc}", None
    if not hmac.compare_digest(expected, actual):
        return False, "hash différent : modèle modifié depuis l'enregistrement", actual
    return True, "hash conforme", actual


def main(version=None, alias: str = ALIAS_CHAMPION) -> bool:
    client = get_client()
    if version is None:
        try:
            version = client.get_model_version_by_alias(MODEL_NAME, alias).version
        except Exception:
            print(f"[INFO] Alias '{alias}' absent : rien à vérifier.")
            return True
    ok, reason, _ = verify_version(client, version)
    print(f"[{'OK' if ok else 'ERREUR'}] {MODEL_NAME} v{version} : {reason}")
    return ok


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version")
    parser.add_argument("--alias", default=ALIAS_CHAMPION)
    args = parser.parse_args()
    sys.exit(0 if main(args.version, args.alias) else 1)
