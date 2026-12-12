#!/bin/bash
# One-command startup: Neo4j (Docker), backend and frontend (native, with hot
# reload), then Tailscale Serve for HTTPS access from other tailnet devices.
#
# Localhost:  http://localhost:5180
# Tailnet:    https://<mac>.<tailnet>.ts.net:8443
#
# The UI calls /api on its own origin and Vite proxies it to the backend, so
# both addresses work without CORS changes. Okuri uses HTTPS port 8443 so it
# does not replace another app already served on the tailnet's port 443.
set -euo pipefail
cd "$(dirname "$0")"
ROOT=$(pwd)
RUN="$ROOT/.run"
TS_PORT="${OKURI_TS_PORT:-8443}"
mkdir -p "$RUN"

[ -f .env ] || { echo "Missing .env (cp .env.example .env and fill it in, see SETUP.md)"; exit 1; }

running() { [ -f "$RUN/$1.pid" ] && kill -0 "$(cat "$RUN/$1.pid")" 2>/dev/null; }

echo "==> Checking Docker..."
if ! docker info >/dev/null 2>&1; then
  echo "    starting Docker Desktop..."
  open -a Docker
  for _ in $(seq 1 60); do docker info >/dev/null 2>&1 && break; sleep 2; done
  docker info >/dev/null 2>&1 || { echo "    Docker did not start"; exit 1; }
fi

echo "==> Starting Neo4j..."
if docker ps --format '{{.Names}}' | grep -qx okuri-neo4j; then
  echo "    already running."
elif docker ps -a --format '{{.Names}}' | grep -qx okuri-neo4j; then
  docker start okuri-neo4j >/dev/null
else
  echo "    container okuri-neo4j not found; create it once (SETUP.md section 3)"; exit 1
fi
for _ in $(seq 1 40); do nc -z 127.0.0.1 7687 2>/dev/null && break; sleep 1; done

echo "==> Starting backend (:8012)..."
if running backend; then
  echo "    already running."
else
  (cd backend && nohup uv run uvicorn app.main:app --host 127.0.0.1 --port 8012 --reload >"$RUN/backend.log" 2>&1 & echo $! >"$RUN/backend.pid")
fi

echo "==> Starting frontend (:5180)..."
if running frontend; then
  echo "    already running."
else
  (cd frontend && nohup npm run dev -- --host 0.0.0.0 >"$RUN/frontend.log" 2>&1 & echo $! >"$RUN/frontend.pid")
fi

for _ in $(seq 1 30); do curl -sf http://127.0.0.1:5180/api/health >/dev/null && break; sleep 1; done
if curl -sf http://127.0.0.1:5180/api/health >/dev/null; then
  echo "    up: http://localhost:5180"
else
  echo "    not responding yet; see .run/backend.log and .run/frontend.log"
fi

echo "==> Checking Tailscale (for tailnet access)..."
if command -v tailscale >/dev/null 2>&1 && tailscale status >/dev/null 2>&1; then
  # Idempotent: reasserts the same mount on every start. Only touches port
  # $TS_PORT, so other apps served on this tailnet node are left alone.
  tailscale serve --bg --https="$TS_PORT" http://127.0.0.1:5180 >/dev/null
  echo "    tailnet HTTPS: $(tailscale status --json | python3 -c 'import json,sys; print("https://" + json.load(sys.stdin)["Self"]["DNSName"].rstrip("."))'):$TS_PORT"
else
  echo "    Tailscale not running; skipping tailnet setup."
  echo "    (app is still reachable at http://localhost:5180 on this Mac)"
fi
