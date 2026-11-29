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
- FRONT_SSL_CERT / FRONT_SSL_KEY (optional) TLS-Zertifikat + Key für den
  Front-Proxy; gesetzt -> Endpunkt ist HTTPS, sonst plain HTTP
"""

import hmac
import json
import os
import signal
import ssl
import subprocess
import sys
import traceback
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

NODERED_URL = os.environ.get("NODERED_URL", "").rstrip("/")
MCP_AUTH_TOKEN = os.environ.get("MCP_AUTH_TOKEN", "")
FRONT_PORT = int(os.environ.get("FRONT_PORT", "8000"))
CHILD_PORT = int(os.environ.get("CHILD_PORT", "18888"))
FRONT_SSL_CERT = os.environ.get("FRONT_SSL_CERT", "")
FRONT_SSL_KEY = os.environ.get("FRONT_SSL_KEY", "")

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


def _send_json(handler, status: int, payload: dict) -> None:
    body = json.dumps(payload).encode()
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json")
    handler.send_header("Content-Length", str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)


# Hop-by-Hop-Header werden nie weitergereicht (RFC 7230)
HOP_BY_HOP = {
    "host", "content-length", "connection", "transfer-encoding", "keep-alive",
    "proxy-authenticate", "proxy-authorization", "te", "trailer", "upgrade",
}


def forward(handler, target_base: str) -> None:
    """Request an target_base weiterleiten und Antwort zurückspielen.

    Alle Header außer Hop-by-Hop werden in beide Richtungen durchgereicht —
    insbesondere Mcp-Session-Id / Mcp-Protocol-Version (sonst 400 von fastmcp)
    und Accept (sonst -32600).

    Laufzeitfehler (Upstream nicht erreichbar, Timeout, kaputte Antwort) werden
    geloggt und als 502/500 an den Client gemeldet — nie als nackter Traceback.
    """
    method, path = handler.command, handler.path
    client = handler.client_address[0] if handler.client_address else "?"
    try:
        length = int(handler.headers.get("Content-Length") or 0)
        body = handler.rfile.read(length) if length else None
        headers = {
            k: v for k, v in handler.headers.items()
            if k.lower() not in HOP_BY_HOP
        }
        headers.setdefault("Content-Type", "application/json")
        req = urllib.request.Request(
            target_base + path,
            data=body,
            headers=headers,
            method=method,
        )
        try:
            resp = urllib.request.urlopen(req, timeout=120)
        except urllib.error.HTTPError as exc:
            resp = exc  # HTTP-Fehler (401/404/...) sind reguläre Antworten
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            log(f"502 {method} {path} von {client}: Upstream {target_base} nicht erreichbar: "
                f"{type(exc).__name__}: {exc}")
            _send_json(handler, 502, {
                "error": "bad gateway",
                "detail": f"{type(exc).__name__}: {exc}",
                "target": target_base,
                "method": method,
                "path": path,
            })
            return
        data = resp.read()
        status = getattr(resp, "status", None) or resp.code
        handler.send_response(status)
        for k, v in resp.headers.items():
            if k.lower() not in HOP_BY_HOP:
                handler.send_header(k, v)
        handler.send_header("Content-Length", str(len(data)))
        handler.end_headers()
        handler.wfile.write(data)
        if status >= 400:
            log(f"Upstream-Antwort {status} für {method} {path} von {client} "
                f"(Ziel {target_base}{path})")
    except Exception as exc:  # noqa: BLE001 — Handler darf nie crashen
        log(f"500 {method} {path} von {client}: {type(exc).__name__}: {exc}\n"
            f"{traceback.format_exc()}")
        try:
            _send_json(handler, 500, {
                "error": "internal proxy error",
                "detail": f"{type(exc).__name__}: {exc}",
                "target": target_base,
                "method": method,
                "path": path,
            })
        except OSError:
            pass  # Client ist schon weg


class FrontServer(ThreadingHTTPServer):
    """ThreadingHTTPServer mit ruhigem, geloggtem handle_error (z. B. TLS-Handshake-Fehler)."""

    def handle_error(self, request, client_address):
        exc = sys.exc_info()[1]
        if isinstance(exc, (ssl.SSLError, ConnectionResetError, BrokenPipeError)):
            log(f"Verbindungsfehler von {client_address}: {type(exc).__name__}: {exc}")
        else:
            log(f"Fehler bei Request von {client_address}: {type(exc).__name__}: {exc}\n"
                f"{traceback.format_exc()}")


def make_ssl_context() -> ssl.SSLContext | None:
    """TLS-Kontext aus FRONT_SSL_CERT/FRONT_SSL_KEY; None = plain HTTP."""
    if not (FRONT_SSL_CERT and FRONT_SSL_KEY):
        return None
    try:
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(FRONT_SSL_CERT, FRONT_SSL_KEY)
    except (OSError, ssl.SSLError) as exc:
        sys.exit(f"Fehler: TLS-Zertifikat nicht ladbar (cert={FRONT_SSL_CERT}, "
                 f"key={FRONT_SSL_KEY}): {type(exc).__name__}: {exc}")
    log(f"TLS aktiv: cert={FRONT_SSL_CERT} key={FRONT_SSL_KEY}")
    return context


class FrontHandler(BaseHTTPRequestHandler):
    """Exposed MCP-Endpunkt: prüft MCP_AUTH_TOKEN, leitet an den Child weiter."""

    def _handle(self) -> None:
        client = self.client_address[0] if self.client_address else "?"
        if not authorized(self.headers):
            log(f"401 {self.command} {self.path} von {client}: "
                f"Authorization='{self.headers.get('Authorization', '')[:12]}...' "
                f"(erwartet Bearer auf MCP_AUTH_TOKEN)")
            _send_json(self, 401, {"error": "unauthorized"})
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
    env["NODERED_MCP_TRANSPORT"] = "http"  # sonst startet der Child als stdio und beendet sich sofort
    env["NODERED_MCP_HOST"] = "127.0.0.1"
    env["NODERED_MCP_PORT"] = str(CHILD_PORT)
    for key in ("MCP_AUTH_TOKEN", "HA_TOKEN", "HA_USERNAME", "HA_PASSWORD"):
        env.pop(key, None)
    return env


def start_child() -> None:
    global _child
    try:
        _child = subprocess.Popen(["nodered-mcp"], env=child_env())
    except OSError as exc:
        sys.exit(f"Fehler: nodered-mcp nicht startbar ({type(exc).__name__}: {exc}). "
                 f"Env: NODERED_URL={NODERED_URL!r}, CHILD_PORT={CHILD_PORT}")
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

    try:
        front = FrontServer(("0.0.0.0", FRONT_PORT), FrontHandler)
    except OSError as exc:
        sys.exit(f"Fehler: Front-Proxy kann Port {FRONT_PORT} nicht binden "
                 f"({type(exc).__name__}: {exc}) — ist der Port schon belegt?")
    context = make_ssl_context()
    if context:
        front.socket = context.wrap_socket(front.socket, server_side=True)
    scheme = "https" if context else "http"
    log(f"Front-Proxy (MCP+Auth) auf {scheme}://0.0.0.0:{FRONT_PORT} -> "
        f"Child 127.0.0.1:{CHILD_PORT}")
    start_child()

    def handle_signal(signum, _frame):
        log(f"Signal {signum} empfangen, stoppe")
        stop_child()
        sys.exit(0)

    signal.signal(signal.SIGTERM, handle_signal)
    signal.signal(signal.SIGINT, handle_signal)

    import threading
    threading.Thread(target=front.serve_forever, daemon=True).start()

    try:
        rc = _child.wait()
    except OSError as exc:
        log(f"Fehler beim Warten auf nodered-mcp: {type(exc).__name__}: {exc}")
        rc = -1
    log(f"nodered-mcp beendet (rc={rc}, NODERED_URL={NODERED_URL}, "
        f"CHILD_PORT={CHILD_PORT}) — Entrypoint stoppt ebenfalls")
    sys.exit(rc)


if __name__ == "__main__":
    main()
