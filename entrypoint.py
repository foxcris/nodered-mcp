#!/usr/bin/env python3
"""Entrypoint für das nodered-mcp-Image.

Zweistufiger lokaler Proxy vor `nodered-mcp`:

- Front-Proxy auf FRONT_PORT (8000, exposed): prüft bei jedem Request den
  MCP-Client-Token (`Authorization: Bearer $MCP_AUTH_TOKEN`) und leitet nur
  bei Match an den MCP-Prozess weiter (127.0.0.1:CHILD_PORT).
- Back-Proxy auf BACK_PORT (18801): injiziert pro Request das aktuelle
  Node-RED-Bearer-Token (bzw. die aktuelle HA-Ingress-Session-URL) und
  leitet an Node-RED weiter. nodered-mcp zeigt als NODERED_URL auf ihn.

Token/Session werden zyklisch erneuert, **ohne** den nodered-mcp-Prozess neu
zu starten — In-Memory-State (ungespeicherte Flow-Änderungen) und laufende
MCP-Sessions bleiben erhalten.

Ziel (NODERED_URL hat Vorrang vor dem Ingress-Weg):
- NODERED_URL: direkte Base-URL der Node-RED Admin API
- HA_URL + HA_TOKEN + HA_INGRESS_ADDON: Node-RED hinter dem HA-Ingress
  (POST /api/hassio/ingress/session; Sessions laufen nach 15 min ab ->
  Refresh alle INGRESS_REFRESH_SECONDS, Default 600)

Node-RED-Auth (optional, nur nötig wenn adminAuth aktiv):
- NODERED_TOKEN: statischer Bearer-Token
- NODERED_USERNAME/NODERED_PASSWORD: Token per POST /auth/token, Refresh
  alle TOKEN_REFRESH_SECONDS (Default 6 h)
- keins davon: nur wenn Node-RED kein adminAuth hat (GET /settings -> 200)
"""

import hmac
import json
import os
import signal
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

NODERED_URL = os.environ.get("NODERED_URL", "").rstrip("/")
HA_URL = os.environ.get("HA_URL", "").rstrip("/")
# Optionale separate WS-URL für supervisor/ingress/session (z. B. intern, wenn der
# öffentliche Reverse Proxy WS-Upgrades nicht zuverlässig durchreicht). Der
# Datenpfad (Ingress-Base-URL) nutzt weiter HA_URL.
HA_WS_URL = os.environ.get("HA_WS_URL", "").rstrip("/")
HA_TOKEN = os.environ.get("HA_TOKEN", "")
HA_INGRESS_ADDON = os.environ.get("HA_INGRESS_ADDON", "")
# HA_TOKEN (LLAT) wird nur für die WebSocket-Auth bei supervisor/ingress/session
# genutzt — über /api/websocket sind LLATs als Bearer erlaubt (die HTTP-Route
# /api/hassio/ingress/session sperrt sie seit Core 2023.3.3, core#89919).
STATIC_TOKEN = os.environ.get("NODERED_TOKEN", "")
USERNAME = os.environ.get("NODERED_USERNAME", "")
PASSWORD = os.environ.get("NODERED_PASSWORD", "")
MCP_AUTH_TOKEN = os.environ.get("MCP_AUTH_TOKEN", "")
REFRESH_SECONDS = int(os.environ.get("TOKEN_REFRESH_SECONDS", "21600"))
INGRESS_REFRESH_SECONDS = int(os.environ.get("INGRESS_REFRESH_SECONDS", "600"))
RETRY_SECONDS = 60
FRONT_PORT = int(os.environ.get("FRONT_PORT", "8000"))
BACK_PORT = int(os.environ.get("BACK_PROXY_PORT", "18801"))
CHILD_PORT = int(os.environ.get("CHILD_PORT", "18888"))

_lock = threading.Lock()
_state = {"base": NODERED_URL, "token": STATIC_TOKEN}
_child: subprocess.Popen | None = None


def log(msg: str) -> None:
    print(f"[entrypoint] {msg}", flush=True)


# ---------------------------------------------------------------- Auth-Holen

