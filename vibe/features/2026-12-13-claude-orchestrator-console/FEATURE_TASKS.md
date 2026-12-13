# FEATURE_TASKS — Claude als Orchestrator-Provider (interaktiv, ohne API-Key)
> Folder: vibe/features/2026-12-13-claude-orchestrator-console/

> **Estimated effort:** 10 tasks — S: 7 (<2hrs), M: 3 (2-4hrs) — approx. 15-22 hours total

## Phase: Data / Config layer

---
### T-001 · config.py — Provider-Switch + Claude-Console-Konstanten
- **Status**: `[x]`
- **Size**: S
- **Spec ref**: FEATURE_SPEC.md#5-integration-points
- **Dependencies**: None
- **Touches**: `config.py`

**What to do**: Ergänze `ORCHESTRATOR_PROVIDER` (Env `SUPERHIRN_ORCHESTRATOR_PROVIDER`,
Default `"deepseek"`), `CLAUDE_CONSOLE_DIR` (Default `"sessions/claude_console"`),
`CLAUDE_CONSOLE_TIMEOUT_SECONDS` (Default `1800`),
`CLAUDE_CONSOLE_POLL_SECONDS` (Default `2`) und `orchestrator_provider()` nach
dem exakten Muster von `RESEARCHER_PROVIDER`/`researcher_provider()` weiter
oben in der Datei. Bestehende Variablen (`DEEPSEEK_ORCHESTRATOR_MODEL` etc.)
nicht anfassen.

**Acceptance criteria**:
- [ ] `config.orchestrator_provider()` liefert `"deepseek"` ohne gesetzte Env-Var
- [ ] Alle vier neuen Konstanten lesen aus Env mit korrektem Default

**Self-verify**: Re-read FEATURE_SPEC.md#5-integration-points. Jeder Punkt der
`config.py`-Zeile erfüllt.
**Test requirement**: Kein eigener Test nötig — wird über T-006/T-007 indirekt
abgedeckt (via `monkeypatch.setattr(config, ...)`).
**⚠️ Boundaries**: Nichts an bestehenden `DEEPSEEK_*`/`RESEARCHER_*`-Variablen
ändern.
**CODEBASE.md update?**: Nein — reine Konfiguration, kein neues Strukturelement.
**Architecture compliance**: Folgt dem in CODEBASE.md §10 beschriebenen Muster
(Provider-Routing über eine Helper-Funktion).

**Decisions**:
- Umgesetzt wie geplant, keine Abweichung. 206 Tests grün, Ruff sauber.
---

### T-002 · tools/usage.py — normalize_claude_console_usage
- **Status**: `[x]`
- **Size**: S
- **Spec ref**: FEATURE_SPEC.md#5-integration-points
- **Dependencies**: None
- **Touches**: `tools/usage.py`

**What to do**: Neue Funktion `normalize_claude_console_usage(raw: dict) -> dict`,
die immer `{"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0,
"cost_tracking": "unavailable"}` liefert, mit Docstring-Kommentar warum
(keine Token-Zahlen aus der Konsolenantwort verfügbar). Stil wie
`normalize_openai_usage`/`normalize_gemini_usage` direkt darüber in der Datei.

**Acceptance criteria**:
- [ ] Rückgabeform enthält alle vier Felder, unabhängig vom Input

**Self-verify**: Vergleiche mit den drei bestehenden `normalize_*`-Funktionen —
gleicher Rückgabeform-Vertrag (`prompt_tokens`/`completion_tokens`/`total_tokens`).
**Test requirement**: Ein einfacher Unit-Test in `tests/test_call_claude_console.py`
(T-006) prüft die Form.
**⚠️ Boundaries**: Bestehende Normalizer nicht verändern.
**CODEBASE.md update?**: Nein.
**Architecture compliance**: Gleiches Normalisierungs-Prinzip wie bei den
anderen Providern — `cost_tracker` muss nicht wissen, woher ein Record kommt.

**Decisions**:
- Umgesetzt wie geplant. 206 Tests grün, Ruff sauber. Formtest folgt in T-006.
---

## Phase: Backend (Orchestrator-Pfad)

---
### T-003 · tools/call_claude_console.py — Kernmodul (Datei-Handoff)
- **Status**: `[x]`
- **Size**: M
- **Spec ref**: FEATURE_SPEC.md#5-integration-points, FEATURE_PLAN.md#4-backend-changes-cli-runtime
- **Dependencies**: T-001, T-002
- **Touches**: `tools/call_claude_console.py` (neu)

