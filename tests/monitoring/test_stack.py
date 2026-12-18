"""Vérifie les liens entre Compose, Prometheus et Grafana sans Docker."""

import json
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]


def read_yaml(path):
    return yaml.safe_load((ROOT / path).read_text(encoding="utf-8"))


def test_monitoring_stack():
    compose = read_yaml("docker-compose.monitoring.yml")
    assert compose["name"] == "secmlops-p4"
    assert set(compose["services"]) == {"prometheus", "grafana", "drift-exporter"}
    assert "ports" not in compose["services"]["drift-exporter"]
    for service in compose["services"].values():
        assert all(port.startswith("127.0.0.1:") for port in service.get("ports", []))

    job = read_yaml("monitoring/prometheus/prometheus.yml")["scrape_configs"][0]
    assert job["metrics_path"] == "/metrics"
    assert job["static_configs"][0]["targets"] == ["host.docker.internal:8000"]
    source = read_yaml("monitoring/grafana/provisioning/datasources/prometheus.yml")["datasources"][0]
    assert source["url"] == "http://prometheus:9090"
    board = json.loads((ROOT / "monitoring/grafana/dashboards/nids.json").read_text(encoding="utf-8"))
    queries = []
    for panel in board["panels"]:
        for target in panel["targets"]:
            assert target["datasource"]["uid"] == source["uid"]
            assert any(f'job="{name}"' in target["expr"] for name in ("nids", "drift"))
            queries.append(target["expr"])
    for metric in ("predict_requests_total", "prediction_class_total", "predict_latency_seconds_bucket"):
        assert any(metric in query for query in queries)
    rules = read_yaml("monitoring/prometheus/alerts.yml")["groups"][0]["rules"]
    for rule in rules:
        if "alert" in rule:
            assert any(f'alertname="{rule["alert"]}"' in query for query in queries)
