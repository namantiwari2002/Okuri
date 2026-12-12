#!/bin/bash
# Stops what start.sh starts: backend, frontend and Okuri's Tailscale Serve
# mount. Neo4j keeps running (data is always kept); pass --all to stop it too.
set -uo pipefail
cd "$(dirname "$0")"
RUN=.run
TS_PORT="${OKURI_TS_PORT:-8443}"

stop_pid() {
  local name="$1" pid
  if [ -f "$RUN/$name.pid" ]; then
    pid=$(cat "$RUN/$name.pid")
    # Stop the whole process group (uv/npm spawn children: uvicorn, vite).
    pkill -TERM -P "$pid" 2>/dev/null; kill -TERM "$pid" 2>/dev/null
    rm -f "$RUN/$name.pid"
    echo "==> Stopped $name."
  else
    echo "==> $name not started by start.sh."
  fi
}
stop_pid frontend
stop_pid backend

if command -v tailscale >/dev/null 2>&1 && tailscale status >/dev/null 2>&1; then
  tailscale serve --https="$TS_PORT" off >/dev/null 2>&1 && echo "==> Removed Tailscale Serve on :$TS_PORT."
fi

if [ "${1:-}" = "--all" ]; then
  docker stop okuri-neo4j >/dev/null && echo "==> Stopped Neo4j (data kept)."
else
  echo "==> Neo4j left running (stop it with: $0 --all)."
fi
