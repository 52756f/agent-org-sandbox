# TASKS — Superhirn
> Onboarded via vibe-init on 2026-12-02.
> This project was not built using the vibe-* framework.
> TASKS.md starts here. All future work tracked from this point forward.

## What we're working with
Python-CLI-Code-Orchestrator mit drei externen Modellrollen, HITL, MCP-Bridge,
Budgets und Session-Logging.

## Active work
(nothing yet — add a feature with `feature:` or fix a bug with `bug:`)

## Completed
✅ Claude als Orchestrator-Provider (interaktiv, ohne API-Key) (10/10 ✅) — 2026-12-13
   Zweiter Orchestrator-Provider `claude_console`: Plan/Review/Report laufen
   als Datei-Handoff an den Claude-Code-Agenten in der Konsole statt über
   DeepSeek-API — kein ANTHROPIC_API_KEY, kein Netzwerk-Call. Default bleibt
   `deepseek`, 0 Verhaltensänderung ohne gesetzte Env-Var. 215/215 Tests grün.
   Abweichungen: D-005 (Monkeypatch-Ziele + Provider-Label-Fix), README.md-
   Konsistenzfix — beide in vibe/DECISIONS.md.
   Live-Test (2026-12-13) deckte eine echte Lücke auf: `--mode autonomous`
   (der empfohlene Default) lief am neuen Dispatch komplett vorbei
   (`tools/agent_runtime.py:DeepSeekDecisionMaker` rief `call_deepseek_json`
   direkt). Gefixt + ein zweiter Folgefehler (`tools/cost_tracker.py` kannte
   `claude_console` nicht) — siehe D-007/D-008. Danach ein kompletter
   autonomer Audit-Lauf Ende-zu-Ende erfolgreich gegen ein Testprojekt
   verifiziert (Plan→Research→Fix→Write→Finish, $0.0244 Realkosten).
   → Full specs: vibe/features/2026-12-13-claude-orchestrator-console/FEATURE_TASKS.md
(prior work before 2026-12-02 not tracked — project onboarded on 2026-12-02)

## Phase gates
(not applicable — project pre-dates vibe-* framework)

## What just happened
✅ T-010 · superhirn-Skill — fertig, Feature komplett (10/10)
   SKILL.md um den Claude-Console-Modus ergänzt (28 reine Einfügungen, nichts
   Bestehendes geändert). 215/215 Tests grün.
   Committed: feat(claude-orchestrator-console): T-010 — superhirn skill, claude_console mode

## What's next
Run `review:` für eine Qualitäts-Baseline über das neue Feature, oder
`feature:`/`bug:` für die nächste Arbeit.

## Phase 1 gate
✅ review: phase 1 — passed 2026-12-02 · 0 P0, 0 P1 (P2/P3 to backlog)
   [x] RFX-001 · agent_runtime.py in fokussierte Module zerlegen
   [x] RFX-002 · superhirn.py in fokussierte Module zerlegen
   [x] RFX-003 · MCP-Tool-Schemas in den Orchestrator-Prompt aufnehmen
   [x] RFX-004 · partial-Finish an Planschritt-Nachweis koppeln
   [x] RFX-005 · MCP-Serverausfälle sichtbar melden
   [x] RFX-006 · Feld-/Variablennamenskollision beheben
   → Full report: vibe/reviews/phase-1-review.md
