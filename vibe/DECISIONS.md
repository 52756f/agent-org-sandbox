# DECISIONS — Superhirn
> Append-only. Every drift, scope change, tech choice — logged with full context.
> Onboarded via vibe-init on 2026-12-02. All decisions prior to this date are untracked.

## Decision types
- drift
- blocker-resolution
- tech-choice
- scope-change
- discovery

## Format
### D-[ID] — [Short title]
- **Date**: · **Task**: [TASK-ID] · **Type**: [type]
- **What was planned**: · **What was done**: · **Why**:
- **Alternatives considered**: · **Impact on other tasks**:
- **Approved by**: human | agent-autonomous

---

### D-001 — Project onboarded via vibe-init
- **Date**: 2026-12-02 · **Task**: vibe-init · **Type**: discovery
- **What was planned**: N/A — legacy project, no prior vibe context
- **What was done**: Generated vibe/ scaffold from codebase analysis.
  Stack: Python CLI + DeepSeek + Hugging Face + Gemini-Fallback + MCP.
  Pattern: type-based modules under `tools/`.
- **Why**: Retrofitting vibe-* skills framework onto existing codebase.
- **Alternatives considered**: Manual documentation (rejected)
- **Impact on other tasks**: All vibe-* skills now operational.
- **Approved by**: human (triggered vibe-init)

---

### D-002 — Bug fix: Phase-1-Review "fix all"
- **Date**: 2026-12-02 · **Task**: vibe-fix-bug fix all · **Type**: drift
- **Folder**: vibe/bugs/2026-12-02-review-fix-all/
- **What was planned**: Review-Befunde beheben — MCP-Schema im Prompt,
  partial-Finish an Planschritt-Nachweis koppeln, MCP-Ausfälle melden,
  `field`-Shadowing beseitigen und die beiden >1000-Zeilen-Module verkleinern.
- **What was done**: MCP-Tool-Specs inkl. `input_schema` in den Orchestrator-
  Prompt aufgenommen; `complete_step`-Action ergänzt und `finish` (solved/
  partial) an vollständig abgeschlossene Planschritte gekoppelt; nicht
  erreichbare MCP-Server als `mcp_server_unavailable`-Event gemeldet;
  Schleifenvariable umbenannt. `superhirn.py` (896 Zeilen) und
  `tools/agent_runtime.py` (888 Zeilen) in `tools/project_context.py`,
  `tools/plan_contract.py` und `tools/prompt_digests.py` extrahiert.
- **Why**: Review-P0/P1 auf null bringen, ohne Verhalten zu ändern.
- **Alternatives considered**: Re-Export der verschobenen Helper in
  `superhirn.py` (verworfen — interne Monkeypatch-Ziele wären unklar geblieben).
- **Impact on other tasks**: `tests/test_superhirn_cli.py` patcht Discovery-/
  Registry-Helper jetzt auf `tools.project_context` statt auf `superhirn`.
- **Approved by**: agent-autonomous (fix all)

**Deviations from BUG_PLAN.md**: `tests/test_superhirn_cli.py` wurde angepasst
(entgegen „tests/ außer neuen Regressionstests“), weil die Extraktion von
`superhirn.py` die Monkeypatch-Ziele (`_walk_project_files`,
`_load_project_registry`, `MAX_DISCOVERED_FILES`) in das neue Modul verschiebt.

---

### D-003 — Nacharbeit: P2-Befunde behoben
- **Date**: 2026-12-02 · **Task**: P2 auch beheben · **Type**: drift
- **What was planned**: Die zwei verbleibenden P2-Punkte schließen.
- **What was done**: `tools/mcp_client.py` fängt in `format_tool_result` nur
  noch erwartete Fehler (`AttributeError`, `TypeError`, `ValueError`) und
  meldet Serialisierungsfehler als `mcp_result_serialize_failed`-Event.
  21 Ad-hoc-Root-Skripte (`fix_*`, `rerun_*`, `step3_*`, `step4_*`,
  `debug_deepseek_once.py`) wurden nach `examples/` verschoben; neue
  `ruff.toml` schließt `examples/` von Ruff aus (analog zu `pytest.ini`).
- **Why**: Lint- und Verwirrungslast im Repo-Root beseitigen, ohne die
  historischen Skripte zu löschen.
- **Alternatives considered**: Löschen der Skripte (verworfen — nicht
  wiederherstellbar) und Ruff-Fixes in den Skripten (verworfen — toter Code).
