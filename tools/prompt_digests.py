"""Prompt and digest builders for the autonomous runtime.

The decision prompt and its digest helpers are kept in their own module so the
runtime loop stays focused on execution and hard boundaries. These functions
only read ``AgentState``; they never mutate it.
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from tools.agent_runtime import AgentState, Budget


def _clip(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    return text[:limit] + f"\n... [gekuerzt: {len(text) - limit} Zeichen]"


def _json(value: object, limit: int = 4000) -> str:
    return _clip(json.dumps(value, ensure_ascii=False, default=str), limit)


def _agent_calls(state: AgentState) -> int:
    return sum(
        1
        for entry in state.history
        if entry.get("action") in ("delegate_research", "delegate_coding")
    )


def _research_digest(state: AgentState) -> str:
    if not state.research:
        return "(noch keine Research-Ergebnisse)"
    lines = []
    for index, item in enumerate(state.research[-5:]):
        output = item["output"]
        lines.append(
            f"[R{index}] task={item['task'][:200]}\n"
            f"summary={str(output.get('summary', ''))[:1000]}"
        )
        for finding in (output.get("findings") or [])[:5]:
            lines.append(
                f"  - {finding.get('topic')}: {str(finding.get('finding'))[:500]} "
                f"(source: {finding.get('source')})"
            )
    return _clip("\n".join(lines), 12000)


def _patch_digest(state: AgentState) -> str:
    if not state.patches:
        return "(noch keine Code-Vorschlaege)"
    lines = []
    for index, patch in enumerate(state.patches):
        files = [f"{c.get('action')}:{c.get('file')}" for c in patch["changes"]]
        chars = sum(len(c.get("content") or "") for c in patch["changes"])
        status = (
            "applied"
            if index in state.applied_patches
            else "rejected"
            if index in state.rejected_patches
            else "PENDING"
        )
        lines.append(
            f"[P{index}] task={patch['task'][:200]} files={', '.join(files)} "
            f"chars={chars} status={status}"
        )
    return _clip("\n".join(lines), 6000)


def _mcp_digest(state: AgentState) -> str:
    if not state.mcp_tool_results:
        return "(noch keine MCP-Tool-Ergebnisse)"
    lines = []
    for item in state.mcp_tool_results[-8:]:
        lines.append(
            f"- {item.get('server')}:{item.get('tool')} -> "
            f"{_clip(str(item.get('result', '')), 2000)}"
        )
    return _clip("\n".join(lines), 12000)


def _mcp_capabilities(state: AgentState) -> str:
    if not state.mcp_config:
        return "(keine MCP-Server konfiguriert)"
    if state.mcp_tool_specs:
        lines = []
        for spec in state.mcp_tool_specs:
            schema = spec.get("input_schema") or {}
            schema_text = json.dumps(schema, ensure_ascii=False, default=str)
            lines.append(
                f"- {spec.get('server')}.{spec.get('name')}: {spec.get('description') or ''} "
                f"arguments={schema_text[:600]}"
            )
        return "\n".join(lines)
    allowed_servers = (state.mcp_config.get("policy") or {}).get("orchestrator") or {}
    lines = []
    for server in sorted(allowed_servers):
        tools = allowed_servers[server]
        tool_list = "*" if tools == "*" else ", ".join(tools)
        lines.append(f"- {server}: {tool_list}")
    return "\n".join(lines) or "(keine MCP-Server fuer den Orchestrator freigegeben)"


def _dossier_digest(state: AgentState, limit: int = 30000) -> str:
    if not state.project_dossier:
        return "(kein Projekt-Dossier geladen)"
    blocks: list[str] = []
    total = 0
    for path in sorted(state.project_dossier):
        content = state.project_dossier[path]
        chunk = f"=== {path} ===\n{content}\n=== END {path} ==="
        remaining = limit - total
        if remaining <= 0:
            blocks.append("... Dossier gekuerzt")
            break
        blocks.append(chunk[:remaining])
        total += len(blocks[-1])
    return _clip("\n\n".join(blocks), limit)


def _pending_patches(state: AgentState) -> list[int]:
    return [
        index
        for index in range(len(state.patches))
        if index not in state.applied_patches and index not in state.rejected_patches
    ]


def _history_digest(state: AgentState) -> str:
    if not state.history:
        return "(noch keine Aktionen)"
    return _clip(_json(state.history[-8:], 12000), 12000)


def _decision_prompt(state: AgentState, budget: Budget) -> str:
    usage = state.usage()
    remaining_calls = max(0, budget.max_agent_calls - _agent_calls(state))
    remaining_cost = max(0.0, budget.max_cost_usd - usage["estimated_cost_usd"])
    pending = _pending_patches(state)
    pending_block = (
        f"OFFENE PATCHES: {pending}. Deine naechste Aktion MUSS submit_changes "
        "sein (oder discard_patch fuer unvollstaendige Duplikate, dann neu "
        "coden). Kein weiteres delegate_coding, solange ein Patch offen ist.\n"
        if pending
        else ""
    )
    return f"""Du bist der autonome Superhirn-Orchestrator. Du entscheidest pro Runde genau EINE naechste Aktion. Du recherchierst und codest nicht selbst.

