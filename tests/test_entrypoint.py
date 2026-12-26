"""Unit-Tests für entrypoint.py — Bearer-Guard, Child-Env, Start-Guard.

Env wird vor dem Import gesetzt (Modul liest Env auf Modulebene).
"""
import os
import sys

import pytest

os.environ.update({
    "NODERED_URL": "http://127.0.0.1:46836",
    "MCP_AUTH_TOKEN": "secret",
})
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import entrypoint  # noqa: E402


class Headers:
    def __init__(self, auth=None):
        self._h = {"Authorization": auth} if auth is not None else {}

    def get(self, key, default=None):
        return self._h.get(key, default)


# REQ-001
def test_authorized_with_valid_token():
    assert entrypoint.authorized(Headers("Bearer secret")) is True


# REQ-001
def test_authorized_rejects_wrong_or_missing_token():
    assert entrypoint.authorized(Headers("Bearer wrong")) is False
    assert entrypoint.authorized(Headers()) is False
    assert entrypoint.authorized(Headers("secret")) is False


# REQ-002
def test_authorized_open_when_no_token_configured(monkeypatch):
    monkeypatch.setattr(entrypoint, "MCP_AUTH_TOKEN", "")
    assert entrypoint.authorized(Headers()) is True


# REQ-005
def test_child_env_points_directly_at_nodered_and_strips_secrets(monkeypatch):
    monkeypatch.setenv("MCP_AUTH_TOKEN", "secret")
    monkeypatch.setenv("HA_TOKEN", "llat")
    monkeypatch.setenv("NODERED_TOKEN", "nr-token")
    env = entrypoint.child_env()
    assert env["NODERED_URL"] == "http://127.0.0.1:46836"  # direkt, kein Proxy
    assert env["NODERED_TOKEN"] == "nr-token"
    assert env["NODERED_MCP_TRANSPORT"] == "http"  # sonst stdio -> Child beendet sich sofort
    assert env["NODERED_MCP_HOST"] == "127.0.0.1"
    assert env["NODERED_MCP_PORT"] == str(entrypoint.CHILD_PORT)
    assert "MCP_AUTH_TOKEN" not in env
    assert "HA_TOKEN" not in env


# REQ-007
def test_main_guard_exits_without_nodered_url(monkeypatch):
    monkeypatch.setattr(entrypoint, "NODERED_URL", "")
    with pytest.raises(SystemExit):
        entrypoint.main()


# REQ-006
def test_ssl_context_none_without_env(monkeypatch):
    monkeypatch.setattr(entrypoint, "FRONT_SSL_CERT", "")
    monkeypatch.setattr(entrypoint, "FRONT_SSL_KEY", "")
    assert entrypoint.make_ssl_context() is None


# REQ-006
def test_ssl_context_bad_cert_exits_with_message(monkeypatch):
    monkeypatch.setattr(entrypoint, "FRONT_SSL_CERT", "/nonexistent/cert.pem")
    monkeypatch.setattr(entrypoint, "FRONT_SSL_KEY", "/nonexistent/key.pem")
    with pytest.raises(SystemExit, match="TLS-Zertifikat nicht ladbar"):
        entrypoint.make_ssl_context()


# REQ-006
def test_ssl_context_self_signed_roundtrip(tmp_path, monkeypatch):
    import subprocess
    cert = tmp_path / "cert.pem"
    key = tmp_path / "key.pem"
    subprocess.run(
        ["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1",
         "-keyout", str(key), "-out", str(cert), "-subj", "/CN=test"],
        check=True, capture_output=True)
    monkeypatch.setattr(entrypoint, "FRONT_SSL_CERT", str(cert))
    monkeypatch.setattr(entrypoint, "FRONT_SSL_KEY", str(key))
    context = entrypoint.make_ssl_context()
    assert context is not None


