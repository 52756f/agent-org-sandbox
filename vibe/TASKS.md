# TASKS — Superhirn
> Onboarded via vibe-init on 2026-12-02.
> This project was not built using the vibe-* framework.
> TASKS.md starts here. All future work tracked from this point forward.

## What we're working with
Python-CLI-Code-Orchestrator mit drei externen Modellrollen, HITL, MCP-Bridge,
Budgets und Session-Logging.

## Active work
🔄 Claude als Orchestrator-Provider (interaktiv, ohne API-Key) (9/10)
   Estimated: approx. 15-22 hours (S: 7, M: 3)
   [x] T-001 · config.py Provider-Switch — Umgebungsvariable für den Wechsel DeepSeek/Claude-Console
   [x] T-002 · tools/usage.py Normalizer — Platzhalter-Kostenfelder für den Claude-Console-Pfad
   [x] T-003 · tools/call_claude_console.py — Request/Response-Datei-Handoff (Kernstück)
   [x] T-004 · tools/call_orchestrator.py — Weiche zwischen DeepSeek und Claude-Console
   [x] T-005 · tools/orchestrator.py umstellen — Plan/Review/Report rufen die neue Weiche statt DeepSeek direkt
   [x] T-006 · Tests für den Datei-Handoff (Timeout, kaputtes JSON, Erfolgsfall)
   [x] T-007 · Tests für die Weiche (DeepSeek/Claude-Console/unbekannt)
   [x] T-008 · Regressionscheck — volle Testsuite + Linter müssen weiter sauber sein
   [x] T-009 · Anleitung howto/CLAUDE_CONSOLE.md + CODEBASE.md aktualisieren
   [ ] T-010 · superhirn-Skill um den Claude-Console-Modus ergänzen
   → Full specs: vibe/features/2026-12-13-claude-orchestrator-console/FEATURE_TASKS.md (agent use)

## Completed
(prior work not tracked — project onboarded on 2026-12-02)

## Phase gates
(not applicable — project pre-dates vibe-* framework)

## What just happened
✅ T-009 · Doku — fertig
   howto/CLAUDE_CONSOLE.md angelegt, vibe/CODEBASE.md §4/§8/§9 + Changelog
   aktualisiert. Dabei noch eine veraltete Aussage in howto/README.md §4
   gefixt ("Claude darf nie planen/reviewen" — gilt jetzt nur für den
   Default-Fall). 215 Tests weiter grün.

## What's next
⬜ T-010 · .claude/skills/superhirn/SKILL.md — Claude-Console-Abschnitt ergänzen
   Letzter Task dieses Features.
Say "next" to begin.

## Phase 1 gate
✅ review: phase 1 — passed 2026-12-02 · 0 P0, 0 P1 (P2/P3 to backlog)
   [x] RFX-001 · agent_runtime.py in fokussierte Module zerlegen
   [x] RFX-002 · superhirn.py in fokussierte Module zerlegen
   [x] RFX-003 · MCP-Tool-Schemas in den Orchestrator-Prompt aufnehmen
   [x] RFX-004 · partial-Finish an Planschritt-Nachweis koppeln
   [x] RFX-005 · MCP-Serverausfälle sichtbar melden
   [x] RFX-006 · Feld-/Variablennamenskollision beheben
   → Full report: vibe/reviews/phase-1-review.md
