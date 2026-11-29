# nodered-mcp (Docker image)

Docker-Image für den MCP-Server [`ljmerza/nodered-mcp`](https://github.com/ljmerza/nodered-mcp)
(MCP-Server für Node-RED: Flows lesen/ändern/deployen via Admin API), mit einem
vorgeschalteten **Bearer-Auth-Front-Proxy**.

**Empfohlenes Deployment: als Home-Assistant-Add-on** — siehe
[`nodered-mcp/`](nodered-mcp/) (Add-on-Verzeichnis mit `config.yaml`, Doku,
Icon). Das Add-on läuft im Host-Netz des HA-Hosts und spricht das Node-RED-Add-on
direkt auf dessen Backend-Port (`127.0.0.1:46836`) an.

## Architektur

```
MCP-Client → Front-Proxy :FRONT_PORT (prüft Bearer MCP_AUTH_TOKEN, sonst 401)
           → nodered-mcp 127.0.0.1:CHILD_PORT (loopback only)
           → NODERED_URL (Node-RED Admin API)
```

Der Front-Proxy (`entrypoint.py`) leitet nur authentifizierte Requests an den
MCP-Prozess weiter. Der MCP-Prozess spricht Node-RED direkt an — es gibt keinen
weiteren Proxy.

- **Image:** `ghcr.io/<github-owner>/nodered-mcp:latest` (plus `:sha`-Tags)
- **CI:** `.github/workflows/build-mcp-nodered.yml` — wöchentlich + on push, baut mit
  gha-Cache, **Trivy-Scan** (CRITICAL/HIGH → fail, kein Push), push nach ghcr.io
- **Dependabot:** wöchentliche PRs für Base-Image, pip-Deps, Actions

## Lokal testen

```bash
docker build -t nodered-mcp:local .
docker run --rm -p 8000:8000 \
  -e NODERED_URL=http://127.0.0.1:1880 \
  -e MCP_AUTH_TOKEN=<mindestens-16-zeichen> \
  nodered-mcp:local
```

## Umgebungsvariablen

| Variable | Pflicht | Bedeutung |
|---|---|---|
| `NODERED_URL` | ja | Base-URL der Node-RED Admin API, z. B. `http://127.0.0.1:46836` |
| `NODERED_TOKEN` | nein | Bearer-Token für Node-RED, falls dort `adminAuth` aktiv ist |
| `MCP_AUTH_TOKEN` | ja (Add-on erzwingt ≥ 16 Zeichen) | Bearer-Token für MCP-Clients. Der Front-Proxy prüft `Authorization: Bearer $MCP_AUTH_TOKEN` bei jedem Request und antwortet sonst `401`. Leer = Endpunkt offen (nur lokales Testing) |
| `FRONT_PORT` | nein | Port des MCP-Endpunkts (exposed), Default `8000` |
| `CHILD_PORT` | nein | Loopback-Port des MCP-Prozesses, Default `18888` |
| `FRONT_SSL_CERT` / `FRONT_SSL_KEY` | nein | TLS-Zertifikat + Key für den Front-Proxy; gesetzt → Endpunkt ist HTTPS (im Add-on: self-signed Default oder eigene Zertifikate aus `/ssl`), sonst plain HTTP |

## Security / Trivy-Gate

Der CI-Scan (Trivy, CRITICAL/HIGH mit Fix → fail) läuft gegen das gebaute Image.
Bei einem Fail wird der JSON-Report auf den Branch `ci/trivy-report` gepusht und als
Workflow-Artefakt (`trivy-report`) bereitgestellt — Details siehe Run-Seite.

**`.trivyignore` (begründete Ausnahmen):** `nodered-mcp` nutzt von fastmcp nur die
`FastMCP`-Serverklasse mit eigenen Tools (kein `OpenAPIProvider`, kein `OAuthProxy`).
Daher sind ignoriert:

- `CVE-2026-32871` (CRITICAL): SSRF/Path-Traversal im fastmcp-**OpenAPIProvider** —
  Code-Pfad wird von nodered-mcp nicht verwendet.
- `CVE-2026-27124` (HIGH): Confused Deputy im fastmcp-**OAuthProxy** (GitHub OAuth) —
  wird nicht verwendet (Auth gegen Node-RED per Bearer-Token).

Der Fix beider CVEs ist fastmcp 3.2.0; upstream `nodered-mcp 2.0.1` erlaubt nur `fastmcp<3`.
Sobald upstream fastmcp ≥3.2 erlaubt (Dependabot bumpt nodered-mcp), wird der
`.trivyignore` entfernt.
