#!/usr/bin/env bash
set -euo pipefail
# Bei unerwartetem Exit (set -e) immer loggen, wo das Skript stand
trap 'echo "[run.sh] exit rc=$? at line $LINENO" >&2' EXIT

# Optionen aus /data/options.json lesen — mit python3 (im Image vorhanden, jq nicht).
# Container läuft als root, sonst ist /data/options.json nicht lesbar (Permission denied).
if [ ! -f /data/options.json ]; then
    echo "[run.sh] FEHLER: /data/options.json fehlt" >&2
    exit 1
fi
OPTS=$(python3 - <<'PY'
import json, shlex
try:
    o = json.load(open("/data/options.json"))
except Exception as exc:
    raise SystemExit(f"[run.sh] FEHLER: /data/options.json nicht lesbar: {exc}")
def g(key, default):
    v = o.get(key)
    return default if v is None or v == "" else v
ssl = g("ssl", True)
print("TOKEN=" + shlex.quote(str(g("mcp_auth_token", ""))))
print("NODERED_URL=" + shlex.quote(str(g("nodered_url", "http://127.0.0.1:46836"))))
print("FRONT_PORT=" + shlex.quote(str(g("front_port", 8000))))
print("SSL=" + shlex.quote("true" if ssl in (True, "true", "on", 1) else "false"))
print("CERTFILE=" + shlex.quote(str(g("certfile", "fullchain.pem"))))
print("KEYFILE=" + shlex.quote(str(g("keyfile", "privkey.pem"))))
PY
) || exit 1
eval "$OPTS"

if [ -z "$TOKEN" ] || [ "${#TOKEN}" -lt 16 ]; then
    echo "FEHLER: Option mcp_auth_token fehlt oder < 16 Zeichen — Add-on startet nicht ohne Auth-Token." >&2
    exit 1
fi

echo "[run.sh] nodered_url=$NODERED_URL front_port=$FRONT_PORT ssl=$SSL child_port=${CHILD_PORT:-18888} mcp_auth_token gesetzt (${#TOKEN} Zeichen)" >&2

export NODERED_URL
export FRONT_PORT
export CHILD_PORT="${CHILD_PORT:-18888}"
export MCP_AUTH_TOKEN="$TOKEN"

# TLS: eigene Zertifikate aus /ssl (Mount des HA-ssl-Ordners), sonst self-signed
# (persistent in /data/ssl, bleibt dadurch über Restarts erhalten)
if [ "$SSL" = "true" ]; then
    if [ -f "/ssl/$CERTFILE" ] && [ -f "/ssl/$KEYFILE" ]; then
        export FRONT_SSL_CERT="/ssl/$CERTFILE"
        export FRONT_SSL_KEY="/ssl/$KEYFILE"
        echo "[run.sh] TLS mit eigenen Zertifikaten: $FRONT_SSL_CERT / $FRONT_SSL_KEY" >&2
    else
        mkdir -p /data/ssl
        chmod 700 /data/ssl
        if [ ! -s /data/ssl/cert.pem ] || [ ! -s /data/ssl/key.pem ]; then
            # hostname -i darf nicht fehlschlagen (pipefail+set -e würden das Skript sonst
            # lautlos killen) — deshalb || true innerhalb der Command-Substitution
            SAN="DNS:localhost,IP:127.0.0.1$(hostname -i 2>/dev/null | awk '{for(i=1;i<=NF;i++) printf ",IP:%s",$i}' || true)"
            if ! openssl req -x509 -newkey rsa:2048 -nodes -days 3650 \
                    -keyout /data/ssl/key.pem -out /data/ssl/cert.pem \
                    -subj "/CN=nodered-mcp" -addext "subjectAltName=$SAN" 2>/dev/null; then
                echo "[run.sh] FEHLER: self-signed Zertifikat konnte nicht erzeugt werden (openssl fehlt oder SAN-Fehler: $SAN)" >&2
                exit 1
            fi
            chmod 600 /data/ssl/key.pem
            echo "[run.sh] self-signed Zertifikat neu erzeugt: /data/ssl/cert.pem (SAN: $SAN)" >&2
        else
            echo "[run.sh] TLS mit self-signed Zertifikat aus /data/ssl/cert.pem" >&2
        fi
        export FRONT_SSL_CERT=/data/ssl/cert.pem
        export FRONT_SSL_KEY=/data/ssl/key.pem
    fi
fi

exec python3 /app/entrypoint.py
