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
