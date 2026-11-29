"""Unit-Tests für entrypoint.py — HA-Ingress per WebSocket, Guard, URL-Bau.

Env wird vor dem Import gesetzt (Modul liest Env auf Modulebene).
"""
import importlib
import json
import os
import sys

import pytest

os.environ.update({
    "HA_URL": "https://ha.example.test",
    "HA_TOKEN": "llat-test",
    "HA_INGRESS_ADDON": "a0d7b954_nodered",
    "MCP_AUTH_TOKEN": "secret",
})
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import entrypoint  # noqa: E402


class FakeWS:
    """Minimaler Fake für websockets.sync.client.connect."""

    def __init__(self, incoming):
        self.incoming = list(incoming)
        self.sent = []

    def recv(self):
        return self.incoming.pop(0)

    def send(self, data):
        self.sent.append(json.loads(data))

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def _ws_messages(session="sess123", validate_ok=True):
    return [
        json.dumps({"type": "auth_required", "ha_version": "2026.11"}),
        json.dumps({"type": "auth_ok", "ha_version": "2026.11"}),
        json.dumps({"id": 1, "type": "result", "success": True,
                    "result": {"session": session}}),
        json.dumps({"id": 2, "type": "result", "success": validate_ok,
                    "result": None, "error": None if validate_ok else {"code": "x"}}),
    ]


def test_fetch_ingress_session_happy_path(monkeypatch):
    fake = FakeWS(_ws_messages())
    import websockets.sync.client
    monkeypatch.setattr(websockets.sync.client, "connect", lambda url, **kw: fake)

    session = entrypoint.fetch_ingress_session()

    assert session == "sess123"
    # WS-Auth mit LLAT
    assert fake.sent[0] == {"type": "auth", "access_token": "llat-test"}
    # slug (nicht addon!) + validate_session
    assert fake.sent[1]["type"] == "supervisor/ingress/session"
    assert fake.sent[1]["slug"] == "a0d7b954_nodered"
    assert "addon" not in fake.sent[1]
    assert fake.sent[2]["type"] == "supervisor/ingress/validate_session"
    assert fake.sent[2]["session"] == "sess123"


def test_fetch_ingress_session_ws_url(monkeypatch):
    seen = {}
    fake = FakeWS(_ws_messages())
    import websockets.sync.client

    def fake_connect(url, **kw):
        seen["url"] = url
        return fake

    monkeypatch.setattr(websockets.sync.client, "connect", fake_connect)
    entrypoint.fetch_ingress_session()
    assert seen["url"] == "wss://ha.example.test/api/websocket"


def test_fetch_ingress_session_auth_failure(monkeypatch):
    fake = FakeWS([
        json.dumps({"type": "auth_required"}),
        json.dumps({"type": "auth_invalid", "message": "bad token"}),
    ])
    import websockets.sync.client
    monkeypatch.setattr(websockets.sync.client, "connect", lambda url, **kw: fake)
    with pytest.raises(RuntimeError, match="WS-Auth fehlgeschlagen"):
        entrypoint.fetch_ingress_session()


def test_fetch_ingress_session_command_failure(monkeypatch):
    fake = FakeWS([
        json.dumps({"type": "auth_required"}),
        json.dumps({"type": "auth_ok"}),
        json.dumps({"id": 1, "type": "result", "success": False,
                    "error": {"code": "invalid_format", "message": "slug fehlt"}}),
    ])
    import websockets.sync.client
    monkeypatch.setattr(websockets.sync.client, "connect", lambda url, **kw: fake)
    with pytest.raises(RuntimeError, match="ingress/session fehlgeschlagen"):
        entrypoint.fetch_ingress_session()


def test_fetch_ingress_session_validate_failure(monkeypatch):
    fake = FakeWS(_ws_messages(validate_ok=False))
    import websockets.sync.client
    monkeypatch.setattr(websockets.sync.client, "connect", lambda url, **kw: fake)
    with pytest.raises(RuntimeError, match="validate_session fehlgeschlagen"):
        entrypoint.fetch_ingress_session()


def test_ingress_base_url():
    assert entrypoint.ingress_base_url("abc") == \
        "https://ha.example.test/api/hassio_ingress/abc"


def test_main_guard_exits_without_env(monkeypatch):
    monkeypatch.setattr(entrypoint, "NODERED_URL", "")
    monkeypatch.setattr(entrypoint, "HA_URL", "")
    with pytest.raises(SystemExit):
        entrypoint.main()
