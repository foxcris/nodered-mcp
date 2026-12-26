# Changelog

Format: [Keep a Changelog](https://keepachangelog.com/de/1.1.0/),
Versionierung nach [SemVer](https://semver.org/).
(Hinweis: das Add-on-CHANGELOG unter `nodered-mcp/CHANGELOG.md` wird
automatisiert von der CI gepflegt.)

## [Unreleased]

### Added

- Retroaktive Anforderungsdokumentation (`docs/requirements.md`,
  REQ-001 bis REQ-011) inkl. Meta-Test zur Abdeckung
- Architektur-, Datenschutz-, Projekt-Fakten- und
  Entscheidungs-Doku (`docs/architecture.md`, `docs/data-protection.md`,
  `docs/project-facts.md`, `docs/decisions.md`)
- AGENTS.md (Template-Regelwerk, Abschnitte 1–13) neu angelegt
- Lint-Job (ruff, gepinnte Kernregeln) in der CI

### Fixed

- unbenutzter `io`-Import in tests/test_entrypoint.py entfernt (F401)
