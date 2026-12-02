# BUG_SPEC — Review Findings "fix all"

- Bug summary: Phase-1-Review hat 2 P0 und 4 P1 Befunde ergeben; alle sollen behoben werden.
- Files involved: `superhirn.py`, `tools/agent_runtime.py`, `tools/plan_gates.py`, `tools/mcp_tool_bridge.py`.
- Root cause: zwei überladene Kernmodule, fehlende MCP-Tool-Schemas, zu weiches Finish-Gate, stille MCP-Fehler, Variablenkollision.
- Confidence: hoch — Befunde sind durch Ruff, Zeilennummern und reale Laufbeobachtungen belegt.
- Blast radius: CLI, autonome Runtime, MCP-Bridge, Plan-Gates und deren Tests.
- Fix approach: kleine Korrekturen zuerst; die beiden Monolithen in getrennte Module extrahieren.
- What NOT to change: Modell-Routing, Write-Pfad, HITL-Semantik, externe API-Verträge.
- Verification plan: pytest, ruff, gezielte Regressionstests.
- Regression test: vorhandene Tests müssen grün bleiben; neue Tests für MCP-Schema-Anzeige und partial-Finish.