- **Impact on other tasks**: `ruff check .` sinkt von 65 auf 39 Fehler; die
  verbleibenden Fehler liegen in vorbestehendem Aktiv-Code.
- **Approved by**: human (P2 auch beheben)

---

### D-004 — Bugfix: Read-only-Audits zählen Lese-Dateien nicht als Write-Scope
- **Date**: 2026-12-02 · **Task**: BeijShang flow_drift-Auswertung · **Type**: drift
- **What was planned**: Ein reiner Reporting-Lauf ohne Codeänderungen sollte
  mit einem sauberen `finish` und Report enden.
- **What was done**: `collect_write_scope_files` respektiert jetzt das
  deklarierte `file_scope.write`. Bei leerem Write-Scope (read-only Audit)
  liefert es `[]`; Lese-/Analyse-Dateien in deepseek-Schritten werden nicht
  mehr als zu schreibende Dateien gewertet. Legacy-Pläne ohne `file_scope`
  behalten das alte Verhalten (deepseek-Schritt-Dateien).
- **Why**: `definition_of_done` blockierte `finish: solved` mit
  „write-scope files not applied“, obwohl der Plan nichts schreiben sollte.
- **Alternatives considered**: `definition_of_done` bei leerem Write-Scope
  pauschal durchlassen (verworfen — der Fehler lag in der Scope-Berechnung).
- **Impact on other tasks**: Reporting-Läufe können abschließen; Code-Writes
  bleiben unverändert über `submit_changes` → `execute_write` mit HITL-Gate.
- **Approved by**: human („temp files schreiben dürfen, Code nur mit Freigabe“)

---
## 2026-12-02 — Spec review: vibe-init
> P0: 2 → 0 · P1: 3 → 0 · P2: 2
> Action: fixed via "fix all"
> Report: vibe/spec-reviews/2026-12-02-vibe-init.md

---

### D-004 — Feature Start: Claude als Orchestrator-Provider (interaktiv, ohne API-Key)
- **Date**: 2026-12-13 · **Task**: feature-add · **Type**: scope-change
- **Folder**: vibe/features/2026-12-13-claude-orchestrator-console/
- **What was planned**: N/A — nicht in einer PLAN.md vorgesehen (Projekt hat
  keine, da es vor dem vibe-* Framework entstand); unplante Ergänzung.
- **What was done**: FEATURE_SPEC.md, FEATURE_PLAN.md (10 Tasks),
  FEATURE_TASKS.md angelegt. Zweiter Orchestrator-Provider `claude_console`:
  Plan/Review/Report-Prompts laufen als Datei-Handoff
  (`sessions/claude_console/*.request.json` →
  `*.response.json`) an den Claude-Code-Agenten in derselben Konsole, in der
  `superhirn.py`/`/superhirn <prompt>` gestartet wurde — kein
  `ANTHROPIC_API_KEY`, kein Netzwerk-Call für diese Rolle. Default bleibt
  `deepseek`, 0 Verhaltensänderung ohne gesetzte Env-Var.
- **Why**: Testen, ob Claude in der Orchestrator-Rolle (Planen, Reviewen,
  Reporten) bessere Ergebnisse liefert als `deepseek-v4-pro` — ohne dafür
  einen zusätzlichen API-Key/Kosten einzuführen, da der Mensch die Läufe
  ohnehin interaktiv aus einer Claude-Code-Konsole heraus startet.
- **Alternatives considered**: Direkter Anthropic-API-Call mit
  `ANTHROPIC_API_KEY` (verworfen — Nutzer wollte explizit keinen eigenen
  Claude-API-Key und stattdessen die laufende Konsolensession nutzen).
- **Impact on other tasks**: `.claude/skills/superhirn/SKILL.md` bekommt einen
  neuen Abschnitt, der die bestehende Regel "Skill ist nicht der Orchestrator"
  für den `claude_console`-Fall explizit aufweicht (Claude übernimmt dann für
  die jeweilige Antwort die Orchestrator-Rolle); die Guardrails (kein
  Projektdatei-Schreibzugriff, Checkpoints 1/2 unverändert) bleiben
  unangetastet.
- **Approved by**: human
- **Tasks**: T-001 … T-010 | Estimated: 15-22 Stunden
- Drift logged below.