**What to do**: Implementiere `call_claude_console_json(*, model, system_prompt,
prompt, role, mock=False, mock_payload=None) -> dict`:
1. `mock=True` → `mock_payload` direkt zurückgeben (gleiches Verhalten wie
   `call_deepseek_json(mock=True)`), kein Dateisystemzugriff.
2. Request-Pfad `f"{config.CLAUDE_CONSOLE_DIR}/{role}-{timestamp}.request.json"`
   erzeugen (Verzeichnis anlegen falls nötig), Inhalt
   `{"role": role, "system_prompt": system_prompt, "prompt": prompt}`.
3. Poll-Schleife auf die gleichnamige `...response.json` — Intervall
   `config.CLAUDE_CONSOLE_POLL_SECONDS`, Gesamtzeit begrenzt durch
   `config.CLAUDE_CONSOLE_TIMEOUT_SECONDS`. Bei Ablauf: `TimeoutError` mit dem
   Request-Pfad in der Meldung.
4. Response-Datei enthält `{"content": "<JSON-Text>"}` — `content` durch
   `tools.jsonutil.extract_json_object` parsen; bei Fehler `ValueError`
   (gleicher Wortlaut-Stil wie in `call_deepseek.py`: "... Antwort, die der
   Verifier ablehnen würde ...").
5. Nach Erfolg: beide Dateien nach `{CLAUDE_CONSOLE_DIR}/archive/` verschieben.
6. `emit("claude_console_request_written", role=role, path=...)` und
   `emit("claude_console_response_received", role=role, path=...)` über
   `tools.event_log.emit`.
7. Rückgabe: `parsed["usage"] = normalize_claude_console_usage({})`,
   `parsed["model"] = model`.

**Acceptance criteria**:
- [ ] Request-Datei wird mit korrektem Inhalt geschrieben
- [ ] Vorhandene Response-Datei wird korrekt geparst und zurückgegeben
- [ ] Kaputtes JSON in der Response → `ValueError`
- [ ] Keine Response vor Timeout → `TimeoutError`, Request-Pfad in der Meldung
- [ ] Kein `ANTHROPIC_API_KEY`/Netzwerk-Import irgendwo in der Datei

**Self-verify**: Re-read FEATURE_SPEC.md#8-edge-cases-und-fehlerzustände —
alle vier Fälle (kaputtes JSON, Timeout, Request-Schreiben, Response-Lesen)
sind durch Code abgedeckt.
**Test requirement**: `tests/test_call_claude_console.py` (T-006) — Dateisystem
über `tmp_path` gemockt, Zeit über injizierbares `sleep`/`time`-Argument
gemockt (kein echtes Warten in Tests).
**⚠️ Boundaries**: Niemals `requests`/`urllib` für einen Claude-Call verwenden —
dieses Modul ist absichtlich netzwerkfrei.
**CODEBASE.md update?**: Ja — neuer Eintrag in §4 Key files und §8 Services/modules.
**Architecture compliance**: Mockbar, kein echtes Netz in Tests (ARCHITECTURE.md
„Testing"-Abschnitt).

**Decisions**:
- Zeitstempel im Dateinamen ist `time.time_ns()` statt grob gerundeter
  Sekunden-Timestamp — Grund: `review_output` kann kurz hintereinander für
  `research_review` und `code_review` aufgerufen werden, eine Sekunden-
  Auflösung hätte die zweite Request-Datei überschreiben können.
- Archivierung passiert nur bei Erfolg; bei kaputtem JSON bleiben Request/
  Response liegen, damit ein Mensch den Fehler direkt an Ort und Stelle sieht
  (kein automatischer Retry in diesem interaktiven Modus).
---

### T-004 · tools/call_orchestrator.py — Dispatch
- **Status**: `[x]`
- **Size**: S
- **Spec ref**: FEATURE_PLAN.md#4-backend-changes-cli-runtime
- **Dependencies**: T-003
- **Touches**: `tools/call_orchestrator.py` (neu)

**What to do**: `call_orchestrator_json(*, system_prompt, prompt, role,
mock=False, mock_payload=None) -> dict` routet über `config.orchestrator_provider()`
zu `call_deepseek_json` (Provider `"deepseek"`, Modell
`config.DEEPSEEK_ORCHESTRATOR_MODEL`) oder `call_claude_console_json`
(Provider `"claude_console"`). Unbekannter Wert → `ValueError` mit den
gültigen Optionen. Exaktes Vorbild: `tools/call_researcher.py`.

**Acceptance criteria**:
- [ ] Default (`"deepseek"`) ruft `call_deepseek_json` mit dem bisherigen Modell
- [ ] `"claude_console"` ruft `call_claude_console_json`
- [ ] Unbekannter Provider → `ValueError`

**Self-verify**: Vergleiche Struktur 1:1 mit `tools/call_researcher.py`.
**Test requirement**: `tests/test_call_orchestrator.py` (T-007), Stil wie
`tests/test_call_researcher.py`.
**⚠️ Boundaries**: Keine Logik aus `tools/orchestrator.py` hierher verschieben —
nur Routing.
**CODEBASE.md update?**: Ja — neuer Eintrag in §4 Key files.
**Architecture compliance**: Gleicher Dispatch-Seam wie beim Researcher-Provider.

**Decisions**:
- Umgesetzt wie geplant, keine Abweichung. `role` wird bei `deepseek` einfach
  ignoriert (nur `claude_console` braucht es für den Dateinamen).
---

### T-005 · tools/orchestrator.py — 3 Call-Stellen umstellen
- **Status**: `[x]`
- **Size**: M
- **Spec ref**: FEATURE_PLAN.md#4-backend-changes-cli-runtime
- **Dependencies**: T-004
- **Touches**: `tools/orchestrator.py`

**What to do**: In `create_plan` (~Z.160), `review_output` (~Z.230) und
`synthesize_report` (~Z.289): Import `from tools.call_deepseek import
call_deepseek_json` durch `from tools.call_orchestrator import
call_orchestrator_json` ersetzen (sofern `call_deepseek_json` sonst nirgends
mehr in der Datei gebraucht wird — sonst Import ergänzen statt ersetzen), die
drei Aufrufe auf `call_orchestrator_json(system_prompt=..., prompt=...,
role="plan"|"review"|"report")` umstellen. Die `mock=True`-Zweige (Zeilen
~123-129, ~190-206, ~270-275) bleiben unverändert — sie geben weiterhin
`config.DEEPSEEK_ORCHESTRATOR_MODEL` als Label zurück, das ist für Mock-Läufe
irrelevant (siehe Scope-Hinweis in FEATURE_PLAN.md §4).

**Acceptance criteria**:
- [x] Alle drei Funktionen rufen `call_orchestrator_json` mit korrektem `role`
- [x] `mock=True`-Verhalten unverändert (keine Diff in den Mock-Zweigen)
- [ ] ~~`tests/test_orchestrator.py` läuft unverändert grün~~ — **Abweichung,
      siehe Decisions unten**: 6 Monkeypatch-Ziele mussten von
      `call_deepseek_json` auf `call_orchestrator_json` umgestellt werden.

**Self-verify**: `git diff tools/orchestrator.py` zeigt ausschließlich die drei
Call-Stellen + den Import-Block als Änderung — sonst nichts.
**Test requirement**: Keine neuen Tests hier — Regressionscheck über
bestehende `tests/test_orchestrator.py` (T-008 bestätigt das explizit).
**⚠️ Boundaries**: Niemals Prompt-Texte, Schema-Konstanten oder die
Review-/Report-Logik selbst ändern — nur die Aufrufzeile.
**CODEBASE.md update?**: Nein — keine neue Struktur, nur Umverdrahtung.
**Architecture compliance**: Orchestrator bleibt die einzige Stelle, die plant/
reviewt/reportet; nur die Modellquelle ist jetzt indirekt.

**Decisions**:
- **Abweichung von der ursprünglichen Annahme** ("tests/test_orchestrator.py
  läuft unverändert grün"): 6 Tests patchten `orchestrator_module.call_deepseek_json`
  direkt — dieser Name existiert nach dem Import-Swap nicht mehr in
  `tools.orchestrator`'s Namespace, `monkeypatch.setattr` schlug mit
  `AttributeError` fehl. Patch-Ziel auf `call_orchestrator_json` umgestellt,
  eine Assertion (`captured["model"]`) auf `captured["role"] == "plan"`
  geändert, da `call_orchestrator_json` kein `model`-Kwarg mehr entgegennimmt
  (Modellwahl passiert jetzt eine Ebene tiefer). Gleiche Situation wie D-002
  im Projekt (Monkeypatch-Ziele folgen einer Extraktion) — siehe
  `vibe/DECISIONS.md` D-005.
- **Zusätzlicher Fix, nicht ursprünglich geplant**: `_usage_record` hatte den
  Provider hart auf `"deepseek"` codiert — das wäre auch unter
  `claude_console` noch `"deepseek"` gewesen und hätte Kostenberichte falsch
  attribuiert. Jetzt `config.orchestrator_provider()`.
---

## Phase: Tests

---
### T-006 · tests/test_call_claude_console.py
- **Status**: `[x]`
- **Size**: M
- **Spec ref**: FEATURE_SPEC.md#8-edge-cases-und-fehlerzustände
- **Dependencies**: T-003
- **Touches**: `tests/test_call_claude_console.py` (neu)

**What to do**: Tests (Stil wie `tests/test_call_deepseek.py`, Dateisystem über
`tmp_path` + `monkeypatch.setattr(config, "CLAUDE_CONSOLE_DIR", str(tmp_path))`):
1. Request-Datei wird mit erwartetem `role`/`system_prompt`/`prompt` geschrieben.
2. Vorab abgelegte Response-Datei → korrektes Parsing, `usage`/`model` im
   Rückgabewert gesetzt.
3. Response-Datei mit kaputtem JSON → `ValueError`.
4. Keine Response-Datei, Zeit über injizierbares `sleep`-Argument simuliert
   (kein echtes Warten) → `TimeoutError`, Request-Pfad in der Meldung.
5. `normalize_claude_console_usage({})` liefert die vier erwarteten Felder.

**Acceptance criteria**:
- [ ] Alle 5 Fälle oben als eigene Testfunktionen, alle grün
- [ ] Kein Test schläft wirklich (kein `time.sleep` ohne Mock)

**Self-verify**: Jeder Edge-Case aus FEATURE_SPEC.md#8 hat eine 1:1 passende
Testfunktion.
**Test requirement**: Dies IST der Test-Task.
**⚠️ Boundaries**: Keine echten Dateien außerhalb von `tmp_path` anfassen.
**CODEBASE.md update?**: Nein.
**Architecture compliance**: „Tests mocken nie das Netz" — hier: nie das
Dateisystem außerhalb von `tmp_path`, nie echtes Warten.

**Decisions**:
- `time.time_ns` wird pro Test fix gemockt (statt ungesteuert echter Werte),
  damit der erwartete Dateiname im Voraus bekannt ist und Response-Dateien
  vor dem Aufruf "vorab abgelegt" werden können — testet den Zero-Poll-
  Erfolgspfad direkt, ohne Sleep-Trick.
- 6 Tests, alle beim ersten Lauf grün: Mock-Modus, Request-Inhalt, Vorab-
  Response (Erfolg + Archivierung), kaputtes JSON (kein Archivieren), Timeout
  (kein echtes Warten), Normalizer-Form.
---

### T-007 · tests/test_call_orchestrator.py
- **Status**: `[x]`
- **Size**: S
- **Spec ref**: FEATURE_PLAN.md#9-testing-strategy
- **Dependencies**: T-004
- **Touches**: `tests/test_call_orchestrator.py` (neu)

**What to do**: Stil wie `tests/test_call_researcher.py`:
1. `config.ORCHESTRATOR_PROVIDER = "deepseek"` → `call_orchestrator_json`
   ruft (gemockt) `call_deepseek_json` auf.
2. `config.ORCHESTRATOR_PROVIDER = "claude_console"` → ruft (gemockt)
   `call_claude_console_json` auf.
3. Unbekannter Provider-Wert → `ValueError`.

**Acceptance criteria**:
- [ ] Alle 3 Fälle als eigene Testfunktionen, alle grün

**Self-verify**: 1:1-Vergleich mit `tests/test_call_researcher.py`-Struktur.
**Test requirement**: Dies IST der Test-Task.
**⚠️ Boundaries**: Keine echten Calls, alles über `monkeypatch`.
**CODEBASE.md update?**: Nein.
**Architecture compliance**: Gleiches Testmuster wie beim Researcher-Dispatch.

**Decisions**:
- 3 Tests, alle beim ersten Lauf grün: Default-Route zu DeepSeek, Route zu
  Claude-Console, unbekannter Provider → ValueError mit dem Providernamen
  in der Meldung.
---

### T-008 · Regressionscheck — volle Suite + Ruff
- **Status**: `[x]`
- **Size**: S
- **Spec ref**: FEATURE_SPEC.md#9-non-functional-requirements
- **Dependencies**: T-005, T-006, T-007
- **Touches**: keine (Verifikations-Task)

**What to do**: `.venv/bin/python3 -m pytest -q` ausführen — muss 206 + die
neuen Tests aus T-006/T-007 grün zeigen, `tests/test_orchestrator.py`
unangetastet. `~/.local/bin/ruff check .` auf den 6 neuen/geänderten Dateien
prüfen (restliche vorbestehende Befunde außerhalb des Scopes ignorieren, siehe
FEATURE_PLAN.md §2).

**Acceptance criteria**:
- [ ] Volle Suite grün, keine Regression
- [ ] Ruff sauber auf den 6 Dateien dieses Features

**Self-verify**: Testanzahl-Delta exakt = Anzahl neuer Testfunktionen aus
T-006 + T-007, keine andere Datei im `git diff` außer den in FEATURE_PLAN.md
§1 gelisteten.
**Test requirement**: Dies IST der Verifikations-Task.
**⚠️ Boundaries**: Bei Rot: Ursache in den eigenen neuen Dateien suchen,
niemals bestehende Tests anpassen, um sie zum Bestehen zu zwingen.
**CODEBASE.md update?**: Nein.
**Architecture compliance**: Verifiziert die Non-Functional-Requirements aus
FEATURE_SPEC.md §9 direkt.

**Decisions**:
- 215/215 Tests grün (Delta +9 = 6 aus T-006 + 3 aus T-007, exakt wie erwartet).
- Ruff sauber auf allen 8 Dateien dieses Features (ursprünglich 6 geplant,
  `tests/test_orchestrator.py` kam als Abweichung D-005 dazu).
- Repo-weiter Ruff-Lauf unverändert bei 13 vorbestehenden, außerhalb des
  Scopes liegenden Befunden — keine neuen.
- `git diff` gegen den Stand vor diesem Feature zeigt exakt die erwarteten
  8 Dateien, nichts außerhalb des Scopes berührt.
---

## Phase: Docs

---
### T-009 · howto/CLAUDE_CONSOLE.md + vibe/CODEBASE.md-Update
- **Status**: `[x]`
- **Size**: S
- **Spec ref**: FEATURE_PLAN.md#10-codebasemd-sections-to-update
- **Dependencies**: T-008
- **Touches**: `howto/CLAUDE_CONSOLE.md` (neu), `vibe/CODEBASE.md`

**What to do**:
1. `howto/CLAUDE_CONSOLE.md` (Stil wie `howto/MCP.md`): wie man
   `SUPERHIRN_ORCHESTRATOR_PROVIDER=claude_console` setzt, wo die
   Request-Datei landet, wie man als Claude-Code-Agent antwortet
   (Response-Datei-Format `{"content": "..."}`), Hinweis auf Timeout.
2. `vibe/CODEBASE.md`: §4 und §8 um die zwei neuen Module ergänzen, §9
   um eine Zeile "Claude-Console (Orchestrator, interaktiv) — kein API-Key,
   kein Netzwerk, Kostentracking nicht real" ergänzen, Changelog-Zeile mit
   heutigem Datum.

**Acceptance criteria**:
- [ ] Anleitung ist eigenständig verständlich ohne diesen Chat gelesen zu haben
- [ ] CODEBASE.md-Einträge stimmen mit dem tatsächlichen Code überein

**Self-verify**: Jemand ohne Kontext könnte allein aus `howto/CLAUDE_CONSOLE.md`
einen Lauf durchführen.
**Test requirement**: Keiner (Dokumentation).
**⚠️ Boundaries**: Keine Versprechen zu Kosten/Performance machen, die FEATURE_SPEC.md#9 widersprechen.
**CODEBASE.md update?**: Ja — dieser Task IST das Update.
**Architecture compliance**: Hält CODEBASE.md als Quelle der Wahrheit aktuell
(ARCHITECTURE.md „Always: vor jeder Code-Ausführung CODEBASE.md lesen").

**Decisions**:
- **Zusätzlicher Fix, nicht ursprünglich geplant**: `howto/README.md` §4 sagte
  bisher kategorisch "Claude Code darf nichts selbst planen oder reviewen" —
  das widerspricht jetzt dem `claude_console`-Pfad. Einen Satz ergänzt, der
  das als Default-Fall-Aussage einschränkt und auf `CLAUDE_CONSOLE.md`
  verweist. Kleine, klar begründete Ergänzung außerhalb des ursprünglich in
  FEATURE_PLAN.md §1 gelisteten Dateiumfangs.
---

### T-010 · .claude/skills/superhirn/SKILL.md — Claude-Console-Abschnitt
- **Status**: `[x]`
- **Size**: S
- **Spec ref**: FEATURE_SPEC.md#5-integration-points, FEATURE_PLAN.md#4a-skill-changes-claudeskillssuperhirnskillmd
- **Dependencies**: T-005
- **Touches**: `.claude/skills/superhirn/SKILL.md`

**What to do**: Bestehenden Text ("Dieses Skill ist nicht der Orchestrator ...")
unverändert lassen — er gilt weiter für den `deepseek`-Default. Neuen
Abschnitt "Claude-Console-Modus" anhängen (Inhalt siehe
FEATURE_PLAN.md#4a): Beobachten von `sessions/claude_console/`, Request
lesen, je nach `role` (`plan`/`review`/`report`) die Orchestrator-Rolle für
genau diese eine Antwort übernehmen, Response-Datei schreiben. Explizit
wiederholen: kein Projektdatei-Schreibzugriff, keine Umgehung von
Checkpoint 1/2, keine API-Keys ausgeben.

**Acceptance criteria**:
- [ ] Bestehender Abschnitt "Ablauf"/"Guardrails" unverändert
- [ ] Neuer Abschnitt beschreibt alle drei Rollen (plan/review/report) und
      das Response-Dateiformat `{"content": "..."}`
- [ ] Enthält den Satz, dass Checkpoint 1/2 davon unberührt bleiben

**Self-verify**: `git diff .claude/skills/superhirn/SKILL.md` zeigt nur eine
Ergänzung am Ende, keine Änderung an bestehenden Zeilen.
**Test requirement**: Keiner (Skill-Dokumentation, kein Python).
**⚠️ Boundaries**: Niemals die bestehenden Guardrails abschwächen oder
umformulieren — nur ergänzen.
**CODEBASE.md update?**: Nein (Skill-Datei, nicht Teil von `tools/`).
**Architecture compliance**: Hält die Trennung "Orchestrator plant/reviewt,
Skill liefert nur durch" für den Default-Fall aufrecht; der Claude-Console-Fall
ist die einzige dokumentierte Ausnahme.

**Decisions**:
- Abschnitt ans Dateiende angehängt (nach "Guardrails"), nicht mittendrin —
  `git diff` zeigt 28 reine Einfügungen, keine bestehende Zeile verändert.
---

---
#### Conformance: Claude als Orchestrator-Provider (interaktiv, ohne API-Key)
> Tick after every task. All items ✅ before feature is shippable.
- [x] `claude_console`-Pfad funktional (Request schreiben → Response abwarten → parsen)
- [x] Timeout- und Parse-Fehlerfälle abgedeckt
- [x] Kein `ANTHROPIC_API_KEY` irgendwo referenziert
- [x] Default-Pfad (DeepSeek) unverändert, alle Alt-Tests grün
- [x] Alle neuen Tests pass (9 neue: 6 + 3, 215/215 insgesamt)
- [x] Linter clean (8 neue/geänderte Dateien — 2 mehr als ursprünglich
      geplant, siehe Decisions bei T-005/T-009)
- [x] Keine Regression im Coder-/Researcher-/HITL-Pfad
- [x] vibe/CODEBASE.md aktualisiert inkl. Kostentracking-Hinweis
- [x] howto/CLAUDE_CONSOLE.md vorhanden und eigenständig verständlich
- [x] .claude/skills/superhirn/SKILL.md beschreibt den Claude-Console-Modus,
      bestehende Guardrails unangetastet
---

**Feature complete: 10/10 Tasks ✅. Abweichungen: D-005 (Monkeypatch-Ziele +
Provider-Label-Fix in T-005), README.md-Konsistenzfix in T-009 — beide in
vibe/DECISIONS.md dokumentiert.**
