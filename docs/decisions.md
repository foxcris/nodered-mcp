# Architektur-Entscheidungen (ADR)

Format: DEC-###, Status, Kontext, Entscheidung, Konsequenzen, Quellen.

## DEC-001: Konformität mit HA-Add-on-Vorgaben

**Status:** angenommen

**Kontext:** Das Repo vertreibt den MCP-Server als Home-Assistant-Add-on
(`repository.yaml`, `nodered-mcp/config.yaml`). Der Add-on-Weg hat
offizielle Struktur- und Meta-Vorgaben. (Kein HACS-Teil: dieses Repo
enthält keine Custom-Integration.)

**Entscheidung:** Das Projekt hält sich an die offiziellen Vorgaben
für HA-Add-ons (developers.home-assistant.io). Die daraus abgeleitete,
projektverbindliche Anforderung ist als REQ-011 im Anforderungskatalog
erfasst — die externen Dokumente werden nicht kopiert, sondern
verlinkt (Drift-Schutz).

**Konsequenzen:** Struktur- und Meta-Änderungen (repository.yaml,
config.yaml, Dockerfile) sind an REQ-011 zu prüfen; Upstream-Änderungen
der Guidelines erfordern Nachziehen der REQs.

**Quellen:**
- https://developers.home-assistant.io/docs/add-ons/repository
- https://developers.home-assistant.io/docs/add-ons (Entwicklung)

## DEC-002: Packaging-Strategie — Upstream-Paket statt Fork

**Status:** angenommen

**Kontext:** Der MCP-Server existiert als gepflegtes PyPI-Paket
(`nodered-mcp`, ljmerza). Ein Fork würde Wartungskosten erzeugen und
Upstream-Updates erschweren; die fehlende Bearer-Auth lässt sich
vor den Server schalten.

**Entscheidung:** Das PyPI-Paket wird unverändert als Abhängigkeit
ausgeliefert (`requirements.txt`, via Dependabot aktuell gehalten).
First-party-Code ist ausschließlich der Front-Proxy (`entrypoint.py`):
Bearer-Auth, TLS, Header-Durchleitung, Secret-Stripping, Child-Management.
Upstream-Funktionen werden als Fakten dokumentiert
(`docs/project-facts.md`), nicht als eigene Anforderungen.

**Konsequenzen:** Upstream-Features/Bugfixes landen über Dependabot +
CI (inkl. Trivy-Gates), nicht durch eigene Code-Änderungen;
Upstream-Einschränkungen (z. B. `fastmcp<3`) gelten auch hier und
werden als Fakten mit Begründung dokumentiert.
