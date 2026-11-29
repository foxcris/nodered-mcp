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


def test_authorized_with_valid_token():
    assert entrypoint.authorized(Headers("Bearer secret")) is True


def test_authorized_rejects_wrong_or_missing_token():
    assert entrypoint.authorized(Headers("Bearer wrong")) is False
    assert entrypoint.authorized(Headers()) is False
    assert entrypoint.authorized(Headers("secret")) is False


def test_authorized_open_when_no_token_configured(monkeypatch):
    monkeypatch.setattr(entrypoint, "MCP_AUTH_TOKEN", "")
    assert entrypoint.authorized(Headers()) is True


def test_child_env_points_directly_at_nodered_and_strips_secrets(monkeypatch):
    monkeypatch.setenv("MCP_AUTH_TOKEN", "secret")
    monkeypatch.setenv("HA_TOKEN", "llat")
    monkeypatch.setenv("NODERED_TOKEN", "nr-token")
    env = entrypoint.child_env()
    assert env["NODERED_URL"] == "http://127.0.0.1:46836"  # direkt, kein Proxy
    assert env["NODERED_TOKEN"] == "nr-token"
    assert env["NODERED_MCP_HOST"] == "127.0.0.1"
    assert env["NODERED_MCP_PORT"] == str(entrypoint.CHILD_PORT)
    assert "MCP_AUTH_TOKEN" not in env
    assert "HA_TOKEN" not in env


def test_main_guard_exits_without_nodered_url(monkeypatch):
    monkeypatch.setattr(entrypoint, "NODERED_URL", "")
    with pytest.raises(SystemExit):
        entrypoint.main()
