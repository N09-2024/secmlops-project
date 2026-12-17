"""Journal d'audit des décisions du registre (promotion, refus, rollback).

Une ligne JSON par décision. Chaque ligne contient le hash de la précédente :
modifier ou supprimer une ligne après coup casse la chaîne et se détecte.
"""

from __future__ import annotations

import getpass
import hashlib
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

from src.registry.common import MODEL_NAME, ROOT

GENESIS = "0" * 64


def audit_path() -> Path:
    return Path(os.getenv("AUDIT_LOG", ROOT / "reports" / "audit_log.jsonl"))


def _actor() -> str:
    if os.getenv("GITHUB_ACTOR"):
        return os.environ["GITHUB_ACTOR"]
    try:
        return getpass.getuser()
    except Exception:  # conteneur sans utilisateur nommé
        return "unknown"


def _hash(entry: dict) -> str:
    payload = json.dumps(entry, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _last_hash(path: Path) -> str:
    if not path.exists():
        return GENESIS
    lines = [ln for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    return json.loads(lines[-1])["entry_hash"] if lines else GENESIS


def log_audit(action: str, decision: str, *, version=None, run_id=None,
              model_sha256=None, metrics=None, reason: str = "") -> dict:
    path = audit_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    entry = {
        "ts_utc": datetime.now(timezone.utc).isoformat(),
        "actor": _actor(),
        "action": action,          # register | promote | rollback
        "decision": decision,      # registered | promoted | refused | rolled_back
        "model": MODEL_NAME,
        "version": None if version is None else str(version),
        "run_id": run_id,
        "model_sha256": model_sha256,
        "metrics": metrics or {},
        "reason": reason,
        "prev_hash": _last_hash(path),
    }
    entry["entry_hash"] = _hash(entry)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return entry


def verify_chain(path: Path | None = None) -> tuple[bool, str]:
    path = path or audit_path()
    if not path.exists():
        return True, "journal absent (rien à vérifier)"
    previous = GENESIS
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        entry = json.loads(line)
        claimed = entry.pop("entry_hash", None)
        if entry.get("prev_hash") != previous or _hash(entry) != claimed:
            return False, f"chaîne rompue à la ligne {number}"
        previous = claimed
    return True, "chaîne intègre"


if __name__ == "__main__":
    ok, message = verify_chain()
    print(("[OK] " if ok else "[ERREUR] ") + message)
    sys.exit(0 if ok else 1)
