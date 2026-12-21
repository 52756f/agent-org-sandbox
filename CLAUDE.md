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
**Aktuelle Rollenbelegung (`~/.superhirn_env`, seit 2026-12-19, siehe `vibe/DECISIONS.md`):** Orchestrator ist **Claude** (`SUPERHIRN_ORCHESTRATOR_PROVIDER=claude_console`, Konsolen-Handoff statt DeepSeek-API), Coder ist **deepseek-v4-pro** (`DEEPSEEK_CODER_MODEL`, vorher deepseek-flash). Ohne diese Env-Datei wäre der Default-Orchestrator die DeepSeek-API. Researcher ist standardmäßig GLM-5.3 über Hugging Face, mit **Gemini als automatischem Fallback** seit 2026-12-21 (`SUPERHIRN_RESEARCHER_FALLBACK_PROVIDER=gemini`, `tools/call_researcher.py`): schlägt der Hugging-Face-Call fehl, wird einmal automatisch mit Gemini wiederholt, bevor der Fehler durchschlägt. Siehe `.claude/skills/superhirn/SKILL.md`, Abschnitt „Claude-Console-Modus".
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

<!-- ACTIVE FEATURE: none -->

## Active bug

<!-- ACTIVE BUG: none -->

## No phase gates

This project was not built with the vibe-* framework.
Use `review:` on demand.

## What's untracked

All work before 2026-12-02 is untracked.
`vibe/SPEC.md` is PROVISIONAL — verify before using `review:` as a correctness reference.
