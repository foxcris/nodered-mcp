# nodered-mcp als Home-Assistant-Add-on (lokal)

Läuft im **Host-Netzwerk** des HA-Hosts und spricht Node-RED direkt auf
`127.0.0.1:46836` an (Backend des Node-RED-Addons, `upstream backend` in dessen
nginx.conf — verifiziert: `GET /flows` → 200 ohne Auth, da `http_node` in den
Addon-Optionen leer ist). Dadurch braucht es **keinen HA-Ingress und keine
HA-Auth** (programmatisch seit HA 2023.3.3/2026.x nicht mehr möglich).

## Installation

1. HA: *Settings → Add-ons → Add-on Store → ⋮ → Repositories* →
   `https://github.com/foxcris/nodered-mcp` hinzufügen. (Voraussetzung: `repository.yaml`
   im Repo-Root — ohne diese Datei meldet der Supervisor „not a valid app repository".)
2. Add-on **nodered-mcp** aus dem Store installieren, Optionen konfigurieren, starten.
3. Vibe-Client: `url = "http://<ha-host>:8000/mcp"` mit `auth.api_key_env = "MCP_NODERED_TOKEN"`
   (Wert = `mcp_auth_token` des Add-ons).

## Konfiguration (GUI-Optionen)

| Option | Default | Bedeutung |
|---|---|---|
| `mcp_auth_token` | *(leer, Pflicht)* | Bearer-Token für MCP-Clients; < 16 Zeichen → Add-on startet nicht |
| `nodered_url` | `http://127.0.0.1:46836` | Node-RED Admin API (Backend-Port des Addons) |
| `front_port` | `8000` | Port des MCP-Endpunkts auf dem HA-Host (Host-Netz) |

## Sicherheit

- **Bearer-Pflicht:** Front-Proxy auf `front_port` antwortet ohne gültigen
  `Authorization: Bearer <mcp_auth_token>` mit 401; Token-Mindestlänge 16 wird
  beim Start hart geprüft.
- **Least Privilege:** `homeassistant_api: false`, `hassio_api: false`, `ingress: false` —
  das Add-on braucht keinen HA-/Supervisor-Zugriff.
- **Nur LAN:** Port lauscht auf dem HA-Host im LAN; **kein Port-Forwarding** nach außen
  einrichten. Wer von außen dran will, hängt einen authentifizierten Reverse Proxy davor.
- **Node-RED selbst** hängt nur an `127.0.0.1:46836` (nicht exponiert).
## Updates

Das Add-on-Image baut `FROM ghcr.io/foxcris/nodered-mcp:latest` (CI baut bei Push auf
`main`). Update = Add-on im Supervisor neu bauen/laden → frisches ghcr-Image.
