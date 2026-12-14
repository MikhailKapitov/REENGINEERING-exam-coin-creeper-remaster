#!/usr/bin/env bash
# Runs the same checks as .github/workflows/ci.yml on a local machine.
# Uses a separate compose project and port, so a running dev stack is not touched.
set -euo pipefail
cd "$(dirname "$0")/.."
step() { echo; echo "=== $* ==="; }

VENV=.venv-ci
[ -d "$VENV" ] || python3 -m venv "$VENV"
PY="$PWD/$VENV/bin/python"

step "backend: install";        (cd backend && "$PY" -m pip install -q -r requirements-dev.txt)
step "backend: tests";          (cd backend && "$PY" -m pytest --cov=app --cov-report=term)
step "backend: bandit";         (cd backend && "$PY" -m bandit -r app -q && echo "bandit: no issues")
step "backend: pip-audit";      (cd backend && "$PY" -m pip_audit -r requirements.txt)

step "frontend: npm ci";        (cd frontend && npm ci --no-audit --no-fund)
step "frontend: lint";          (cd frontend && npm run lint)
step "frontend: tests";         (cd frontend && npm run test:coverage)
step "frontend: build";         (cd frontend && npm run build)
step "frontend: npm audit";     (cd frontend && npm audit --audit-level=high)

export COMPOSE_PROJECT_NAME=coin-creeper-ci PORT=18080
trap 'docker compose down -v >/dev/null 2>&1' EXIT
step "stack: build + start";    docker compose up -d --build --wait
step "stack: trivy image scan"
for image in coin-creeper-backend coin-creeper-web; do
  docker run --rm -v /var/run/docker.sock:/var/run/docker.sock aquasec/trivy:0.77.0 image \
    --quiet --scanners vuln --severity HIGH,CRITICAL --ignore-unfixed --exit-code 1 "$image:latest"
  echo "trivy $image: no fixable HIGH/CRITICAL vulnerabilities"
done
step "stack: smoke test";       scripts/smoke.sh http://localhost:18080
step "stack: e2e UI tests"
"$PY" -m pip install -q -r e2e/requirements.txt
"$PY" -m playwright install chromium >/dev/null
APP_URL=http://localhost:18080 "$PY" -m pytest -p no:cacheprovider e2e

step "ALL CHECKS PASSED"
