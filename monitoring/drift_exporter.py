"""Expose les résultats agrégés P4 sur le réseau interne Docker."""

import json
from datetime import datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path


def metrics(path):
    try:
        report = json.loads(path.read_text(encoding="utf-8"))
        date = datetime.fromisoformat(report["created_at"])
        data, prediction = report["data_drift"], report["prediction_drift"]
        if date.tzinfo is None or type(data) is not bool or type(prediction) is not bool:
            raise ValueError("Format invalide")
        if report["drift_detected"] is not (data or prediction):
            raise ValueError("Décision incohérente")
        return (
            "p4_report_valid 1\n"
            f"p4_report_timestamp_seconds {date.timestamp()}\n"
            f'p4_drift{{kind="data"}} {int(data)}\n'
            f'p4_drift{{kind="prediction"}} {int(prediction)}\n'
        )
    except (OSError, KeyError, TypeError, ValueError, OverflowError):
        return "p4_report_valid 0\n"


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/metrics":
            self.send_error(404)
            return
        body = metrics(Path("/reports/drift.json")).encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; version=0.0.4")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    HTTPServer(("", 9108), Handler).serve_forever()
