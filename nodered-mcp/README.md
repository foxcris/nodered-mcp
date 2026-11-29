# nodered-mcp als Home-Assistant-Add-on (lokal)

Läuft im **Host-Netzwerk** des HA-Hosts und spricht Node-RED direkt auf
`127.0.0.1:46836` an (Backend des Addon-nginx, `upstream backend`) — dadurch
braucht es **keinen HA-Ingress und keine HA-Auth** (die seit HA 2023.3.3/2026.x
programmatisch nicht mehr möglich ist). Node-RED selbst hat kein adminAuth
(`http_node` in options.json leer).

## Installation (lokales Add-on)

1. Repo auf den HA-Host bringen (z. B. Samba-Share `addons` oder git clone).
2. HA: *Settings → Add-ons → Add-on Store → ⋮ → Repositories* — lokales Repo hinzufügen.
3. Add-on **nodered-mcp** installieren, Option `mcp_auth_token` setzen (Bearer für MCP-Clients), starten.

## Betrieb

- MCP-Endpunkt: `http://<ha-host>:8000/mcp` (Front-Proxy, Port via `FRONT_PORT`).
  Im LAN direkt erreichbar; für externen Zugriff Reverse-Proxy auf diesen Port.
- Vibe-Config: `url = "http://192.168.3.23:8000/mcp"`, `auth.api_key_env = "MCP_NODERED_TOKEN"` (muss zum Add-on-Token passen).
- **Updates:** Image kommt aus `ghcr.io/foxcris/nodered-mcp:latest` (CI baut bei Push auf main).
  Update = Add-on neu bauen (Supervisor lädt dann das frische ghcr-Image) bzw. `docker pull` + Neustart.
