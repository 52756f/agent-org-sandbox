# CLAUDE.md — Superhirn
> 📥 Onboarded via vibe-init on 2026-12-02.
> This project pre-dates the vibe-* framework. All prior decisions are untracked.
> From this point forward, all decisions are logged in vibe/DECISIONS.md.

## Execution mode
VIBE_MODE=manual
<!-- manual: wait for "next" between tasks. autonomous: run tasks automatically. -->

## Project overview

**What it is:** Superhirn ist ein mehrschichtiger Code-Orchestrator, der einen Auftrag auf Orchestrator-, Researcher- und Coder-Rollen verteilt.
**Stack:** Python 3.10+ CLI + DeepSeek + Hugging Face GLM-5.3 + Gemini-Fallback + MCP.
**Codebase scale:** etwa 88 Dateien; zentrale Suite in `tests/`, Laufzeitlogik in `tools/`.

## Commands

```bash
# Test
python3 -m pytest -q

# Lint
ruff check .

# Lauf
python3 superhirn.py "<prompt>" --project <project> --task audit --mode autonomous
python3 superhirn.py "<prompt>" --path <project> --task new_project --mode autonomous

# Event-Log mitlesen
python3 superhirn-log.py --event-log /root/tmp/superhirn-events.jsonl --follow
```

## Session startup — read in this order

1. `CLAUDE.md` (this file)
2. `vibe/CODEBASE.md`
3. `vibe/ARCHITECTURE.md`
4. `vibe/SPEC_INDEX.md`
5. `vibe/TASKS.md`

## Code style and conventions

**Files:** snake_case — `agent_runtime.py`
**Functions:** snake_case — `run_autonomous`
**Classes:** PascalCase — `AgentState`
**Constants:** UPPER_SNAKE — `MAX_DISCOVERED_FILES`
**Imports:** `tools.*` nach Eintrag des Repo-Roots in `sys.path`
**Error handling:** Retry mit Backoff, danach Contract-Check

## Architecture rules

- Orchestrator recherchiert und codiert nicht selbst.
- Researcher ist read-only.
- Coder liefert nur Vorschläge; geschrieben wird ausschließlich über `apply_changes.py`.
- Plan und Writes erfordern menschliche Freigabe.
- Exchange-/Datenbankzugriffe laufen über MCP-Policy.

## Working rules (every task)

- **Surgical edits.** Change the minimum lines needed.
- **Do not rewrite tests to pass.**
- **Do not guess unknown values.**
- **Ask before destructive actions.**
- **Do not add dependencies.**
- **Comments say why, not what.**

## Session completion checklist

- [ ] Code works
- [ ] Naming conventions followed
- [ ] Error handling consistent
- [ ] `vibe/CODEBASE.md` updated if structure changed
- [ ] `vibe/DECISIONS.md` updated if decision made
- [ ] `vibe/TASKS.md` updated

## Active feature

<!-- ACTIVE FEATURE: Claude als Orchestrator-Provider (interaktiv, ohne API-Key) -->
> Folder: vibe/features/2026-12-13-claude-orchestrator-console/ | Added: 2026-12-13

---
### Active Feature: Claude als Orchestrator-Provider (interaktiv, ohne API-Key)
> Folder: vibe/features/2026-12-13-claude-orchestrator-console/ | Added: 2026-12-13

**Feature summary**: Zweiter Orchestrator-Provider `claude_console` — Plan/
Review/Report-Prompts gehen als Datei-Handoff an den Claude-Code-Agenten in
derselben Konsole statt an eine API; kein `ANTHROPIC_API_KEY`. Default bleibt
`deepseek`.

**Files in scope**: `config.py` · `tools/usage.py` ·
`tools/call_claude_console.py` (neu) · `tools/call_orchestrator.py` (neu) ·
`tools/orchestrator.py` · `tests/test_call_claude_console.py` (neu) ·
`tests/test_call_orchestrator.py` (neu) · `howto/CLAUDE_CONSOLE.md` (neu) ·
`.claude/skills/superhirn/SKILL.md` (nur Ergänzung, bestehende Guardrails
bleiben)

**Files out of scope**: `tools/call_deepseek.py`, `tools/call_gemini.py`,
`tools/call_huggingface.py`, `tools/call_researcher.py`, `tools/plan_gates.py`,
`tools/plan_contract.py`, `tools/apply_changes.py`, `tools/mcp_*.py`,
`tools/pipeline.py`, `tools/agent_runtime.py`

**Design system**: entfällt — kein UI.

**Conventions** (aus vibe/CODEBASE.md §10 + vibe/ARCHITECTURE.md):
- Provider-Switch nach dem Vorbild `RESEARCHER_PROVIDER`/`call_researcher.py`.
- Externe Abhängigkeiten sind mockbar, Tests berühren nie echtes Netz/echtes
  Warten.
- Nicht erreichbare/fehlende externe Antworten werden als Event gemeldet,
  nie still übersprungen.

**Scope changes**: Wenn der Nutzer "change:" sagt — sofort stoppen und
vibe-change-spec ausführen.

**Boundaries:**
Always: ARCHITECTURE.md-Patterns folgen · bestehende Tests nach jeder
        Änderung laufen lassen · Default-Provider `deepseek` bleibt
        unverändert · vibe/CODEBASE.md bei neuen Dateien aktualisieren ·
        vibe/TASKS.md nach jedem Task in Klartext aktualisieren

Ask first: Änderungen an `tools/plan_gates.py`/`tools/apply_changes.py` ·
           jede Lockerung der HITL-Freigabe im Code (nicht nur im
           Konsolen-Workflow) · neue Abhängigkeiten

Never: Verhalten von Coder-/Researcher-Pfad ändern · Plan-/Write-Freigabe
       (Checkpoint 1/2) entfernen oder umgehen · `ANTHROPIC_API_KEY` oder
       einen echten Netzwerk-Call für den `claude_console`-Pfad einführen

**Session startup:**
1. CLAUDE.md lesen · 2. vibe/CODEBASE.md · 3. vibe/ARCHITECTURE.md ·
4. vibe/SPEC_INDEX.md · 5. vibe/TASKS.md · 6. FEATURE_TASKS.md dieses Ordners
7. Vor jedem Task bestätigen, bevor Code geschrieben wird.

**Between tasks:** "next" löst exakt diese Sequenz aus:
1. `.venv/bin/python3 -m pytest -q`
2. `~/.local/bin/ruff check .`
3. Code-Änderungen committen:
   `git commit -m "feat(claude-orchestrator-console): [TASK-ID] — ..."`
4. Doku-Änderungen separat committen (FEATURE_TASKS.md, vibe/TASKS.md,
   vibe/DECISIONS.md, vibe/CODEBASE.md)
5. TASKS.md neu lesen → nächsten Task in Klartext nennen → bestätigen.

**Session completion:** Haupt-Checkliste oben in CLAUDE.md befolgen.
---

<!-- /ACTIVE FEATURE -->

## Active bug

<!-- ACTIVE BUG: none -->

## No phase gates

This project was not built with the vibe-* framework.
Use `review:` on demand.

## What's untracked

All work before 2026-12-02 is untracked.
`vibe/SPEC.md` is PROVISIONAL — verify before using `review:` as a correctness reference.
