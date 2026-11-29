#!/usr/bin/env bash
set -euo pipefail

TOKEN=$(jq -r '.mcp_auth_token // ""' /data/options.json)

if [ -z "$TOKEN" ]; then
    echo "FEHLER: Option mcp_auth_token ist leer — Add-on startet nicht ohne Auth-Token." >&2
    exit 1
fi

export NODERED_URL="http://127.0.0.1:46836"
export NODERED_MCP_TRANSPORT="http"
export FRONT_PORT="${FRONT_PORT:-8000}"
export BACK_PROXY_PORT="${BACK_PROXY_PORT:-18801}"
export CHILD_PORT="${CHILD_PORT:-18888}"
export MCP_AUTH_TOKEN="$TOKEN"

exec python3 /app/entrypoint.py
