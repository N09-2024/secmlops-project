"""Lancer les contrôles P4 et conserver les preuves locales sans masquer un échec."""

import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "security"
IMAGE = "secmlops-api:p4-security"


def run(*args):
    return subprocess.run(args, cwd=ROOT, check=False).returncode


def secrets():
    return run(
        "docker", "run", "--rm", "-v", f"{ROOT}:/repo:ro", "-w", "/repo",
        "-e", "GIT_CONFIG_COUNT=1", "-e", "GIT_CONFIG_KEY_0=safe.directory",
        "-e", "GIT_CONFIG_VALUE_0=/repo", "zricethezav/gitleaks:v8.24.3",
        "git", "--redact", "--exit-code", "10", ".",
    )


def code():
    return run(sys.executable, "-m", "bandit", "-r", "api", "src", "monitoring",
               "app.py", "-ll", "-f", "json", "-o", str(OUT / "bandit.json"))


def dependencies():
    return run(sys.executable, "-m", "pip_audit", "--strict", "-r", "requirements.txt",
               "-r", "src/drift/requirements.txt", "-f", "json", "-o", str(OUT / "pip-audit.json"))


def image():
    if run("docker", "build", "-t", IMAGE, "."):
        return 1
    with tempfile.TemporaryDirectory(dir=OUT) as directory:
        archive = Path(directory) / "api.tar"
        if run("docker", "save", "-o", str(archive), IMAGE):
            return 1
        return run(
            "docker", "run", "--rm", "-v", f"{archive}:/api.tar:ro",
            "-v", f"{OUT}:/out", "-v", "p4-trivy-cache:/root/.cache/trivy",
            "aquasec/trivy:0.69.3", "image", "--input", "/api.tar", "--scanners", "vuln",
            "--timeout", "20m", "--severity", "HIGH,CRITICAL", "--exit-code", "10", "--format", "json",
            "--output", "/out/trivy.json",
        )


def scan(checks):
    failed = False
    for name, check in checks.items():
        try:
            status = check()
        except OSError as exc:
            print(f"{name} indisponible : {exc}", file=sys.stderr)
            status = 1
        print(f"{name} : code {status}", flush=True)
        failed |= status != 0
    return int(failed)


if __name__ == "__main__":
    checks = {"gitleaks": secrets, "bandit": code, "pip-audit": dependencies, "trivy": image}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", choices=checks)
    selected = parser.parse_args().only
    OUT.mkdir(parents=True, exist_ok=True)
    sys.exit(scan({selected: checks[selected]} if selected else checks))
