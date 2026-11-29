# nodered-mcp

MCP-Server (Model Context Protocol) für **Node-RED** — ermöglicht KI-Clients das
Lesen, Ändern und Deployen von Flows über die Node-RED Admin API. Basierend auf
[`ljmerza/nodered-mcp`](https://github.com/ljmerza/nodered-mcp).

Läuft im **Host-Netzwerk** des HA-Hosts und spricht das Node-RED-Add-on direkt auf
`127.0.0.1:46836` an — **kein HA-Ingress und kein HA-Token nötig**. Abgesichert per
Bearer-Pflicht (`mcp_auth_token`, ≥ 16 Zeichen), ohne HA-/Supervisor-API-Zugriff,
nur im LAN erreichbar.

**Vollständige Doku siehe DOCS.md** (Installation, Optionen, Sicherheit,
Client-Einrichtung, Architektur, Einschränkungen).

Schnellstart: Add-on installieren → Option `mcp_auth_token` setzen → starten →
MCP-Client mit `http://<ha-host>:8000/mcp` und `Authorization: Bearer <mcp_auth_token>`
verbinden.