def _post_form(path: str, form: dict) -> dict:
    req = urllib.request.Request(
        f"{HA_URL}{path}",
        data=urllib.parse.urlencode(form).encode(),
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.load(resp)

def fetch_ingress_session() -> str:
    """Neue HA-Ingress-Session für das Addon holen — über die WebSocket-API.

    Der HTTP-Endpunkt /api/hassio/ingress/session akzeptiert seit Core 2023.3.3
    keine LLATs mehr (401, core#89919), und /auth/login sowie /auth/flow sind in
    aktuellen HA-Versionen entfernt (404). Über /api/websocket authentifiziert
    sich der Client mit dem LLAT (als WS-Bearer erlaubt) und ruft den WS-Command
    supervisor/ingress/session auf.
    """
    from websockets.sync.client import connect

    ws_base = HA_WS_URL or HA_URL
    ws_url = ws_base.replace("https://", "wss://").replace("http://", "ws://") + "/api/websocket"
    with connect(ws_url, open_timeout=15) as ws:
        msg = json.loads(ws.recv())
        if msg.get("type") != "auth_required":
            raise RuntimeError(f"unerwartete WS-Nachricht: {msg}")
        ws.send(json.dumps({"type": "auth", "access_token": HA_TOKEN}))
        msg = json.loads(ws.recv())
        if msg.get("type") != "auth_ok":
            raise RuntimeError(f"WS-Auth fehlgeschlagen: {msg}")
        ws.send(json.dumps({
            "id": 1,
            "type": "supervisor/ingress/session",
            "slug": HA_INGRESS_ADDON,
        }))
        while True:
            msg = json.loads(ws.recv())
            if msg.get("id") == 1:
                if not msg.get("success"):
                    raise RuntimeError(f"supervisor/ingress/session fehlgeschlagen: {msg.get('error')}")
                session = msg["result"]["session"]
                # Session an den WS-User binden (wie das Frontend), sonst liefert
                # /api/hassio_ingress/<session>/ 401 (Node-RED-adminAuth greift)
                ws.send(json.dumps({
                    "id": 2,
                    "type": "supervisor/ingress/validate_session",
                    "session": session,
                }))
                while True:
                    msg = json.loads(ws.recv())
                    if msg.get("id") == 2:
                        if not msg.get("success"):
                            raise RuntimeError(
                                f"supervisor/ingress/validate_session fehlgeschlagen: {msg.get('error')}")
                        return session


def ingress_base_url(session: str) -> str:
    return f"{HA_URL}/api/hassio_ingress/{session}"


def fetch_token(base: str) -> str:
    """Node-RED-Bearer-Token per OAuth2-Password-Grant (POST /auth/token)."""
    data = urllib.parse.urlencode(
        {
            "client_id": "node-red-admin",
            "grant_type": "password",
            "scope": "*",
            "username": USERNAME,
            "password": PASSWORD,
        }
    ).encode()
    req = urllib.request.Request(
        f"{base}/auth/token",
        data=data,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.load(resp)["access_token"]


def admin_auth_required(base: str) -> bool:
    """True, wenn die Admin API ohne Token 401 liefert (adminAuth aktiv)."""
    try:
        urllib.request.urlopen(f"{base}/settings", timeout=10)
        return False
    except urllib.error.HTTPError as exc:
        if exc.code == 401:
            return True
        raise


# ---------------------------------------------------------------- Proxy

def _forward_to(target_base: str, inject_token: bool, handler) -> None:
    length = int(handler.headers.get("Content-Length") or 0)
    body = handler.rfile.read(length) if length else None
    if inject_token:
        with _lock:
            base = _state["base"].rstrip("/")
            token = _state["token"]
            # Ingress-Modus: HA-Ingress verlangt neben der Session den HA-Bearer
            if not NODERED_URL and not token:
                token = HA_TOKEN
    else:
        base = target_base
        token = ""
    headers = {
        "Content-Type": handler.headers.get("Content-Type", "application/json")
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(
        base + handler.path, data=body, headers=headers, method=handler.command
    )
    try:
        resp = urllib.request.urlopen(req, timeout=120)
    except urllib.error.HTTPError as exc:
        resp = exc
    data = resp.read()
    handler.send_response(getattr(resp, "status", None) or resp.code)
    handler.send_header(
        "Content-Type", resp.headers.get("Content-Type", "application/json")
    )
    handler.send_header("Content-Length", str(len(data)))
    handler.end_headers()
    handler.wfile.write(data)


class FrontHandler(BaseHTTPRequestHandler):
    """Exposed MCP-Endpunkt: prüft MCP_AUTH_TOKEN, leitet an den Child weiter."""

    def _handle(self) -> None:
        if MCP_AUTH_TOKEN:
            expected = f"Bearer {MCP_AUTH_TOKEN}"
            given = self.headers.get("Authorization", "")
            if not hmac.compare_digest(given, expected):
                body = json.dumps({"error": "unauthorized"}).encode()
                self.send_response(401)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
        _forward_to(f"http://127.0.0.1:{CHILD_PORT}", False, self)

    do_GET = _handle
    do_POST = _handle
    do_PUT = _handle
    do_DELETE = _handle
    do_PATCH = _handle

    def log_message(self, *args) -> None:
        pass


class BackHandler(BaseHTTPRequestHandler):
    """Interner Proxy: injiziert das aktuelle Node-RED-Token pro Request."""

    def _handle(self) -> None:
        _forward_to("", True, self)

    do_GET = _handle
    do_POST = _handle
    do_PUT = _handle
    do_DELETE = _handle
    do_PATCH = _handle

    def log_message(self, *args) -> None:
        pass


# ---------------------------------------------------------------- Child

def start_child() -> None:
    """nodered-mcp einmalig starten — hört auf CHILD_PORT (loopback only),
    zeigt als NODERED_URL auf den Back-Proxy."""
    global _child
    env = dict(os.environ)
    env["NODERED_URL"] = f"http://127.0.0.1:{BACK_PORT}"
    env["NODERED_MCP_HOST"] = "127.0.0.1"
    env["NODERED_MCP_PORT"] = str(CHILD_PORT)
    env.pop("NODERED_TOKEN", None)
    # Credentials nicht an den MCP-Prozess weiterreichen
    for key in ("NODERED_USERNAME", "NODERED_PASSWORD", "HA_TOKEN", "HA_USERNAME", "HA_PASSWORD", "HA_CLIENT_ID", "MCP_AUTH_TOKEN"):
        env.pop(key, None)
    _child = subprocess.Popen(["nodered-mcp"], env=env)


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


# ---------------------------------------------------------------- Refresh

def resolve_initial() -> None:
    if not _state["base"]:
        _state["base"] = ingress_base_url(fetch_ingress_session())
        log(f"Ingress-Session für Addon '{HA_INGRESS_ADDON}' geholt")
    else:
        log(f"direkte Ziel-URL: {_state['base']}")

    if not _state["token"] and USERNAME and PASSWORD:
        log(f"hole initiales Node-RED-Token für User '{USERNAME}'")
        try:
            _state["token"] = fetch_token(_state["base"])
        except Exception as exc:
            if admin_auth_required(_state["base"]):
                sys.exit(f"Fehler: Token via /auth/token fehlgeschlagen: {exc}")
            log(f"kein adminAuth aktiv ({exc}), starte ohne Token")
            _state["token"] = ""


def refresh_loop() -> None:
    """Aktualisiert nur _state — der MCP-Prozess läuft durch."""
    while True:
        intervals = []
        if not NODERED_URL:
            intervals.append(INGRESS_REFRESH_SECONDS)
        if USERNAME and PASSWORD and not STATIC_TOKEN:
            intervals.append(REFRESH_SECONDS)
        time.sleep(min(intervals) if intervals else REFRESH_SECONDS)
        try:
            with _lock:
                if not NODERED_URL:
                    _state["base"] = ingress_base_url(fetch_ingress_session())
                    log("neue Ingress-Session (15-min-Ablauf) übernommen")
                if USERNAME and PASSWORD and not STATIC_TOKEN:
                    _state["token"] = fetch_token(_state["base"])
                    log("neues Node-RED-Token übernommen")
        except Exception as exc:
            log(f"Refresh fehlgeschlagen ({exc}), retry in {RETRY_SECONDS}s")
            time.sleep(RETRY_SECONDS)


def main() -> None:
    if not NODERED_URL and not (HA_URL and HA_INGRESS_ADDON and HA_TOKEN):
        sys.exit(
            "Fehler: NODERED_URL oder (HA_URL + HA_INGRESS_ADDON + HA_TOKEN) setzen"
        )
    resolve_initial()

    if not MCP_AUTH_TOKEN:
        log("WARNUNG: MCP_AUTH_TOKEN nicht gesetzt — MCP-Endpunkt ist offen!")
    else:
        log("MCP-Client-Auth aktiv (Bearer MCP_AUTH_TOKEN am Front-Proxy)")

    back = ThreadingHTTPServer(("127.0.0.1", BACK_PORT), BackHandler)
    threading.Thread(target=back.serve_forever, daemon=True).start()
    front = ThreadingHTTPServer(("0.0.0.0", FRONT_PORT), FrontHandler)
    threading.Thread(target=front.serve_forever, daemon=True).start()
    log(f"Front-Proxy (MCP+Auth) auf :{FRONT_PORT} -> Child :{CHILD_PORT}; "
        f"Back-Proxy (Node-RED-Token) auf 127.0.0.1:{BACK_PORT}")

    with _lock:
        start_child()
    threading.Thread(target=refresh_loop, daemon=True).start()

    def handle_signal(signum, _frame):
        log(f"Signal {signum} empfangen, stoppe")
        with _lock:
            stop_child()
        sys.exit(0)

    signal.signal(signal.SIGTERM, handle_signal)
    signal.signal(signal.SIGINT, handle_signal)

    while True:
        with _lock:
            child = _child
        rc = child.wait()
        with _lock:
            if _child is child:
                log(f"nodered-mcp beendet (rc={rc})")
                sys.exit(rc)


if __name__ == "__main__":
    main()
