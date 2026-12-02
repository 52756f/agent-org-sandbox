# BUG_PLAN — Review Findings "fix all"

- Exact files to modify: `tools/agent_runtime.py`, `superhirn.py`, `tools/plan_gates.py`, `tools/mcp_tool_bridge.py` sowie neue `tools/*`-Module.
- Files NOT to touch: `tests/` außer neuen Regressionstests, `config.py`, `tools/call_*.py`.
- Changes:
  1. `tools/agent_runtime.py`: MCP-Tool-Specs in State und Prompt aufnehmen.
  2. `tools/plan_gates.py`: partial-Finish an Planschritt-Nachweis koppeln.
  3. `tools/mcp_tool_bridge.py`: nicht erreichbare Server als Event melden.
  4. `tools/agent_runtime.py`: Schleifenvariable umbenennen.
  5. `superhirn.py`: Projekt-Dossier-Helfer extrahieren.
  6. `tools/agent_runtime.py`: Prompt-Digests extrahieren.
- Conventions: snake_case, PascalCase, UPPER_SNAKE.
- Side effects check: CLI-Verhalten und Session-Format unverändert.
- Test plan: Regressionstests zuerst, dann `pytest` und `ruff`.
- Rollback plan: Änderungen einzeln committen oder mit `git diff` zurückrollen.
- CODEBASE.md update: Ja — neue Module und MCP-Schema-Verhalten dokumentieren.
- ARCHITECTURE.md update: Ja — modulare Aufteilung ergänzen.
