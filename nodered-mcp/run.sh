#!/usr/bin/env bash
set -euo pipefail

TOKEN=$(jq -r '.mcp_auth_token // ""' /data/options.json)
NODERED_URL=$(jq -r '.nodered_url // "http://127.0.0.1:46836"' /data/options.json)
FRONT_PORT=$(jq -r '.front_port // 8000' /data/options.json)

if [ -z "$TOKEN" ] || [ "${#TOKEN}" -lt 16 ]; then
    echo "FEHLER: Option mcp_auth_token fehlt oder < 16 Zeichen — Add-on startet nicht ohne Auth-Token." >&2
    exit 1
fi

export NODERED_URL
export NODERED_MCP_TRANSPORT="http"
export FRONT_PORT
export BACK_PROXY_PORT="${BACK_PROXY_PORT:-18801}"
export CHILD_PORT="${CHILD_PORT:-18888}"
export MCP_AUTH_TOKEN="$TOKEN"

exec python3 /app/entrypoint.py
