# Datenschutz & Verschlüsselung

## Grundhaltung

Die Komponente ist rein lokal (`local-only`): Es gibt keine Drittanbieter-Endpunkte und keine Telemetrie. Flows-Daten verbleiben ausschließlich zwischen Node-RED und dem MCP-Client.

## Datenminimierung

| Datenelement | Zweck | Ablageort |
|--------------|-------|-----------|
| `MCP_AUTH_TOKEN` | Authentifizierung Client → Proxy | Umgebungsvariable |
| `NODERED_TOKEN` | Authentifizierung gegenüber Node-RED (`adminAuth`) | Umgebungsvariable |
| TLS-Zertifikate | TLS am Front-Proxy | `/ssl` oder `/data/ssl` |
| `HA_TOKEN` / `HA_PASSWORD` | Werken defensiv aus der Kind-Umgebung entfernt, werden nie verwendet | — |

## Verschlüsselung

- TLS am Front-Proxy: eigene Zertifikate aus `/ssl` oder selbstsignierte, einmalig erzeugte Zertifikate in `/data/ssl` (Gültigkeit 10 Jahre, SANs `localhost`, `127.0.0.1` und die Host-IPs, persistent abgelegt).
- Verbindung Front-Proxy → Kindprozess: nur Loopback (`127.0.0.1:18888`), unverschlüsseltes HTTP innerhalb des Containers.

## Secrets-Handhabung

- Secrets erscheinen nie in Logs oder Exception-Meldungen.
- Token-Vergleich in konstanter Zeit (`hmac.compare_digest`).
- Die Kind-Umgebung wird um `MCP_AUTH_TOKEN`, `HA_TOKEN` und `HA_PASSWORD` bereinigt.
- Leck-Protokoll: sofort melden, Token rotieren, dokumentieren.

## Betrieb

- Nur im LAN betreiben, kein Port-Forwarding (siehe `nodered-mcp/DOCS.md`).
