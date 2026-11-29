#!/usr/bin/env python3
"""Entrypoint für das nodered-mcp-Image.

nodered-mcp (MCP-Server für Node-RED) läuft auf 127.0.0.1:CHILD_PORT und ist
nicht direkt erreichbar. Davor sitzt ein Front-Proxy auf FRONT_PORT (exposed),
der bei jedem Request `Authorization: Bearer $MCP_AUTH_TOKEN` prüft
(konstantzeit-Vergleich) und nur bei Match an den MCP-Prozess weiterleitet.

Der MCP-Prozess spricht Node-RED direkt über NODERED_URL an (optional mit
NODERED_TOKEN als Bearer) — es gibt keinen weiteren Proxy dazwischen.

Umgebungsvariablen:
- NODERED_URL   (Pflicht) Base-URL der Node-RED Admin API, z. B. http://127.0.0.1:46836
- NODERED_TOKEN (optional) Bearer-Token für Node-RED, falls adminAuth aktiv
- MCP_AUTH_TOKEN (Pflicht im Add-on) Bearer-Token für MCP-Clients; leer = Endpunkt offen (nur lokales Testing)
- FRONT_PORT    (Default 8000) Port des MCP-Endpunkts
- CHILD_PORT    (Default 18888) loopback-Port des MCP-Prozesses
"""

import hmac
import json
import os
import signal
import subprocess
import sys
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

NODERED_URL = os.environ.get("NODERED_URL", "").rstrip("/")
MCP_AUTH_TOKEN = os.environ.get("MCP_AUTH_TOKEN", "")
FRONT_PORT = int(os.environ.get("FRONT_PORT", "8000"))
CHILD_PORT = int(os.environ.get("CHILD_PORT", "18888"))

_child: subprocess.Popen | None = None


def log(msg: str) -> None:
    print(f"[entrypoint] {msg}", flush=True)


def authorized(headers) -> bool:
    """True, wenn der Request den MCP-Client-Bearer trägt (oder keiner gesetzt ist)."""
    if not MCP_AUTH_TOKEN:
        return True
    return hmac.compare_digest(
        headers.get("Authorization", ""), f"Bearer {MCP_AUTH_TOKEN}"
    )


def forward(handler, target_base: str) -> None:
    """Request unverändert an target_base weiterleiten und Antwort zurückspielen."""
    length = int(handler.headers.get("Content-Length") or 0)
    body = handler.rfile.read(length) if length else None
    req = urllib.request.Request(
        target_base + handler.path,
        data=body,
        headers={"Content-Type": handler.headers.get("Content-Type", "application/json")},
        method=handler.command,
    )
    try:
        resp = urllib.request.urlopen(req, timeout=120)
    except urllib.error.HTTPError as exc:
        resp = exc
    data = resp.read()
    handler.send_response(getattr(resp, "status", None) or resp.code)
    handler.send_header("Content-Type", resp.headers.get("Content-Type", "application/json"))
    handler.send_header("Content-Length", str(len(data)))
    handler.end_headers()
    handler.wfile.write(data)


class FrontHandler(BaseHTTPRequestHandler):
    """Exposed MCP-Endpunkt: prüft MCP_AUTH_TOKEN, leitet an den Child weiter."""

    def _handle(self) -> None:
        if not authorized(self.headers):
            body = json.dumps({"error": "unauthorized"}).encode()
            self.send_response(401)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        forward(self, f"http://127.0.0.1:{CHILD_PORT}")

    do_GET = _handle
    do_POST = _handle
    do_PUT = _handle
    do_DELETE = _handle
    do_PATCH = _handle

    def log_message(self, *args) -> None:
        pass


def child_env() -> dict:
    """Env für den nodered-mcp-Prozess: NODERED_URL direkt, ohne MCP-Credentials."""
    env = dict(os.environ)
    env["NODERED_MCP_HOST"] = "127.0.0.1"
    env["NODERED_MCP_PORT"] = str(CHILD_PORT)
    for key in ("MCP_AUTH_TOKEN", "HA_TOKEN", "HA_USERNAME", "HA_PASSWORD"):
        env.pop(key, None)
    return env


def start_child() -> None:
    global _child
    _child = subprocess.Popen(["nodered-mcp"], env=child_env())
    log(f"nodered-mcp gestartet (pid={_child.pid}, NODERED_URL={NODERED_URL}, "
        f"127.0.0.1:{CHILD_PORT})")


def stop_child() -> None:
    global _child
    if _child and _child.poll() is None:
        _child.terminate()
        try:
            _child.wait(timeout=10)
        except subprocess.TimeoutExpired:
            _child.kill()
            _child.wait()
    _child = None


def main() -> None:
    if not NODERED_URL:
        sys.exit("Fehler: NODERED_URL setzen (Base-URL der Node-RED Admin API)")
    if not MCP_AUTH_TOKEN:
        log("WARNUNG: MCP_AUTH_TOKEN nicht gesetzt — MCP-Endpunkt ist offen!")
    else:
        log("MCP-Client-Auth aktiv (Bearer MCP_AUTH_TOKEN am Front-Proxy)")

    front = ThreadingHTTPServer(("0.0.0.0", FRONT_PORT), FrontHandler)
    log(f"Front-Proxy (MCP+Auth) auf :{FRONT_PORT} -> Child 127.0.0.1:{CHILD_PORT}")
    start_child()

    def handle_signal(signum, _frame):
        log(f"Signal {signum} empfangen, stoppe")
        stop_child()
        sys.exit(0)

    signal.signal(signal.SIGTERM, handle_signal)
    signal.signal(signal.SIGINT, handle_signal)

    import threading
    threading.Thread(target=front.serve_forever, daemon=True).start()

    rc = _child.wait()
    log(f"nodered-mcp beendet (rc={rc})")
    sys.exit(rc)


if __name__ == "__main__":
    main()