class FakeHandler:
    """Minimaler Handler-Ersatz für forward(): zeichnet Status/Body auf."""

    def __init__(self, accept=None):
        self.command = "POST"
        self.path = "/mcp"
        self.client_address = ("10.0.0.9", 5555)
        self.headers = {"Content-Length": "0", "Content-Type": "application/json"}
        if accept:
            self.headers["Accept"] = accept
        self.rfile = open(os.devnull, "rb")
        self.status = None
        self.body = b""
        self.sent_headers = {}

    class _W:
        def __init__(self, outer): self.outer = outer
        def write(self, data): self.outer.body += data

    @property
    def wfile(self):
        return FakeHandler._W(self)

    def send_response(self, status):
        self.status = status

    def send_header(self, k, v):
        self.sent_headers[k] = v

    def end_headers(self):
        pass


# REQ-004
def test_forward_502_on_upstream_unreachable(monkeypatch, capsys):
    import urllib.error

    def boom(req, timeout=None):
        raise urllib.error.URLError("Connection refused")

    monkeypatch.setattr(entrypoint.urllib.request, "urlopen", boom)
    h = FakeHandler()
    entrypoint.forward(h, "http://127.0.0.1:18888")
    assert h.status == 502
    assert b"bad gateway" in h.body
    assert b"Connection refused" in h.body
    # log() schreibt auf stdout
    out = capsys.readouterr().out
    assert "502" in out and "10.0.0.9" in out and "/mcp" in out


# REQ-004
def test_forward_passes_http_error_through(monkeypatch):
    import urllib.error
    import io
    from email.message import Message

    def fake_401(req, timeout=None):
        raise urllib.error.HTTPError(
            req.full_url, 401, "Unauthorized", hdrs=Message(), fp=io.BytesIO(b'{"error":"x"}'))

    monkeypatch.setattr(entrypoint.urllib.request, "urlopen", fake_401)
    h = FakeHandler()
    entrypoint.forward(h, "http://127.0.0.1:18888")
    assert h.status == 401
    assert h.body == b'{"error":"x"}'


# REQ-003
def test_forward_passes_accept_header(monkeypatch):
    # fastmcp verlangt "application/json, text/event-stream" — ohne Accept -> -32600
    import urllib.error

    seen = {}

    def capture(req, timeout=None):
        seen["accept"] = req.headers.get("Accept")
        raise urllib.error.URLError("stop")

    monkeypatch.setattr(entrypoint.urllib.request, "urlopen", capture)
    h = FakeHandler(accept="application/json, text/event-stream")
    entrypoint.forward(h, "http://127.0.0.1:18888")
    assert seen["accept"] == "application/json, text/event-stream"


# REQ-003
def test_forward_relays_session_headers_both_ways(monkeypatch):
    # streamable-http: initialize antwortet mit Mcp-Session-Id (Response-Header),
    # Folge-Requests schicken ihn als Mcp-Session-Id (Request-Header) — beides muss
    # durchgereicht werden, sonst 400 vom fastmcp-Server
    # CHANGED: unused io import removed (ruff F401)
    from email.message import Message

    seen = {}

    class Resp:
        status = 200
        headers = Message()
        headers["Content-Type"] = "text/event-stream"
        headers["Mcp-Session-Id"] = "sess-abc-123"

        def read(self):
            return b"event: message\ndata: {}\n\n"

    def fake(req, timeout=None):
        # urllib normalisiert Header-Namen via capitalize() -> "Mcp-session-id"
        seen["req_session"] = req.headers.get("Mcp-session-id")
        return Resp()

    monkeypatch.setattr(entrypoint.urllib.request, "urlopen", fake)
    h = FakeHandler()
    h.headers["Mcp-Session-Id"] = "sess-abc-123"
    entrypoint.forward(h, "http://127.0.0.1:18888")
    assert seen["req_session"] == "sess-abc-123"
    assert h.sent_headers.get("Mcp-Session-Id") == "sess-abc-123"
    assert h.sent_headers.get("Content-Type") == "text/event-stream"
