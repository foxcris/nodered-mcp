# Changelog

Format: [Keep a Changelog](https://keepachangelog.com/). Neueste Version oben.

## 1.3.10 (2026-12-26)

- docs: adopt project-template rules with retroactive requirements


## 1.3.9 (2026-12-21)

- Automatischer Versions-Bump nach erfolgreichem CI-Build (Image gebaut, Trivy-Scan bestanden).


## 1.3.8 (2026-12-14)

- Automatischer Versions-Bump nach erfolgreichem CI-Build (Image gebaut, Trivy-Scan bestanden).


## 1.3.7 (2026-12-07)

- Automatischer Versions-Bump nach erfolgreichem CI-Build (Image gebaut, Trivy-Scan bestanden).


## 1.3.6 (2026-12-06)

- ci: apt-Sicherheitslayer im Image-Build gegen gha-Cache busten


## 1.3.5 (2026-11-30)

- Automatischer Versions-Bump nach erfolgreichem CI-Build (Image gebaut, Trivy-Scan bestanden).


## 1.3.4 (2026-11-29)

- test: Header-Case in Session-Header-Test korrigieren (urllib capitalize)


## 1.3.0

- HTTPS für den MCP-Endpunkt: Option `ssl` (Default an). Eigene Zertifikate aus
  `/ssl` (`certfile`/`keyfile`, Default `fullchain.pem`/`privkey.pem`), sonst wird
  beim ersten Start ein self-signed Zertifikat persistent in `/data/ssl` erzeugt
  (SAN: localhost, 127.0.0.1, Host-IPs). `ssl: false` = plain HTTP.
- openssl-CLI im Image ergänzt (für die Self-Signed-Erzeugung).

## 1.2.0

- Entrypoint verschlankt: nur noch Front-Proxy (Bearer-Prüfung) vor dem
  MCP-Prozess, der Node-RED direkt per `NODERED_URL` erreicht. Back-Proxy und
  Session-/Token-Refresh entfallen.
- Doku neu geschrieben (nur IST-Stand).

## 1.1.0

- Erstes Add-on-Release: MCP-Server für Node-RED als lokales HA-Add-on
  (Host-Netzwerk, direkter Zugriff auf das Node-RED-Backend `127.0.0.1:46836`,
  kein HA-Ingress nötig).
- GUI-Optionen: `mcp_auth_token` (Bearer-Pflicht, ≥ 16 Zeichen, Start ohne Token
  schlägt fehl), `nodered_url`, `front_port`.
- Sicherheit: `homeassistant_api`/`hassio_api`/`ingress` aus, Bearer-Prüfung auf
  jedem Request, nur LAN.
- Doku (README/DOCS), Übersetzungen (en/de), Icon/Logo, Dockerfile-Labels.
