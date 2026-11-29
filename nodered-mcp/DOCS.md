# nodered-mcp — Dokumentation

MCP-Server (Model Context Protocol) für Node-RED, basierend auf
[`ljmerza/nodered-mcp`](https://github.com/ljmerza/nodered-mcp). Ermöglicht
KI-Clients (z. B. Mistral Vibe) das Lesen, Ändern und Deployen von Node-RED-Flows
über die Node-RED Admin API.

## Installation

1. In Home Assistant: *Einstellungen → Add-ons → Add-on Store → ⋮ → Repositories*
   die URL `https://github.com/foxcris/nodered-mcp` hinzufügen.
2. Das Add-on **nodered-mcp** aus dem Store installieren.
3. Auf dem Tab **Konfiguration** die Optionen setzen (siehe unten) und speichern.
4. Add-on starten.

## Optionen

| Option | Default | Beschreibung |
|---|---|---|
| `mcp_auth_token` | *(leer, Pflicht)* | Bearer-Token für MCP-Clients. Muss mindestens 16 Zeichen lang sein — ohne gültiges Token startet das Add-on nicht. |
| `nodered_url` | `http://127.0.0.1:46836` | Base-URL der Node-RED Admin API. Default ist der Backend-Port des Node-RED-Addons auf dem gleichen Host (`upstream backend` in dessen nginx-Konfiguration). |
| `front_port` | `8000` | Port, auf dem der MCP-Endpunkt auf dem HA-Host lauscht (Host-Netzwerk). |

## MCP-Client einrichten (Beispiel: Mistral Vibe)

```toml
[[mcp_servers]]
name = "nodered"
url = "http://<ha-host>:8000/mcp"
[ mcp_servers.auth]
type = "api_key"
api_key_env = "MCP_NODERED_TOKEN"   # Wert = mcp_auth_token des Add-ons
```

Test auf dem HA-Host:

```bash
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8000/mcp          # -> 401
curl -s -X POST http://127.0.0.1:8000/mcp \
  -H "Authorization: Bearer $MCP_NODERED_TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"test","version":"0"}}}'
```

## Sicherheit

- **Bearer-Pflicht:** Der Front-Proxy auf `front_port` prüft bei jedem Request
  `Authorization: Bearer <mcp_auth_token>` (konstantzeit-Vergleich) und antwortet
  ohne gültigen Token mit `401`.
- **Least Privilege:** `homeassistant_api: false`, `hassio_api: false`,
  `ingress: false` — das Add-on hat keinen Zugriff auf HA-Core- oder
  Supervisor-API und wird nicht im HA-Frontend eingebettet.
- **Nur LAN:** Der Port lauscht auf dem HA-Host im LAN. **Kein Port-Forwarding**
  nach außen einrichten. Für externen Zugriff einen authentifizierten Reverse
  Proxy (z. B. mit zusätzlichem Login) davorschalten.
- **Node-RED selbst** ist nur auf `127.0.0.1:46836` erreichbar (nicht exponiert);
  das Add-on ist die einzige Brücke.

### Warum `host_network`?

Das Node-RED-Add-on läuft selbst im Host-Netzwerk, sein Admin-Backend hört auf
`127.0.0.1:46836`. Der HA-Ingress ist für externe/programmatische Zugriffe seit
HA 2023.3.3 nicht mehr nutzbar (core#89919; der Supervisor lehnt programmatisch
erzeugte Sessions am HTTP-Ingress mit „No valid ingress session" ab). Damit dieses
Add-on Node-RED ohne HA-Ingress und ohne HA-Token erreicht, braucht es das
Host-Netzwerk. Dafür verzichtet es auf Ingress, HA-API-Zugriff und Port-Mappings
und ist per Bearer-Token abgesichert.

## Architektur

```
MCP-Client → Front-Proxy :front_port (prüft Bearer-Token, 401 sonst)
           → nodered-mcp :18888 (loopback only)
           → Back-Proxy 127.0.0.1:18801 → NODERED_URL (Node-RED Admin API)
```

Der MCP-Prozess läuft dauerhaft; es gibt keine Session-Rotation.

## Updates

Das Add-on baut sein Image aus `ghcr.io/foxcris/nodered-mcp:latest` (CI baut bei
Push auf `main`). Update = Add-on im Supervisor neu bauen (Rebuild), dann neu
starten.

## Bekannte Einschränkungen

- Läuft nur sinnvoll auf dem gleichen Host wie das Node-RED-Add-on
  (default `nodered_url` = `127.0.0.1:46836`). Für Remote-Node-RED `nodered_url`
  anpassen (dann ggf. ohne Host-Netz betreibbar, hier aber bewusst mit Host-Netz).
- Node-RED muss ohne `adminAuth` laufen oder der Zugriff muss über
  `nodered_url` auf ein erreichbares, token-freies Backend zeigen — bei aktivem
  `adminAuth` (httpNode.username/password in den Node-RED-Optionen) wird ein
  Node-RED-Token benötigt, den dieses Add-on nicht verwaltet.

## Support / Bugs

Issues bitte auf GitHub: <https://github.com/foxcris/nodered-mcp/issues>