AUFTRAG:
{state.user_prompt}

TASK_TYPE: {state.task_type}
PROJEKT-ROOT: {state.project_path}
PROJEKTDATEIEN ({len(state.project_files)}): {", ".join(state.project_files[:200])}
REPO-DATEIEN ({len(state.repo_files or state.project_files)}): {", ".join((state.repo_files or state.project_files)[:300])}

PROJEKT-DOSSIER:
{_dossier_digest(state)}

PLAN-STATUS: {"APPROVED" if state.plan_approved else "NICHT APPROVED"}
PLAN: {_json(state.plan, 4000) if state.plan else "(noch keiner)"}
WRITE-SCOPE: {_json(state.plan_write_scope_files) if state.plan_write_scope_files else "(noch keiner)"}
INVENTORY: {_json(state.inventory) if state.inventory else "(keine — fuer audit Pflicht)"}
DEFINITION-OF-DONE: {_json(state.definition_of_done) if state.definition_of_done else "(noch nicht geprueft)"}
LETZTES HUMAN-FEEDBACK: {state.last_write_feedback or state.plan_feedback or "(keines)"}

RESEARCH:
{_research_digest(state)}

MCP-SERVER (ORCHESTRATOR):
{_mcp_capabilities(state)}

MCP-TOOL-ERGEBNISSE:
{_mcp_digest(state)}

CODE-VORSCHLAEGE:
{_patch_digest(state)}

{pending_block}
BISHERIGE AKTIONEN (letzte 8):
{_history_digest(state)}

BUDGET: agent_calls_remaining={remaining_calls}, iterations_remaining={max(0, budget.max_iterations - len(state.history))}, cost_remaining_usd={remaining_cost:.2f}

WERKZEUGE (genau eines waehlen):
- delegate_research: args={{"task": str, "files": [str]}}. Read-only Recherche/Ursachenanalyse.
- delegate_coding: args={{"task": str, "files": [str]}}. Erst nach approved Plan erlaubt.
- call_mcp_tool: args={{"server": str, "tool": str, "arguments": object}}. Fuehrt ein von der MCP-Policy erlaubtes Tool lokal aus. Ergebnis landet im naechsten Research-/Coding-Kontext.
- search_files: args={{"query": str, "files": [str] (optional, Default: REPO-DATEIEN)}}. Read-only Volltextsuche ueber Dateiinhalte; kostenlos (kein Modell-/API-Call, zaehlt nicht gegen das Agent-Call-Budget).
- discard_patch: args={{"patch_index": int, "reason": str}}. Verwirft einen unvollstaendigen/duplizierten Patch.
- submit_plan: args={{"plan": {{"goal": str, "baseline": str, "file_scope": {{"read": [str], "write": [str]}}, "steps": [{{"id": str, "agent": "gemini"|"deepseek", "goal": str, "detail_prompt": str, "files": [str], "depends_on": [str], "risks": [str], "done_when": str}}], "definition_of_done": [str], "open_questions": [str], "inventory": ...}}}}. HITL-Checkpoint 1. Der Plan benennt Ziel, Ausgangslage, Verantwortlichkeiten, Datei-Scope, Abhaengigkeiten, Risiken und Erfolgskriterien. Bei Schreibschritten ist inventory mit required targets noetig.
- submit_changes: args={{"patch_index": int}}. HITL-Checkpoint 2; schreibt erst nach Freigabe. Bei mehreren offenen Patches ist patch_index Pflicht.
- complete_step: args={{"step_id": str, "evidence": str}}. Markiert einen Planschritt als abgeschlossen; erzwungen vor partial/finish.
- finish: args={{"report": str, "outcome": "solved"|"partial"|"blocked"}}. Abschluss. "solved" wird blockiert, solange nicht alle Write-Scope-Dateien applied sind.
- abort: args={{"reason": str}}. Abbruch.

