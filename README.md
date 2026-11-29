# nodered-mcp (Docker image)

Docker-Image für den MCP-Server [`ljmerza/nodered-mcp`](https://github.com/ljmerza/nodered-mcp)
(MCP-Server für Node-RED: Flows lesen/ändern/deployen via Admin API).

- **Image:** `ghcr.io/<github-owner>/nodered-mcp:latest` (plus `:sha`-Tags)
- **CI:** `.github/workflows/build-mcp-nodered.yml` — wöchentlich + on push, baut mit
  gha-Cache, **Trivy-Scan** (CRITICAL/HIGH → fail, kein Push), push nach ghcr.io
- **Dependabot:** wöchentliche PRs für Base-Image, pip-Deps, Actions
- **Deploy:** im ansible-setup-Repo (home2.yaml, Tag `setup-mcp-nodered`) läuft der
  Container; watchtower aktualisiert ihn automatisch per Digest.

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
| `HA_URL` + `HA_USERNAME` + `HA_PASSWORD` + `HA_INGRESS_ADDON` | ja* | Ingress-Weg: `HA_URL=http://<ha-ip>:8123`, `HA_USERNAME`/`HA_PASSWORD` = HA-Login (beliebiger User mit Panel-Zugriff auf das Addon; Admin nicht zwingend nötig), `HA_INGRESS_ADDON=a0d7b954_nodered`. Entrypoint holt sich per Login-Flow (`/auth/login` + `/auth/token`) einen Access-Token, erstellt damit per `POST /api/hassio/ingress/session` eine Session und baut `NODERED_URL` selbst. **LLAT (`HA_TOKEN`) funktioniert nicht**: seit HA Core 2023.3.3 lehnt `/api/hassio/ingress/session` Long-Lived Access Tokens mit 401 ab (home-assistant/core#89919) |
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

\* entweder `NODERED_URL` **oder** die `HA_*`-Variablen (Ingress-Weg).
\*\* Token oder Username+Passwort — oder keines von beidem, wenn Node-RED kein
`adminAuth` hat (wird zur Laufzeit erkannt, dann startet der Server ohne Token).

**Beispiel Ingress-Weg (Node-RED-Addon mit Ingress, kein Port-Mapping nötig):**

```bash
docker run --rm -p 8000:8000 \
  -e HA_URL=http://<ha-ip>:8123 \
  -e HA_USERNAME=<ha-user> -e HA_PASSWORD=<ha-pass> \
  -e HA_INGRESS_ADDON=a0d7b954_nodered \
  nodered-mcp:local
```

Manueller Session-Test (Login-Flow — ein LLAT bekommt 401, siehe core#89919; zuerst `POST /auth/login` + `POST /auth/token` für einen access_token): `curl -s -X POST http://<ha-ip>:8123/api/hassio/ingress/session \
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
