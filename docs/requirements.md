# Anforderungsdokumentation

Retroaktive Erfassung (Stand: Template-Adoption 2026-12). Scope:
**first-party-Code** dieses Packaging-Repos — `entrypoint.py`
(Front-Proxy) und die Add-on-Paketierung. Der upstream MCP-Server
(PyPI `nodered-mcp` 2.0.1) ist Drittanbieter-Code; dessen Funktionen
sind als Fakten in `docs/project-facts.md` dokumentiert, nicht als
eigene Anforderungen (siehe DEC-002).

Jede Anforderung hat eine stabile ID (`REQ-###`) und einen
zugeordneten Test; die Tests referenzieren ihre REQ-ID im Kommentar
(`# REQ-###`).

## funktionale Anforderungen

| ID | Titel | Beschreibung | Status | Abgedeckt durch |
|----|-------|--------------|--------|-----------------|
| REQ-001 | Bearer-Auth | Jeder Request am Front-Proxy braucht `Authorization: Bearer <MCP_AUTH_TOKEN>`; Vergleich constant-time (`hmac.compare_digest`); sonst 401 JSON. | umgesetzt | `test_authorized_with_valid_token`, `test_authorized_rejects_wrong_or_missing_token` |
| REQ-002 | Token-freier Betrieb | Ohne konfigurierten Token ist der Endpunkt offen; beim Start wird eine Warnung geloggt (nur lokales Testen). | umgesetzt | `test_authorized_open_when_no_token_configured` |
| REQ-003 | Header-Durchleitung | Alle Non-Hop-by-Hop-Header laufen in beide Richtungen — inkl. `Mcp-Session-Id`, `Mcp-Protocol-Version`, `Accept` (fastmcp-Pflicht). | umgesetzt | `test_forward_passes_accept_header`, `test_forward_relays_session_headers_both_ways` |
| REQ-004 | Fehlerpfade ohne Leak | Upstream unerreichbar → 502 JSON; Handler-Exception → 500 JSON (nie Traceback); HTTP-Fehler (401/404/…) pass-through mit Status + Body. | umgesetzt | `test_forward_502_on_upstream_unreachable`, `test_forward_passes_http_error_through` |
| REQ-005 | Child-Prozess-Isolation | Der `nodered-mcp`-Child-Prozess läuft auf 127.0.0.1 (Loopback), http-Transport erzwungen; Env gestrippt um `MCP_AUTH_TOKEN`, `HA_TOKEN`, `HA_PASSWORD` — das Child sieht das MCP-Token nie. | umgesetzt | `test_child_env_points_directly_at_nodered_and_strips_secrets` |
| REQ-006 | TLS am Front | `FRONT_SSL_CERT`/`FRONT_SSL_KEY` gesetzt → HTTPS; unladbares Zertifikat → Exit mit Meldung; ohne Env → plain HTTP. | umgesetzt | `test_ssl_context_none_without_env`, `test_ssl_context_bad_cert_exits_with_message`, `test_ssl_context_self_signed_roundtrip` |
| REQ-007 | Startup-Guard | Ohne `NODERED_URL` beendet sich der Proxy beim Start (Exit). | umgesetzt | `test_main_guard_exits_without_nodered_url` |

## Nicht testbare Anforderungen

| ID | Titel | Beschreibung | Letzte Prüfung |
|----|-------|--------------|----------------|
| REQ-008 | Container-Bereitstellung | Docker-Image (python:3.12-slim), Build mit APT_BUST, Push nach ghcr.io (`latest` + Commit-SHA). Verifikation über die CI-Pipeline. | 2026-12 (CI-Run) |
| REQ-009 | Trivy-Sicherheitsgates | fs- + Image-Scan mit CRITICAL/HIGH = Fail, `--ignore-unfixed`, `.trivyignore` nur mit Begründung; Report-Artefakt + `ci/trivy-report`-Branch. | 2026-12 (CI-Run) |
| REQ-010 | Release-Automatisierung | CI-Job bump-addon-version: Patch-Bump in `nodered-mcp/config.yaml` + CHANGELOG-Eintrag, Commit mit `[ci skip]`. | 2026-12 (CI-Run) |
| REQ-011 | HA-Add-on-Konformität | Add-on-Struktur und Metadaten entsprechen den offiziellen Vorgaben (repository.yaml, config.yaml-Schema mit Optionen/Version, TLS-Handling, host_network); geprüft gegen die Quellen in DEC-001. | — |
