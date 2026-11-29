# nodered-mcp

MCP-Server (Model Context Protocol) für **Node-RED** — ermöglicht KI-Clients das
Lesen, Ändern und Deployen von Flows über die Node-RED Admin API. Basierend auf
[`ljmerza/nodered-mcp`](https://github.com/ljmerza/nodered-mcp).

Das Add-on läuft im **Host-Netzwerk** des HA-Hosts und spricht das Node-RED-Add-on
direkt auf dessen Backend-Port an (`127.0.0.1:46836`, Default von `nodered_url`).
Abgesichert per Bearer-Pflicht (`mcp_auth_token`, ≥ 16 Zeichen), ohne Zugriff auf
HA-Core-/Supervisor-API, nur im LAN erreichbar.

**Vollständige Doku siehe DOCS.md** (Installation, Optionen, Sicherheit,
Client-Einrichtung, Architektur).

Schnellstart: Add-on installieren → Option `mcp_auth_token` setzen → starten →
MCP-Client mit `https://<ha-host>:8000/mcp` (self-signed: TLS-Prüfung überspringen)
und `Authorization: Bearer <mcp_auth_token>` verbinden.
