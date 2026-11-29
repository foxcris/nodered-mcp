# nodered-mcp (Docker image)

Docker-Image für den MCP-Server [`ljmerza/nodered-mcp`](https://github.com/ljmerza/nodered-mcp)
(MCP-Server für Node-RED: Flows lesen/ändern/deployen via Admin API).

**Empfohlenes Deployment: als lokales Home-Assistant-Add-on** (siehe
[`nodered-mcp/README.md`](nodered-mcp/README.md)). Das Add-on läuft im Host-Netz des
HA-Hosts und spricht das Node-RED-Backend direkt auf `127.0.0.1:46836` an — **kein
HA-Ingress und keine HA-Auth nötig** (programmatischer Ingress-Zugriff ist seit
HA 2023.3.3 nicht mehr möglich, core#89919; der Supervisor lehnt selbst per
WebSocket-API erzeugte Sessions am HTTP-Ingress mit „No valid ingress session" ab).

**Besonderheit dieses Images:** Der Entrypoint (`entrypoint.py`) bietet neben dem
direkten `NODERED_URL`-Weg auch einen Legacy-**Ingress-Weg** für Node-RED als
HA-Add-on hinter `/api/hassio_ingress/<session>/` (Session über die WebSocket-API,
`supervisor/ingress/session` + `validate_session`). **Achtung:** Mit aktuellen
HA-Versionen funktioniert dieser Weg nicht mehr — der HTTP-Ingress akzeptiert die
programmatisch erzeugten Sessions nicht (401, „No valid ingress session“ im
Supervisor-Log). Ein Front-Proxy (Port 8000) prüft
`Authorization: Bearer $MCP_AUTH_TOKEN`, ein Back-Proxy injiziert pro Request das
aktuelle Token — der MCP-Child läuft dadurch ohne Neustart mit rotierenden Sessions.

- **Image:** `ghcr.io/<github-owner>/nodered-mcp:latest` (plus `:sha`-Tags)
- **CI:** `.github/workflows/build-mcp-nodered.yml` — wöchentlich + on push, baut mit
  gha-Cache, **Trivy-Scan** (CRITICAL/HIGH → fail, kein Push), push nach ghcr.io
- **Add-on-Repo:** `repository.yaml` im Root + Add-on in `nodered-mcp/` — in HA als
  Custom-Repository `https://github.com/<owner>/nodered-mcp` hinzufügen.
- **Deploy:** HA-Add-on auf dem HA-Host (Host-Netz, Port 8000). Updates laufen über
  Add-on-Rebuild, das Image kommt frisch aus ghcr.io (CI baut bei Push auf `main`).

## Setup

1. Repo auf GitHub anlegen (public oder mit Packages-Token) und pushen:
   `git remote add origin git@github.com:<owner>/nodered-mcp.git && git push -u origin main`
2. ghcr-Package `nodered-mcp` auf **public** stellen (Repo → Packages → nodered-mcp),
   oder auf dem Docker-Host `docker login ghcr.io`.
3. Image-Quelle im ansible-setup anpassieren: `nodered_mcp_image` in home2.yaml
   (default `ghcr.io/foxcris/nodered-mcp:latest`).

## Lokal testen

```bash
docker build -t nodered-mcp:local .
# statischer Bearer-Token (z. B. aus adminAuth.tokens in der Node-RED settings.js):
docker run --rm -e NODERED_URL=http://localhost:1880 -e NODERED_TOKEN=... -p 8000:8000 nodered-mcp:local
# oder mit Node-RED-User/Passwort — der Entrypoint holt sich selbst ein Token
# (POST /auth/token) und erneuert es zyklisch:
docker run --rm -e NODERED_URL=http://<ha-ip>:1880 \
  -e NODERED_USERNAME=admin -e NODERED_PASSWORD=... -p 8000:8000 nodered-mcp:local
```

## Umgebungsvariablen

| Variable | Pflicht | Bedeutung |
|---|---|---|
| `NODERED_URL` | ja* | Direkte Base-URL der Node-RED Admin API, z. B. `http://<ha-ip>:18800` (Port-Mapping `18800:46836` im Addon — mit Ingress hört der Container auf 46836, nicht 1880) |
| `HA_URL` + `HA_TOKEN` + `HA_INGRESS_ADDON` | ja* | **Legacy, funktioniert mit aktuellen HA nicht mehr:** Ingress-Weg für Node-RED als HA-Addon. Der Entrypoint holt die Session über die WebSocket-API und baut `NODERED_URL` auf `/api/hassio_ingress/<session>` — der HTTP-Ingress lehnt diese Sessions aber ab (401, core#89919). Stattdessen direktes `NODERED_URL` auf den Backend-Port nutzen (Add-on-Deployment) |
| `HA_WS_URL` | nein | Separate WS-URL nur für die Session-Erzeugung (z. B. `ws://<ha-ip>:8123` intern), falls der öffentliche Reverse Proxy WS-Upgrades nicht durchreicht. Datenpfad bleibt `HA_URL` |
| `NODERED_TOKEN` | nein** | Statischer Bearer-Token — dann kein Node-RED-Token-Refresh |
| `NODERED_USERNAME` / `NODERED_PASSWORD` | nein** | Node-RED `adminAuth`-User; Entrypoint holt/erneuert den Token automatisch |
| `TOKEN_REFRESH_SECONDS` | nein | Node-RED-Token-Refresh, Default `21600` (6 h) — muss kürzer sein als `sessionExpiryTime` (Default 7 Tage) |
| `INGRESS_REFRESH_SECONDS` | nein | Ingress-Session-Refresh, Default `600` (10 min) — HA-Ingress-Sessions laufen nach 15 min ab (sliding window) |
| `MCP_AUTH_TOKEN` | **ja** | Bearer-Token für MCP-Clients. Der Front-Proxy auf Port 8000 (exposed) prüft `Authorization: Bearer $MCP_AUTH_TOKEN` und antwortet sonst 401 |
| `FRONT_PORT` | nein | Port des Front-Proxys (exposed), Default `8000` |
| `BACK_PROXY_PORT` | nein | Port des internen Back-Proxys (Node-RED-Token-Injection), Default `18801` |
| `CHILD_PORT` | nein | Port, auf dem `nodered-mcp` lokal hört, Default `18888` |

**Architektur im Container:**

```
MCP-Client → Front-Proxy :8000 (prüft MCP_AUTH_TOKEN) → nodered-mcp :18888 (loopback)
             → Back-Proxy 127.0.0.1:18801 (injiziert Node-RED-Token) → Node-RED
```

**Refresh ohne Neustart:** Der Entrypoint startet `nodered-mcp` genau einmal.
Node-RED-Token/Ingress-Session werden über den Back-Proxy pro Request
injiziert — der MCP-Prozess läuft dauerhaft durch, laufende KI-Sessions und
ungespeicherte Flow-Änderungen (In-Memory-State) bleiben erhalten.

\* entweder `NODERED_URL` **oder** die `HA_*`-Variablen (Legacy-Ingress-Weg —
siehe Warnung in der Tabelle oben).
\*\* Token oder Username+Passwort — oder keines von beidem, wenn Node-RED kein
`adminAuth` hat (wird zur Laufzeit erkannt, dann startet der Server ohne Token).

**Empfohlen für Node-RED als HA-Add-on: direktes `NODERED_URL` auf den Backend-Port**
(Add-on-Deployment, siehe `nodered-mcp/README.md`):

```bash
docker run --rm -p 8000:8000 \
  -e NODERED_URL=http://127.0.0.1:46836 \
  -e MCP_AUTH_TOKEN=<mindestens-16-zeichen> \
  nodered-mcp:local
```

Manueller Ingress-Session-Test (nur zur Diagnose; funktioniert mit aktuellen HA
nicht, siehe oben): `curl -s -X POST http://<ha-ip>:8123/api/hassio/ingress/session \
  -H "Authorization: Bearer <access_token>" -H "Content-Type: application/json" \
  -d '{"addon":"a0d7b954_nodered"}'` → `data.session`, dann
`http://<ha-ip>:8123/api/hassio_ingress/<session>/flows` aufrufen.

## Security / Trivy-Gate

Der CI-Scan (Trivy, CRITICAL/HIGH mit Fix → fail) läuft gegen das gebaute Image.
Bei einem Fail wird der JSON-Report auf den Branch `ci/trivy-report` gepusht und als
Workflow-Artefakt (`trivy-report`) bereitgestellt — Details siehe Run-Seite.

**`.trivyignore` (begründete Ausnahmen):** `nodered-mcp` nutzt von fastmcp nur die
`FastMCP`-Serverklasse mit 8 eigenen Tools (kein `OpenAPIProvider`, kein `OAuthProxy`).
Daher sind ignoriert:

- `CVE-2026-32871` (CRITICAL): SSRF/Path-Traversal im fastmcp-**OpenAPIProvider** —
  Code-Pfad wird von nodered-mcp nicht verwendet.
- `CVE-2026-27124` (HIGH): Confused Deputy im fastmcp-**OAuthProxy** (GitHub OAuth) —
  wird nicht verwendet (Auth gegen Node-RED per Bearer-Token).

Der Fix beider CVEs ist fastmcp 3.2.0; upstream `nodered-mcp 2.0.1` erlaubt nur `fastmcp<3`.
Sobald upstream fastmcp ≥3.2 erlaubt (Dependabot bumpt nodered-mcp), wird der
`.trivyignore` entfernt.
