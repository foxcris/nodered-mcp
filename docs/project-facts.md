# Projekt-Fakten — nodered-mcp

Diese Datei sammelt Faktenwissen ohne Regelcharakter. Regeln leben in `AGENTS.md`.

## Packaging

- Das Repository paketiert das PyPI-Paket `ljmerza/nodered-mcp` v2.0.1 (in `requirements.txt` unfixiert, Auflösung ergibt 2.0.1).
- Der Upstream fixiert `fastmcp<3` (>= 2.8) und benötigt Python >= 3.11.
- First-party-Code: nur `entrypoint.py`.

## Node-RED API

- Admin-API `GET`/`POST` `/flows`.
- Header `Node-RED-API-Version: v2` liefert `{flows, rev}` mit optimistischer Nebenläufigkeit (409 bei konfligierenden Schreibvorgängen; `force=true` verwirft `rev`).
- Header `Node-RED-Deployment-Type: full`.
- Nach jedem Deploy wird die zurückgegebene `rev` übernommen.
- Nach abgebrochener Verbindung mitten im Deploy wird per `GET` `/flows` der Zustand verifiziert.
- Authentifizierung per `NODERED_TOKEN`, sofern `adminAuth` gesetzt ist.
- Standard-Backend des Node-RED-Add-ons auf Home Assistant: `127.0.0.1:46836` (Host-Netzwerk, nicht nach außen exponiert).

## Session-Semantik (Upstream)

- Änderungen akkumulieren im Speicher über einen Flows-Snapshot.
- Commit nur via `nodered_session` mit `op=save` oder `op=deploy`.
- Undo-Journal (maximal 20 Einträge; geleert durch `save`, `deploy` und `reload`).
- `reload` verwirft ausstehende Änderungen.
- Staleness-Guard: Datei-Prüfung (`st_mtime_ns`, `st_size`) vor jedem Schreibvorgang; andernfalls `StaleFlowsError`, außer mit `force=true`.
- Layout-Gate bei `save`/`deploy`: verweigert NEU entstandene Fehler auf dem Canvas; bereits bestehende blockieren nie; Override per `allow_overlap`.

## Ports

| Port | Zweck |
|------|-------|
| 8000 | Front-Proxy (exponiert; im Add-on standardmäßig HTTPS; konfigurierbar über `front_port`) |
| 18888 | Kindprozess, nur Loopback |
| 127.0.0.1:46836 | Backend des Node-RED-Add-ons |
| 8080 | Upstream-Tool-Standard (wird überschrieben) |

## Konfiguration

Umgebungsvariablen (Upstream):

| Variable | Bedeutung |
|----------|-----------|
| `NODERED_URL` | Basis-URL der Node-RED-Instanz |
| `NODERED_TOKEN` | Token für die Node-RED-Admin-API |
| `NODERED_FLOWS_PATH` | Pfad zur Flows-Datei |
| `NODERED_CONTAINER` | Container-Name (Docker-Route) |
| `NODERED_CONTAINER_FLOWS_PATH` | Flows-Pfad innerhalb des Containers |
| `NODERED_RESTART_CMD` | Befehl zum Neustart |
| `NODERED_GROUP_STYLE` | Gruppen-Stil |
| `NODERED_READ_ONLY` | Nur-Lese-Modus |
| `NODERED_MCP_TRANSPORT` | Transport: `stdio`/`http`/`sse` |
| `NODERED_MCP_HOST` | MCP-Host |
| `NODERED_MCP_PORT` | MCP-Port |

Add-on-Optionen (`config.yaml`):

| Option | Bedeutung |
|--------|-----------|
| `mcp_auth_token` | Bearer-Token für den Front-Proxy |
| `nodered_url` | URL der Node-RED-Instanz |
| `front_port` | Port des Front-Proxys |
| `ssl` | TLS aktiv (Standard `true`) |
| `certfile` | Zertifikatsdatei |
| `keyfile` | Schlüsseldatei |

## Bekannte Einschränkungen

| Einschränkung | Begründung |
|---------------|------------|
| Upstream fixiert `fastmcp<3` | Zwei CVEs werden in `.trivyignore` mit Begründung ignoriert: CVE-2026-32871 (SSRF, `OpenAPIProvider`) und CVE-2026-27124 (Confused Deputy, `OAuthProxy`); beide sind in fastmcp 3.2.0 behoben; die betroffenen Code-Pfade werden nicht verwendet. |
| Docker-Socket-Route | Funktioniert nur dort, wo Docker existiert. |
| Container läuft als Root | Der HA-Supervisor schreibt `/data/options.json` als Root. |

## Verweise

- `README.md` — Bildübersicht, Trivy-Begründung
- `nodered-mcp/DOCS.md` — vollständige Add-on-Dokumentation
- `nodered-mcp/CHANGELOG.md` — Add-on-Versionen
