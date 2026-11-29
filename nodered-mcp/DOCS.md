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
| `nodered_url` | `http://127.0.0.1:46836` | Base-URL der Node-RED Admin API. Default ist der Backend-Port des Node-RED-Add-ons auf dem gleichen Host. |
| `front_port` | `8000` | Port, auf dem der MCP-Endpunkt auf dem HA-Host lauscht (Host-Netzwerk). |
| `ssl` | `true` | MCP-Endpunkt per **HTTPS** ausliefern. |
| `certfile` | `fullchain.pem` | Eigenes Zertifikat aus dem HA-ssl-Ordner (`/ssl`). Nur wirksam, wenn `ssl` an und beide Dateien existieren. |
| `keyfile` | `privkey.pem` | Privater Schlüssel zu `certfile` aus `/ssl`. |

### TLS / Zertifikate

- `ssl: true` (Default): Der Endpunkt ist `https://<ha-host>:8000/mcp`.
- Liegen `/ssl/<certfile>` und `/ssl/<keyfile>` (z. B. eigene CA oder Let's
  Encrypt über den HA-ssl-Ordner, erreichbar via Samba-Share `ssl`), werden diese
  verwendet.
- Sonst erzeugt das Add-on beim ersten Start ein **self-signed Zertifikat**
  (`/data/ssl/cert.pem`, Key `/data/ssl/key.pem`, 10 Jahre gültig, SAN:
  `localhost`, `127.0.0.1` + Host-IPs) und belässt es persistent in `/data`.
- `ssl: false` schaltet auf plain HTTP um.
- Clients mit self-signed Zertifikat müssen die TLS-Verifizierung überspringen
  (z. B. `verify=false` / „insecure skip verify").

## MCP-Client einrichten (Beispiel: Mistral Vibe)

```toml
[[mcp_servers]]
name = "nodered"
url = "https://<ha-host>:8000/mcp"   # mit ssl=false: http://...
[ mcp_servers.auth]
type = "api_key"
api_key_env = "MCP_NODERED_TOKEN"   # Wert = mcp_auth_token des Add-ons
```

Bei self-signed Zertifikat muss der Client die TLS-Prüfung überspringen
(„insecure"/verify=false), oder du hinterlegst eigene Zertifikate in `/ssl`
(siehe Optionen).

Test auf dem HA-Host (bei self-signed mit `-k`):

```bash
curl -sk -o /dev/null -w '%{http_code}\n' https://127.0.0.1:8000/mcp        # -> 401
curl -sk -X POST https://127.0.0.1:8000/mcp \
  -H "Authorization: Bearer $MCP_NODERED_TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"test","version":"0"}}}'
```

## Architektur

```
MCP-Client → Front-Proxy :front_port (HTTPS wenn ssl an, prüft Bearer-Token, 401 sonst)
           → nodered-mcp 127.0.0.1:18888 (loopback only, plain HTTP)
           → nodered_url (Node-RED Admin API)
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
  Proxy davorschalten.
- **Node-RED selbst** ist nur auf `127.0.0.1:46836` erreichbar (nicht exponiert);
  das Add-on ist die einzige Brücke.

### Warum `host_network`?

Das Node-RED-Add-on läuft im Host-Netzwerk des HA-Hosts, sein Admin-Backend hört
auf `127.0.0.1:46836`. Dieses Add-on braucht daher ebenfalls das Host-Netzwerk, um
Node-RED direkt zu erreichen. Dafür verzichtet es auf Ingress, HA-API-Zugriff und
Port-Mappings und ist per Bearer-Token abgesichert.

## Voraussetzungen

- Node-RED als Add-on auf dem gleichen Host, Admin-Backend ohne `adminAuth`
  (Default des Node-RED-Add-ons). Bei aktivem `adminAuth` ist der Backend-Port
  nicht token-frei erreichbar — dann `nodered_url` auf eine entsprechend
  erreichbare URL anpassen.

## Updates

Das Add-on baut sein Image aus `ghcr.io/foxcris/nodered-mcp:latest` (CI baut bei
Push auf `main`). Update = Add-on im Supervisor neu bauen (Rebuild), dann neu
starten.

## Support / Bugs

Issues bitte auf GitHub: <https://github.com/foxcris/nodered-mcp/issues>
