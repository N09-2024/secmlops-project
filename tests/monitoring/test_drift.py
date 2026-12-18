import json

import pandas as pd
import pytest
import sys

from monitoring.simulate_traffic import samples
from src.drift.monitor_drift import read_window


def test_watch_only_on_change(tmp_path, monkeypatch):
    from src.drift import monitor_drift as drift

    log = tmp_path / "events.jsonl"
    log.touch()
    calls = []
    ticks = iter([1, 2, 3])

    def step(seconds):
        assert seconds == 60
        tick = next(ticks)
        if tick == 2:
            import os
            os.utime(log, (drift.time.time() - 10, drift.time.time() - 10))
        if tick == 3:
            raise KeyboardInterrupt

    monkeypatch.setattr(sys, "argv", ["drift", "--watch", "--logs", str(log)])
    monkeypatch.setattr(drift, "generate", lambda args, settings: calls.append(args.logs))
    monkeypatch.setattr(drift.time, "sleep", step)
    with pytest.raises(KeyboardInterrupt):
        drift.main()
    assert calls == [log, log]


def test_window_filters_model_and_checks_count(tmp_path):
    log = tmp_path / "events.jsonl"
    event = {"model_version": "v1", "features": next(samples(1, 42)), "prediction": 0}
    log.write_text((json.dumps(event) + "\n") * 50, encoding="utf-8")
    with pytest.raises(ValueError, match="minimum"):
        read_window(log, "v2", 100)
    assert len(read_window(log, "v1", 50)) == 50


@pytest.mark.parametrize("data_shift, prediction_shift", [(False, False), (True, False), (False, True)])
def test_independent_signals(data_shift, prediction_shift):
    pytest.importorskip("evidently")
    from src.drift.monitor_drift import analyze

    reference = pd.DataFrame({"protocol_type": ["tcp", "udp"] * 50, "prediction": [0, 1] * 50})
    current = reference.copy()
    if data_shift:
        current["protocol_type"] = "udp"
    if prediction_shift:
        current["prediction"] = 1
    _, result = analyze(reference, current)
    assert result["data_drift"] is data_shift
    assert result["prediction_drift"] is prediction_shift
    assert result["drift_detected"] is (data_shift or prediction_shift)