---
## 2026-12-13 — Spec review: add-feature
> P0: 0 · P1: 1 (gefixt) · P2: 2
> Action: fixed (vibe/ARCHITECTURE.md "Backend architecture"/"Error handling"
> um den claude_console-Pfad ergänzt; FEATURE_PLAN.md §10a ergänzt)
> Report: vibe/spec-reviews/2026-12-13-add-feature.md
---

### D-005 — T-005: Monkeypatch-Ziele + Provider-Label korrigiert
- **Date**: 2026-12-13 · **Task**: T-005 (claude-orchestrator-console) · **Type**: drift
- **Folder**: vibe/features/2026-12-13-claude-orchestrator-console/
- **What was planned**: `tools/orchestrator.py`'s 3 Call-Stellen auf
  `call_orchestrator_json` umstellen, `tests/test_orchestrator.py` sollte laut
  FEATURE_TASKS.md T-005 dabei unverändert grün bleiben.
- **What was done**: Nach dem Import-Swap (`call_deepseek_json` →
  `call_orchestrator_json`) schlugen 6 Tests mit `AttributeError` fehl, weil
  sie `orchestrator_module.call_deepseek_json` patchten — dieser Name existiert
  im Modul-Namespace nicht mehr. Alle 6 Monkeypatch-Ziele auf
  `call_orchestrator_json` umgestellt; eine Assertion
  (`captured["model"] == config.DEEPSEEK_ORCHESTRATOR_MODEL`) durch
  `captured["role"] == "plan"` ersetzt, da die Modellwahl jetzt eine Ebene
  tiefer (in `call_orchestrator_json`/`call_deepseek_json`) passiert.
  Zusätzlich `_usage_record` von hart codiertem `"provider": "deepseek"` auf
  `config.orchestrator_provider()` umgestellt — sonst hätten Kostenberichte
  unter `claude_console` fälschlich weiter "deepseek" als Provider gezeigt.
- **Why**: Die Tests prüften eine Implementierungsdetail-Adresse
  (Monkeypatch-Ziel), die der Umbau zwangsläufig verschiebt — exakt die
  gleiche Situation wie D-002. Der Provider-Label-Fix war nötig, damit die
  Kostenangabe nicht aktiv irreführend wird, sobald `claude_console` genutzt
  wird (auch wenn Kostentracking dort laut FEATURE_SPEC.md ohnehin nur ein
  Platzhalter ist — der Provider-Name selbst muss trotzdem stimmen).
- **Alternatives considered**: `call_deepseek_json` zusätzlich als totes Alias
  im Modul-Namespace behalten, damit alte Monkeypatches "funktionieren"
  (verworfen — hätte nichts mehr abgefangen, da der echte Call jetzt über
  `call_orchestrator_json` läuft; die Tests hätten unbemerkt den echten
  Netzwerkpfad genommen statt den Fake).
- **Impact on other tasks**: Keins — T-006/T-007 (neue Tests) sind von diesem
  Namenswechsel nicht betroffen, sie testen die neuen Module direkt.
- **Approved by**: agent-autonomous (im Rahmen des laufenden Feature-Baus,
  Regressionscheck lief sofort danach grün: 206/206)

---

### D-006 — Feature Complete: Claude als Orchestrator-Provider (interaktiv, ohne API-Key)
- **Date**: 2026-12-13 · **Task**: feature-complete · **Type**: discovery
- **Folder**: vibe/features/2026-12-13-claude-orchestrator-console/
- **What was planned**: 10 Tasks (T-001…T-010), siehe D-004.
- **What was done**: Alle 10 Tasks abgeschlossen. Neuer Orchestrator-Provider
  `claude_console` voll funktional: `config.py`-Switch, `tools/usage.py`-
  Normalizer, `tools/call_claude_console.py` (Kernmodul), `tools/
  call_orchestrator.py` (Dispatch), `tools/orchestrator.py` umgestellt,
  9 neue Tests (6+3), Regressionscheck grün (215/215), `howto/
  CLAUDE_CONSOLE.md`, `vibe/CODEBASE.md`-Update, `.claude/skills/superhirn/
  SKILL.md`-Ergänzung. Zwei Abweichungen von der ursprünglichen Planung,
  beide während der Umsetzung gefunden und sofort gefixt: D-005
  (Monkeypatch-Ziele + hart codiertes Provider-Label) und ein
  Konsistenzfix in `howto/README.md` §4 (siehe T-009-Decisions in
  FEATURE_TASKS.md).
