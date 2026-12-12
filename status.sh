#!/bin/bash
# Reports whether each piece is up. Doesn't start or stop anything.
cd "$(dirname "$0")"
TS_PORT="${OKURI_TS_PORT:-8443}"
check() { if curl -sf --max-time 2 "$2" >/dev/null 2>&1; then echo "  [up]    $1"; else echo "  [down]  $1"; fi; }

if nc -z 127.0.0.1 7687 2>/dev/null; then echo "  [up]    Neo4j     (bolt://localhost:7687)"; else echo "  [down]  Neo4j     (bolt://localhost:7687)"; fi
check "Backend   (http://localhost:8012/health)" http://127.0.0.1:8012/health
check "Frontend  (http://localhost:5180)" http://127.0.0.1:5180
check "UI -> API (http://localhost:5180/api/health)" http://127.0.0.1:5180/api/health
if command -v tailscale >/dev/null 2>&1 && tailscale status >/dev/null 2>&1; then
  URL="$(tailscale status --json | python3 -c 'import json,sys; print("https://" + json.load(sys.stdin)["Self"]["DNSName"].rstrip("."))'):$TS_PORT"
  check "Tailnet   ($URL)" "$URL/api/health"
else
  echo "  [off]   Tailscale"
fi
