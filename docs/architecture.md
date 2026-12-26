# Architektur

Dieses Repository ist ein Packaging-/Deployment-Repository (Home-Assistant-Add-on und Docker-Image) um das PyPI-Paket `nodered-mcp` (ljmerza/nodered-mcp, Version 2.0.1). Der Upstream-MCP-Server spricht mit Node-RED. Erster Code im Sinne von Eigenentwicklung ist nur `entrypoint.py`.

## Bausteine

| # | Baustein | Beschreibung |
|---|----------|--------------|
| 1 | `entrypoint.py` (first-party) | Bearer-Auth-Front-Proxy auf Basis eines `ThreadingHTTPServer` auf `0.0.0.0:FRONT_PORT` (Standard 8000). Prüfungen und Verhalten: konstantzeitiger Token-Vergleich (`hmac.compare_digest`); Reverse-Proxy zum Kindprozess mit Weiterleitung aller Non-Hop-by-Hop-Header in beide Richtungen (inkl. `Mcp-Session-Id`, `Mcp-Protocol-Version`, `Accept`); 502-JSON, wenn das Upstream-Ziel nicht erreichbar ist; 500-JSON bei Handler-Exceptions ohne Leakage von Tracebacks; Verwaltung des Kindprozesses (Spawn von `nodered-mcp` auf `127.0.0.1:CHILD_PORT`, Standard 18888; Entfernen von `MCP_AUTH_TOKEN`/`HA_TOKEN`/`HA_PASSWORD` aus der Kind-Umgebung; SIGTERM/SIGINT-Behandlung); TLS über `FRONT_SSL_CERT`/`FRONT_SSL_KEY`; Startup-Guard: Beendigung ohne `NODERED_URL`. |
| 2 | Upstream-MCP-Server (PyPI `nodered-mcp` 2.0.1, `fastmcp<3`) | Stellt 8 Tools bereit: `nodered_query`, `nodered_find_nodes`, `nodered_get_node`, `nodered_edit`, `nodered_group`, `nodered_tab`, `nodered_layout`, `nodered_session`. Details siehe [docs/project-facts.md](project-facts.md). |
| 3 | Node-RED | Admin-API `GET`/`POST` `/flows`; API-Version `v2` mit `rev` (optimistische Nebenläufigkeit); `NODERED_TOKEN` für `adminAuth`. |
| 4 | Container | Basisimage `python:3.12-slim`; Images `ghcr.io/foxcris/nodered-mcp:latest` und `:sha`. |

## Datenfluss

```text
MCP-Client (Bearer)
        |
        v
Front-Proxy (TLS, Bearer-Prüfung)          entrypoint.py
        |
        v
Kindprozess nodered-mcp (Loopback 18888)
        |
        v
Node-RED Admin API
```

## Sicherheit

- Zwei unabhängige Tokens: `MCP_AUTH_TOKEN` für die Authentifizierung Client → Proxy, `NODERED_TOKEN` für Proxy → Node-RED.
- Der Kindprozess sieht das MCP-Token nie.
- Secrets werden aus der Kind-Umgebung entfernt (`MCP_AUTH_TOKEN`, `HA_TOKEN`, `HA_PASSWORD`).

## Betrieb

- CI-Workflow `build-mcp-nodered.yml`: Lint, Build, Unit-Tests im Container-Kontext, Trivy-Gates (`fs` und `image`) mit `--ignore-unfixed` und `.trivyignore`, Push von `latest` und `sha`, Job `bump-addon-version` mit automatischem Patch-Bump unter `[ci skip]`.
- HA-Add-on-Konfiguration `config.yaml`: `host_network`, `ssl` (Standard `true`), `certfile`/`keyfile`, `front_port`.