REGELN:
- Der freigegebene Gesamtplan ist verbindlich. Der Orchestrator leitet daraus
  rollenbezogene Arbeitsauftraege ab. Researcher und Coder duerfen das Wie
  innerhalb der vorgegebenen Ziele, Berechtigungen und Grenzen konkretisieren.
  Aenderungen an Ziel, Scope oder wesentlichen Anforderungen muessen an den
  Orchestrator zurueckgemeldet und neu freigegeben werden.
- Wenn require_plan_approval=true und PLAN-STATUS NICHT APPROVED ist, MUSS die
  allererste Aktion submit_plan sein. Vor menschlicher Freigabe sind MCP,
  Research, Coding, search_files und finish verboten; nur submit_plan und abort
  sind zulaessig. Nach Ablehnung muss submit_plan ueberarbeitet werden.
- Bei vielen REPO-DATEIEN lieber zuerst search_files nutzen, statt Dateien fuer
  delegate_research/delegate_coding zu erraten — kostet kein Budget.
- Vor delegate_coding muss submit_plan vom Menschen freigegeben sein.
- Nach Freigabe duerfen nur Ausfuehrungsdetails praezisiert werden, ohne neuen
  Checkpoint. Aenderungen an Ziel, Datei-Scope oder wesentlichen Schritten
  (id, agent, goal, done_when) erfordern erneut submit_plan mit menschlicher
  Freigabe; die Runtime vergleicht dazu den freigegebenen Plan-Kern.
- Bei audit vor submit_plan immer eine Bestandsaufnahme (inventory) machen;
  der deepseek-Schritt muss alle required targets als files nennen.
- Wenn ein Patch offen ist (nicht applied, nicht rejected): zuerst submit_changes.
  Kein weiteres delegate_coding, bevor der Mensch diesen Patch freigegeben oder
  abgelehnt hat.
- Unvollstaendige oder duplizierte Patches mit discard_patch verwerfen, bevor
  ein neuer, konsolidierter Patch erzeugt wird.
- status=rejected bedeutet: bereits erledigt. Nicht erneut discard_patch;
  mit dem naechsten offenen Patch weitermachen oder neu coden.
- Fasse zusammenhaengende Plan-Schritte in EINEM delegate_coding-Auftrag
  zusammen; jede Voll-Datei-Runde ist teuer.
- Nenne in args.files alle Dateien, die der Worker lesen/aendern soll — auch
  betroffene Tests. Die Runtime laedt angeforderte Dateien nach.
- Bei Signatur-/API-Aenderungen die betroffenen Tests im selben Patch
  aktualisieren (z. B. Test-Fakes mit neuer Signatur).
- Jede Agentenantwort kritisch pruefen; bei Zweifeln weitere Research beauftragen.
- Widerspruechliche Findings nicht ignorieren; Hypothesen pruefen lassen.
- Keine Datei schreiben; submit_changes ist der einzige Weg, und der Mensch entscheidet.
- Keine erfundenen Fakten. Stuetze Findings auf Datei-/Codebelege.
- Budgets nicht ueberschreiten. Bei unloesbarem Auftrag: finish mit outcome=blocked.
- outcome=solved nur, wenn alle Write-Scope-Dateien applied sind; sonst partial.
- Antworte AUSSCHLIESSLICH mit JSON:
  {{"thought": str, "assessment": {{"pass": bool, "reason": str, "issues": [str]}}, "action": str, "args": {{...}}}}
"""
