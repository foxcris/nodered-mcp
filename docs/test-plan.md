# Testplan

Zuordnung Tests ↔ Anforderungen. Der Meta-Test
`tests/test_requirements_coverage.py` prüft, dass jede `REQ-###` aus
`docs/requirements.md` in `tests/` referenziert wird.

## Testorganisation

| Datei | Inhalt |
|-------|--------|
| `tests/test_entrypoint.py` | Front-Proxy: Bearer-Auth, Token-freier Betrieb, Child-Env/Secret-Stripping, Start-Guard, TLS, Fehlerpfade (502/500/pass-through), Header-Durchleitung |

Hinweis: Env wird vor dem Import gesetzt (`entrypoint.py` liest Env
auf Modulebene); `test_forward_*` faken `urllib.request.urlopen`.

## Traceability

Die vollständige Zuordnung REQ ↔ Tests steht in
`docs/requirements.md` (Spalte „Abgedeckt durch"); die Tests selbst
tragen ihre REQ-ID als Kommentar (`# REQ-###`) über der
Testfunktion.

## Regeln

- Neue Funktionalität kommt mit Tests; der REQ-Kommentar ist Pflicht
  (sonst failt der Meta-Test).
- Nicht automatisiert prüfbare Anforderungen (REQ-008…011: CI,
  Container, Add-on-Metadaten) stehen im Abschnitt „Nicht testbare
  Anforderungen" und werden über die CI bzw. manuell verifiziert.
- Ausführen: `python -m pytest tests/ -q` (lokal) bzw. der
  Test-Schritt im CI-Workflow `build-mcp-nodered.yml`.
