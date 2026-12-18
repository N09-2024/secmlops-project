import json
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import url2pathname

import pytest

from src.registry import audit, promote, rollback
from src.registry.common import ALIAS_CHAMPION, MODEL_NAME, get_client
from src.registry.verify_model import verify_version
from src.tuning import optimize

RULES = {"min_recall": 0.6, "min_f1": 0.6, "min_recall_gain": 0.0, "f1_tolerance": 0.02}


# --- Règle de promotion (fonction pure) ------------------------------------
def test_first_champion_needs_minimum_scores():
    ok, _ = promote.decide({"test_recall": 0.7, "test_f1": 0.7}, None, RULES)
    assert ok
    ok, reason = promote.decide({"test_recall": 0.5, "test_f1": 0.9}, None, RULES)
    assert not ok and "recall" in reason


def test_challenger_must_beat_recall_without_dropping_f1():
    champ = {"test_recall": 0.80, "test_f1": 0.75}
    assert promote.decide({"test_recall": 0.85, "test_f1": 0.74}, champ, RULES)[0]
    assert not promote.decide({"test_recall": 0.80, "test_f1": 0.90}, champ, RULES)[0]  # pas de gain
    assert not promote.decide({"test_recall": 0.90, "test_f1": 0.60}, champ, RULES)[0]  # F1 dégradé


def test_missing_metrics_are_refused():
    assert not promote.decide({}, None, RULES)[0]


# --- Journal d'audit ------------------------------------------------------
def test_audit_chain_detects_tampering(env):
    audit.log_audit("promote", "promoted", version=1)
    audit.log_audit("promote", "refused", version=2, reason="test")
    assert audit.verify_chain()[0]
    path = audit.audit_path()
    path.write_text(path.read_text().replace('"refused"', '"promoted"'), encoding="utf-8")
    assert not audit.verify_chain()[0]


# --- Cycle de vie complet --------------------------------------------------
def test_promotion_then_audit(env):
    result = optimize.main(n_trials=3, seed=1)
    assert result["version"] == 1
    assert promote.main() is True
    client = get_client()
    assert str(client.get_model_version_by_alias(MODEL_NAME, ALIAS_CHAMPION).version) == "1"
    entries = [json.loads(l) for l in audit.audit_path().read_text().splitlines()]
    assert [e["decision"] for e in entries] == ["registered", "promoted"]
    assert entries[-1]["model_sha256"] and entries[-1]["actor"]


def test_tampered_model_is_never_promoted(env):
    optimize.main(n_trials=3, seed=1)
    client = get_client()
    version = client.get_model_version(MODEL_NAME, "1")
    # Modifier le véritable artefact du registre temporaire, et non une copie téléchargée.
    model_id = version.model_id or version.source.removeprefix("models:/")
    location = client.get_logged_model(model_id).artifact_location
    artefact = Path(url2pathname(urlparse(location).path)) / "model.pkl"
    data = bytearray(artefact.read_bytes())
    data[len(data) // 2] ^= 0x01          # un seul bit modifié
    artefact.write_bytes(bytes(data))

    assert verify_version(client, 1)[0] is False
    assert promote.main() is False
    with pytest.raises(Exception):
        client.get_model_version_by_alias(MODEL_NAME, ALIAS_CHAMPION)
    last = json.loads(audit.audit_path().read_text().splitlines()[-1])
    assert last["decision"] == "refused" and "hash" in last["reason"]


def test_rollback_only_to_promoted_versions(env):
    optimize.main(n_trials=3, seed=1)
    promote.main()                       # v1 champion
    optimize.main(n_trials=3, seed=2)
    promote.main()                       # v2 champion (règles permissives du test)
    client = get_client()
    assert str(client.get_model_version_by_alias(MODEL_NAME, ALIAS_CHAMPION).version) == "2"

    assert rollback.main() is True
    assert str(client.get_model_version_by_alias(MODEL_NAME, ALIAS_CHAMPION).version) == "1"

    optimize.main(n_trials=3, seed=3)    # v3 : enregistré mais jamais promu
    with pytest.raises(ValueError):
        rollback.main(target="3")
    assert audit.verify_chain()[0]
