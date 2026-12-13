# Superhirn + Claude-Console-Orchestrator

Zweiter Orchestrator-Provider neben `deepseek-v4-pro`: Plan, Review und Report
laufen nicht über eine HTTP-API, sondern über einen Datei-Handoff an den
Claude-Code-Agenten, der in derselben Konsole läuft, in der `superhirn.py`
gestartet wurde. Kein `ANTHROPIC_API_KEY`, kein Netzwerk-Call für diese Rolle.

Gedacht zum Testen/Vergleichen der Orchestrator-Qualität — nicht als
dauerhafter Ersatz für `deepseek-v4-pro` in unbeaufsichtigten Läufen, da der
Lauf blockiert, bis jemand antwortet.

## Aktivieren

```bash
export SUPERHIRN_ORCHESTRATOR_PROVIDER="claude_console"
python3 superhirn.py "Audit das Projekt" --path /srv/app --task audit --mode autonomous
```

Ohne diese Variable (oder mit `deepseek`) bleibt alles wie bisher — 0
Verhaltensänderung.

Optional:
- `SUPERHIRN_CLAUDE_CONSOLE_DIR` (Default `sessions/claude_console`)
- `SUPERHIRN_CLAUDE_CONSOLE_TIMEOUT_SECONDS` (Default `1800`)
- `SUPERHIRN_CLAUDE_CONSOLE_POLL_SECONDS` (Default `2`)

## Ablauf

1. Sobald der Orchestrator plant, reviewt oder den Report schreibt, erscheint
   unter `sessions/claude_console/` eine Datei wie `plan-<timestamp>.request.json`:
   ```json
   {"role": "plan", "system_prompt": "...", "prompt": "..."}
   ```
2. Als Claude-Code-Agent diese Datei lesen und je nach `role` genau die
   Orchestrator-Rolle für diese eine Antwort übernehmen:
   - `plan` — den Auftrag in Researcher-Schritt(e) (`agent: "gemini"`) und/oder
     Coder-Schritt(e) (`agent: "deepseek"`) einteilen.
   - `review` — den mitgelieferten Worker-Output gegen die Rubrik
     (Spec/Quality/Consistency) prüfen.
   - `report` — Plan, Research, Code-Metadaten und Reviews zu einem knappen
     Markdown-Report zusammenfassen.
   Das erwartete JSON-Schema steht im `prompt`-Feld der Request-Datei.
3. Antwort als gleichnamige `...response.json` im selben Ordner ablegen:
   ```json
   {"content": "{\"summary\": \"...\", \"steps\": [...]}"}
   ```
   `content` ist der rohe JSON-Text, genau wie ihn `deepseek-v4-pro` sonst
   liefern würde — kein Markdown-Fence nötig, wird beim Parsen toleriert.
4. Sobald die Response-Datei existiert, macht `superhirn.py` weiter. Bei
   Erfolg werden Request und Response nach `sessions/claude_console/archive/`
   verschoben.

HITL Checkpoint 1 (Plan-Freigabe) und Checkpoint 2 (Write-Freigabe) laufen
unverändert über das CLI — unabhängig davon, welcher Provider den Plan/das
Review geliefert hat.

## Timeout

Kommt innerhalb von `SUPERHIRN_CLAUDE_CONSOLE_TIMEOUT_SECONDS` keine Antwort,
bricht der Lauf mit `TimeoutError` ab und nennt den Pfad der offenen
Request-Datei. Kein automatischer Retry — bei kaputtem JSON in der Antwort
bleiben Request und Response absichtlich liegen, damit der Fehler direkt
sichtbar ist.

## Sicherheit

- Kein `ANTHROPIC_API_KEY`, kein Netzwerk-Call für den Orchestrator-Pfad in
  diesem Modus.
- Kostentracking ist hier **kein echter Wert** — es gibt keine Token-Zahlen
  aus einer Konsolenantwort. `usage_records` zeigen `"cost_tracking":
  "unavailable"`. Für reale Kostenvergleiche weiter `deepseek-v4-pro` nutzen.
- Projektdateien schreibt weiterhin ausschließlich das CLI nach Checkpoint 2 —
  der Claude-Code-Agent editiert hier nichts selbst.

## Troubleshooting

| Symptom | Ursache | Fix |
|---|---|---|
| `TimeoutError: ... keine Antwort innerhalb von 1800s` | Request-Datei nicht beantwortet | Pfad aus der Fehlermeldung öffnen, Response-Datei im selben Ordner anlegen |
| `ValueError: Claude-Console-Antwort, die der Verifier ablehnen würde` | `content` in der Response-Datei ist kein valides JSON | Response-Datei korrigieren, Request/Response bleiben dafür extra liegen (kein Archivieren bei Fehlern) |
| Mehrere Request-Dateien mit gleichem `role` gleichzeitig | Plan/Review/Report können kurz hintereinander feuern (z.B. `research_review` und `code_review`) | Jede hat einen eigenen Timestamp im Dateinamen — die älteste zuerst beantworten |