- **Why**: Testen, ob Claude in der Orchestrator-Rolle bessere Ergebnisse
  liefert als `deepseek-v4-pro`, ohne zusätzlichen API-Key/Kosten.
- **Alternatives considered**: — (siehe D-004)
- **Impact on other tasks**: Keins am Default-Pfad (0 Verhaltensänderung
  ohne `SUPERHIRN_ORCHESTRATOR_PROVIDER=claude_console`). Zukünftige Arbeit
  an `tools/orchestrator.py` muss jetzt `call_orchestrator_json` statt
  `call_deepseek_json` patchen (siehe D-005).
- **Approved by**: human (Feature-Scope), agent-autonomous (Umsetzung)

---

### D-007 — Live-Test deckt zweiten Orchestrator-Call-Pfad auf (`--mode autonomous`)
- **Date**: 2026-12-13 · **Task**: feature-add (claude-orchestrator-console) · **Type**: drift
- **Folder**: vibe/features/2026-12-13-claude-orchestrator-console/
- **What was planned**: Laut FEATURE_SPEC/PLAN sollte `claude_console` alle
  Orchestrator-Aufrufe abdecken.
- **What was done**: Ein Live-Test mit echtem `--mode autonomous`-Lauf
  (auf Bitten des Nutzers) zeigte, dass der Plan trotz
  `SUPERHIRN_ORCHESTRATOR_PROVIDER=claude_console` sofort von echtem
  DeepSeek kam — nie erschien eine Datei unter `sessions/claude_console/`.
  Ursache: `tools/agent_runtime.py:DeepSeekDecisionMaker` (die autonome
  Runde-für-Runde-Entscheidung: research/coding/submit_plan/submit_changes/
  finish/abort) ruft `call_deepseek_json` **direkt** auf — ein zweiter,
  separater Orchestrator-Call-Pfad neben `tools/orchestrator.py`'s
  `create_plan`/`review_output`/`synthesize_report` (die nur `--mode
  pipeline` nutzt). FEATURE_SPEC/PLAN hatten nur Letzteren erfasst. Gefixt:
  `DeepSeekDecisionMaker` ruft jetzt `call_orchestrator_json(role="decide")`;
  derselbe hart codierte `"provider": "deepseek"`-Bug wie bei D-005 auch in
  `_add_decision_usage` behoben; veralteter Modul-Docstring
  ("DeepSeek v4 Pro is the only top-level decision maker") korrigiert.
- **Why**: `--mode autonomous` ist der von der Skill und `howto/README.md`
  empfohlene Default-Modus — ohne diesen Fix hätte `claude_console` in der
  Praxis so gut wie nie gegriffen, nur im als Fallback markierten `--mode
  pipeline`.
- **Alternatives considered**: Keine — eindeutiger Bug, keine Abwägung nötig.
- **Impact on other tasks**: Keins am Default-Pfad. `tools/agent_runtime.py`
  gehört jetzt zu den Dateien, die beim nächsten Umbau des
  Orchestrator-Dispatches mit beachtet werden müssen (war in FEATURE_PLAN.md
  §1 nicht gelistet — Lücke für künftige vibe-add-feature-Läufe: bei
  "Call-Stellen finden" auch `agent_runtime.py` grep'en, nicht nur
  `orchestrator.py`).
