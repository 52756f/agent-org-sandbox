# BUG_TASKS — Review Findings "fix all"

### BUG-001 · Regressionstests schreiben
- Status: [x]
- Touches: `tests/test_agent_runtime.py`, `tests/test_plan_gates.py`
- Kriterien: Tests scheitern auf dem aktuellen Stand und decken MCP-Schema-Anzeige, partial-Finish, MCP-Ausfallmeldung ab.

### BUG-002 · Kleine Korrekturen umsetzen
- Status: [x]
- Touches: `tools/agent_runtime.py`, `tools/plan_gates.py`, `tools/mcp_tool_bridge.py`
- Kriterien: P1-001, P1-002, P1-003, P1-004 behoben; Tests grün.

### BUG-003 · Monolithen verkleinern
- Status: [x]
- Touches: `superhirn.py`, `tools/agent_runtime.py`, neue `tools/*`-Module
- Kriterien: beide Dateien unter 1000 Zeilen; Verhalten unverändert.

### BUG-004 · Dokumentation aktualisieren
- Status: [x]
- Touches: `vibe/CODEBASE.md`, `vibe/ARCHITECTURE.md`, `vibe/DECISIONS.md`
- Kriterien: neue Module dokumentiert; Gate nach Re-Review aktualisiert.
