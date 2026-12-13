# FEATURE_SPEC — Claude als Orchestrator-Provider (interaktiv, ohne API-Key)
> Folder: vibe/features/2026-12-13-claude-orchestrator-console/
> Date: 2026-12-13

## 1. Overview

Der Orchestrator (Plan erstellen, Worker-Output reviewen, Report schreiben) läuft
heute fest auf `DEEPSEEK_ORCHESTRATOR_MODEL` (deepseek-v4-pro). Diese Feature
führt einen zweiten Orchestrator-Provider ein: statt eines HTTP-Calls an eine
Claude-API schreibt der Orchestrator seinen Plan-/Review-/Report-Prompt in eine
Request-Datei und blockiert, bis eine Antwort-Datei erscheint. Diese Antwort
liefert der Claude-Code-Agent, der in derselben Konsolensession läuft, in der
`superhirn.py` gestartet wurde — kein `ANTHROPIC_API_KEY`, kein Netzwerk-Call
von Superhirn aus für diese Rolle.

[Grundlage: `tools/orchestrator.py`, `tools/call_deepseek.py`,
`tools/call_researcher.py` als Vorbild für den Dispatch-Seam]

## 2. User story

Als Betreiber starte ich `superhirn.py` mit
`SUPERHIRN_ORCHESTRATOR_PROVIDER=claude_console` aus einer laufenden
Claude-Code-Konsole. Immer wenn der Orchestrator einen Plan erstellt, einen
Worker-Output reviewt oder den Report schreibt, pausiert der Lauf; ich
beantworte die geschriebene Anfrage direkt in der Konsole, der Lauf macht
weiter.

## 3. Acceptance criteria

- [ ] `claude_console` als Provider schreibt eine Request-Datei mit
      `system_prompt`, `prompt`, `role` (`plan`/`review`/`report`) und pollt
      auf eine gleichnamige Response-Datei.
- [ ] Erscheint die Response-Datei, wird sie geparst (gleiches JSON-Schema wie
      bisher von DeepSeek erwartet), validiert, Request/Response archiviert.
- [ ] Kein `ANTHROPIC_API_KEY`/`CLAUDE_API_KEY` wird je gelesen oder verlangt.
- [ ] Timeout (`SUPERHIRN_CLAUDE_CONSOLE_TIMEOUT_SECONDS`, Default 1800s) →
      klarer `TimeoutError` statt endlosem Hängen.
- [ ] Default (`SUPERHIRN_ORCHESTRATOR_PROVIDER` unset) bleibt `deepseek` —
      0 Verhaltensänderung für bestehende Läufe/Tests.
- [ ] Keine Code-Änderung an HITL/Plan-Gates — Checkpoint 1 (Plan-Freigabe)
      und Checkpoint 2 (Write-Freigabe vor `apply_changes.py`) bleiben exakt
      wie heute. Der fehlende separate HITL-Prompt in diesem Modus ergibt sich
      allein daraus, dass ein Mensch ohnehin live in der Konsole mitliest —
      keine „Never"-Regel aus `vibe/ARCHITECTURE.md`/`vibe/SPEC.md` wird
      angetastet.
- [ ] `.claude/skills/superhirn/SKILL.md` beschreibt den `claude_console`-Modus
      explizit: der Claude-Code-Agent übernimmt für diese Runde die
      Orchestrator-Rolle (Prompt in Researcher-/Coder-Schritte einteilen,
      Worker-Output im Nachlauf bewerten, Report schreiben) — bleibt aber
      weiterhin vom Schreibpfad (`apply_changes.py` nach Checkpoint 2)
      ausgeschlossen.

## 4. Scope boundaries

**In scope:** neuer Orchestrator-Provider `claude_console`, Datei-Handoff-
Mechanik, Dispatch-Modul, Tests, kurze Anleitung, Anpassung des
`superhirn`-Skills für den `claude_console`-Modus.

**Explizit draußen:**
- Coder-Provider (`DEEPSEEK_CODER_MODEL`) — unverändert.
- Researcher-Provider (`RESEARCHER_PROVIDER`) — unverändert.
- MCP-Bridge, Plan-Gates, `apply_changes.py` — unverändert.
- UI — nicht vorhanden (CLI-Tool).
- Jede Änderung an Plan-/Write-Freigabe-Logik (Checkpoint 1/2).

## 5. Integration points

(Pfade aus `vibe/CODEBASE.md` §8/9 und Codelesung von `tools/orchestrator.py`,
`tools/call_deepseek.py`, `tools/call_researcher.py`, `tools/usage.py`,
`config.py`)

