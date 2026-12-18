import json

from monitoring.drift_exporter import metrics


def test_exporter(tmp_path):
    path = tmp_path / "drift.json"
    assert metrics(path) == "p4_report_valid 0\n"
    path.write_text("{")
    assert metrics(path) == "p4_report_valid 0\n"
    report = dict(created_at="2026-12-18T00:00:00Z", data_drift=False,
                  prediction_drift=True, drift_detected=True)
    path.write_text(json.dumps(report))
    assert 'p4_drift{kind="prediction"} 1' in metrics(path)
    assert 'p4_drift{kind="data"} 0' in metrics(path)
    path.write_text(json.dumps({**report, "drift_detected": False}))
    assert metrics(path) == "p4_report_valid 0\n"