- **Approved by**: human (Live-Test angefordert, Fix-Option "Jetzt
  nachziehen" bei Nachfrage gewählt)

---

### D-008 — Live-Test nach D-007-Fix erfolgreich: kompletter autonomer Audit-Lauf über claude_console
- **Date**: 2026-12-13 · **Task**: feature-add (claude-orchestrator-console) · **Type**: verification
- **Folder**: vibe/features/2026-12-13-claude-orchestrator-console/
- **What was done**: Nach dem D-007-Fix erneut `--mode autonomous` mit
  `SUPERHIRN_ORCHESTRATOR_PROVIDER=claude_console` gegen ein Wegwerf-Testprojekt
  laufen lassen (absichtliche SQL-Injection in `app.py`). Dabei als die
  Claude-Console-Gegenstelle persönlich jede der 7 Orchestrator-Entscheidungen
  beantwortet (submit_plan → delegate_research → delegate_coding →
  submit_changes → complete_step ×2 → finish). Ergebnis: `status=done
  outcome=solved`, echter Fix geschrieben (String-Konkatenation →
  parametrisierte Query), Kosten $0.0244 / 9915 Tokens — ausschließlich vom
  echten Researcher- (huggingface) und Coder-Call (deepseek), alle 7
  Orchestrator-Einträge in `usage_records` korrekt mit
  `provider=claude_console` und 0 Tokens. Eine zusätzliche, bis dahin
  unentdeckte Lücke dabei gefunden und gefixt: `tools/cost_tracker.py`'s
  `PROVIDER_FALLBACK_PER_1M_USD` kannte `claude_console` nicht →
  `KeyError`, sobald die erste Orchestrator-Antwort in die Kostensumme
  einging. Fix: Zeilen-Eintrag `"claude_console": {"input": 0.0, "output":
  0.0}` ergänzt (Tokens sind ohnehin immer 0, der Wert ist inert).
  Zusätzlich beim ersten `finish`-Versuch beobachtet (kein Bug, erwartetes
  Verhalten): die Runtime lehnt `finish` ab, solange nicht jeder Plan-Schritt
  einzeln per `complete_step` bestätigt wurde (`research-1` war übersprungen
  worden) — Fehlermeldung war klar und selbsterklärend, zweiter Versuch mit
  `complete_step` davor lief durch.
- **Why**: Verifiziert, dass der in D-007 gefixte Pfad nicht nur
  theoretisch, sondern Ende-zu-Ende real funktioniert — inklusive Plan-
  Freigabe (Checkpoint 1), Schreib-Freigabe (Checkpoint 2) und Kosten-
  Buchhaltung.
- **Alternatives considered**: Keine — reiner Verifikationslauf.
- **Impact on other tasks**: Keins. Testartefakte (Scratch-Projekt,
  Session-JSONs, `sessions/claude_console/`) nach dem Lauf entfernt.
- **Approved by**: human (explizit angefragter Live-Test, Ergebnis nach
  Abschluss berichtet)

---

### D-009 — Feature: Gemini als automatischer Researcher-Fallback
- **Date**: 2026-12-21 · **Task**: feature-add (researcher-fallback) · **Type**: implementation
- **What was done**: `tools/call_researcher.py` faengt jetzt eine Exception
  aus dem primaeren Researcher-Call (huggingface/GLM-5.3) ab und wiederholt
  sie einmal mit dem konfigurierten Fallback-Provider, statt den Fehler
  direkt durchzureichen. Neue Config: `RESEARCHER_FALLBACK_PROVIDER`
  (Env `SUPERHIRN_RESEARCHER_FALLBACK_PROVIDER`, Default leer/kein
  Fallback) + Helper `researcher_fallback_provider()` in `config.py`. Bei
  Fallback wird ein `researcher_fallback`-Event geloggt
  (primary_provider/fallback_provider/task_type/error). Scheitert auch der
  Fallback, schlaegt dessen Exception durch (kein stiller Doppel-Fehler).
  `~/.superhirn_env` setzt `SUPERHIRN_RESEARCHER_FALLBACK_PROVIDER="gemini"`
  — fuer dieses Projekt also aktiv: huggingface (GLM-5.3) primaer, Gemini
  als Fallback. 4 neue/geaenderte Tests in `tests/test_call_researcher.py`
  (Fallback-Erfolg, Fallback-auch-fehlgeschlagen, kein-Fallback-konfiguriert,
  bestehender Default-Test unveraendert), volle Suite danach gruen bis auf
  zwei vorbestehende, umgebungsabhaengige Fehlschlaege in
  `test_orchestrator.py`/`test_superhirn_cli.py` (harter Literalwert
  `"deepseek-flash"` gegen die D-0xx-Umstellung auf `deepseek-v4-pro` als
  Coder-Modell in `~/.superhirn_env` — bestehen auch ohne diese Aenderung,
  per `git stash` verifiziert).
- **Why**: Nutzer wollte Gemini als Fallback, falls der primaere
  Researcher-Call (Hugging Face) fehlschlaegt, statt den ganzen Audit-/
  Scaffold-Lauf an einem einzelnen Provider-Ausfall scheitern zu lassen.
- **Alternatives considered**: Researcher-Provider komplett auf Gemini
  umstellen (kein echter Fallback, nur ein Wechsel) — verworfen, weil
  explizit "Fallback" gewuenscht war, nicht ein Tausch des Primaer-Providers.
- **Impact on other tasks**: Keins fuer andere Installationen — Default
  (`SUPERHIRN_RESEARCHER_FALLBACK_PROVIDER` unset) bleibt unveraendertes
  Verhalten (Exception schlaegt wie bisher direkt durch).
- **Approved by**: human ("gemini als fallback einschalten")

---

### D-010 — Fix: Preistabelle aktualisiert + Usage-Records taggen tatsächlichen Researcher-Provider
- **Date**: 2026-12-21 · **Task**: review-finding (Architektur-Review, siehe
  AGENT_ARCH.md-Risikotabelle) · **Type**: bugfix
- **What was done**: Drei Befunde aus einer Architektur-Review behoben:
  1. `tools/cost_tracker.py`: `gemini-4-carbon` war mit dem Promo-Preis
     $2.00/$10.00 eingetragen, der laut
     https://cloud.google.com/vertex-ai/generative-ai/pricing nur bis
     2026-11-30 galt — seit 2026-12-01 gilt $4.00/$20.00 (bestätigt auch auf
     https://aistudio.google.com/docs/pricing). Preis aktualisiert, Test
     `test_gemini_4_carbon_rate_reflects_the_2026_12_01_price_increase`
     ergänzt. Relevant, weil D-009s Gemini-Fallback dieses Modell fuer
     `--task audit` real nutzen kann — der alte Preis haette
     `AUTONOMOUS_MAX_COST_USD` real bis zum 2-fachen unterlaufen lassen.
  2. `deepseek-v4-pro`: flacher Schaetzwert $1.74/$3.48 durch die auf
     https://api-docs.deepseek.com/quick_start/pricing dokumentierten
     Peak-/Cache-Miss-Werte $1.32/$3.96 ersetzt (DeepSeek bepreist nach
     Peak/Off-Peak und Cache-Hit/Miss, kein Flatrate) — weiterhin bewusst
     der teuerste reale Fall als pessimistische Schaetzung. Test
     `test_deepseek_v4_pro_rate_uses_the_pessimistic_reported_estimate`
     entsprechend angepasst.
  3. `tools/call_gemini.py` setzt jetzt `parsed["provider"] = "gemini"`
     (Gegenstueck zu `call_huggingface.py`s `"huggingface"`-Tag). Die drei
     Stellen, die Researcher-Usage-Records bauen (`tools/orchestrator.py`
     zweimal, `tools/agent_runtime.py`, `tools/pipeline.py`) lesen den
     Provider jetzt aus `output.get("provider", config.researcher_provider())`
     statt blind aus der statischen Config — sonst haette ein per D-009
     ausgeloester Fallback-Call im Usage-Record/Session-Log weiterhin
     "huggingface" behauptet, obwohl tatsaechlich Gemini gelaufen ist. Der
     Dollarbetrag war davon nicht betroffen (Modell-Lookup in `rates_for()`
     geht zuerst nach dem korrekten `model`-Feld), aber die Provider-Spalte
     in Reports waere falsch gewesen. Neue Tests:
     `test_call_gemini.py::test_real_mode_sends_prompt_and_parses_model_json`
     (Provider-Assertion ergaenzt),
     `test_orchestrator.py::test_run_plan_usage_record_reflects_actual_fallback_provider`.
  Volle Suite danach gruen (224/224) bei entfernten Session-Env-Variablen;
  dieselben zwei vorbestehenden, umgebungsabhaengigen Fehlschlaege wie in
  D-009 bestehen weiter unveraendert, wenn `SUPERHIRN_ORCHESTRATOR_PROVIDER`/
  `DEEPSEEK_CODER_MODEL` aus der Shell geerbt werden.
- **Why**: Ein angefragtes Architektur-Review deckte die drei oben genannten
  Lücken auf; der Nutzer bat um sofortige Umsetzung ("ja umsetzen").
- **Alternatives considered**: Peak/Off-Peak- und Cache-Hit/Miss-Erkennung
  fuer DeepSeek tatsaechlich im `usage`-Dict mitfuehren statt eines flachen
  Pessimismus-Werts — verworfen als Scope-Erweiterung ueber den gemeldeten
  Befund hinaus; der flache pessimistische Wert bleibt im Sinne von D-0xx
  (sichere Fehlerrichtung fuer den Budget-Deckel) ausreichend.
- **Approved by**: human ("ja umsetzen")