| Datei | Änderung |
|---|---|
| `tools/call_claude_console.py` | **Neu.** Schreibt Request nach `sessions/claude_console/<role>-<timestamp>.request.json`, pollt (`SUPERHIRN_CLAUDE_CONSOLE_POLL_SECONDS`, Default 2s) auf `...response.json`, parst via `tools/jsonutil.extract_json_object`, archiviert beide Dateien nach Abschluss. |
| `tools/call_orchestrator.py` | **Neu.** Dispatch zu `call_deepseek_json` oder `call_claude_console`, analog zu `tools/call_researcher.py`. |
| `tools/orchestrator.py` | **Geändert.** Die 3 Call-Stellen (`create_plan` ~Z.160, `review_output` ~Z.230, `synthesize_report` ~Z.289) rufen `call_orchestrator_json(...)` statt `call_deepseek_json(model=config.DEEPSEEK_ORCHESTRATOR_MODEL, ...)` direkt. |
| `config.py` | **Geändert.** Neu: `ORCHESTRATOR_PROVIDER` (Env `SUPERHIRN_ORCHESTRATOR_PROVIDER`, Default `"deepseek"`), `CLAUDE_CONSOLE_DIR` (Default `sessions/claude_console`), `CLAUDE_CONSOLE_TIMEOUT_SECONDS` (Default 1800), `CLAUDE_CONSOLE_POLL_SECONDS` (Default 2), Helper `orchestrator_provider()`. **Kein** API-Key-Feld. |
| `tools/usage.py` | **Geändert.** Neu: `normalize_claude_console_usage(raw)` — liefert `0`-Token-Platzhalter + Flag `"cost_tracking": "unavailable"`. |
| `tests/test_call_claude_console.py` | **Neu.** Dateisystem gemockt (tmp_path), kein Sleep/Netzwerk. |
| `tests/test_call_orchestrator.py` | **Neu.** Analog zu `tests/test_call_researcher.py`. |
| `tests/test_orchestrator.py` | **Unverändert, aber geprüft** — muss ohne Anpassung weiter grün sein (Default-Pfad bleibt `deepseek`). |
| `howto/CLAUDE_CONSOLE.md` | **Neu.** Kurze Anleitung: Request-Datei lesen → als Claude-Code-Agent antworten → Response-Datei schreiben. |
| `.claude/skills/superhirn/SKILL.md` | **Geändert.** Heute: *"Dieses Skill ist nicht der Orchestrator ... darf Plan/Code nicht selbst bewerten."* Das gilt weiter für den `deepseek`-Default. Neuer Abschnitt für `claude_console`: wenn eine Request-Datei unter `sessions/claude_console/` erscheint, liest der Claude-Code-Agent sie, übernimmt genau die Orchestrator-Rolle für diese eine Runde (Prompt in Researcher-/Coder-Schritte einteilen bei `role=plan`, Worker-Output bewerten bei `role=review`, Report schreiben bei `role=report`) und schreibt die Antwort in die Response-Datei. Projektdateien schreibt weiterhin ausschließlich das CLI nach Checkpoint 2 — daran ändert sich nichts. |

## 6. Data model

Keine Datenbank-Änderung. Lokale JSON-Handoff-Dateien unter
`sessions/claude_console/`, archiviert nach Abschluss der Runde, nicht
persistent über den Lauf hinaus relevant.

## 7. API endpoints

Keine (CLI-Tool, kein Webserver).

## 8. Edge cases und Fehlerzustände

- Response-Datei mit kaputtem/unparsbarem JSON → gleicher Fehlerpfad wie
  DeepSeek: `ValueError("... Antwort, die der Verifier ablehnen würde ...")`.
- Timeout ohne Antwort → `TimeoutError`, Lauf bricht sauber ab, kein
  halb geschriebener State.
- Mehrere Rollen hintereinander (plan → review → report) → jede eigene
  Request/Response-Datei mit eigenem Timestamp, kein Überschreiben.
- Unbekannter `SUPERHIRN_ORCHESTRATOR_PROVIDER`-Wert → `ValueError` mit den
  gültigen Optionen (`deepseek`, `claude_console`).

## 9. Non-functional requirements

- **Kostentracking ist in diesem Modus nicht real** — es gibt keine
  Token-Zahlen von der Konsolenantwort. Für einen Testlauf akzeptabel, muss
  aber in `vibe/CODEBASE.md` klar vermerkt werden, damit es nicht für echte
  Kostenvergleiche missverstanden wird.
- Rein lokal, kein Netzwerk-Call für den Orchestrator-Pfad in diesem Modus.
- Alle 206 Bestandstests bleiben unverändert grün.
- Kein neuer externer Dependency-Eintrag nötig (nur Standardbibliothek:
  `json`, `pathlib`, `time`).

## 10. Conformance checklist

- [ ] `claude_console`-Pfad funktional (Request schreiben → Response
      abwarten → parsen)
- [ ] Timeout- und Parse-Fehlerfälle abgedeckt
- [ ] Kein `ANTHROPIC_API_KEY` irgendwo referenziert
- [ ] Default-Pfad (DeepSeek) unverändert, alle Alt-Tests grün
- [ ] `vibe/CODEBASE.md` aktualisiert inkl. Kostentracking-Hinweis
- [ ] Ruff sauber auf allen geänderten/neuen Dateien
