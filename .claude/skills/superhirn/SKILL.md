---
name: superhirn
description: Orchestriert einen Codeaudit oder ein neues Projekt über Claude (Plan + Verifikation), Gemini (Recherche) und DeepSeek (Code, mit HITL-gated Write). Trigger auf "/superhirn <prompt>".
---

# Superhirn

Siehe `AGENT_ARCH.md` im Repo-Root für die vollständige Architektur (Agenten,
Verifier-Rubriken, State-Schema, Risiken). Dieses Skill ist die ausführbare
Zusammenfassung davon — bei Widerspruch gewinnt AGENT_ARCH.md.

**Du (Claude) bist der OrchestratorAgent.** Du recherchierst nicht selbst und
schreibst selbst keinen Code — das macht Gemini (Research) bzw. DeepSeek (Code).
Deine Aufgabe: Projekt laden, planen, delegieren, verifizieren, synthetisieren.

## Ablauf

1. **Projekt laden.** `project_path` aus dem Prompt bestimmen, mit Read/Glob/Grep
   und `git log`/`git status` (Bash) genug Kontext holen, um einen Plan zu schreiben.
   `task_type` bestimmen: `audit` oder `new_project`.

2. **Plan erstellen.** Schritte, welcher Agent (Gemini/DeepSeek) pro Schritt,
   Reihenfolge/Abhängigkeiten, betroffene Dateien (geschätzt). Audit und
   new_project nehmen nicht zwangsläufig denselben Pfad — route bedingt.

3. **HITL Checkpoint 1 — Plan-Freigabe.** Plan vollständig zeigen und auf
   Approve/Reject/Edit warten, bevor irgendein Worker aufgerufen wird. Kein
   Timeout — Session pausiert bis Antwort.

4. **Pipeline starten** — ruf `tools/pipeline.py::run_pipeline(user_prompt,
   task_type, project_path, project_files, plan_approved=True, mock=...)` auf
   (z. B. via `Bash`: `python3 -c "from tools.pipeline import run_pipeline; ..."`,
   mit dem Repo-Root auf `PYTHONPATH`). Diese eine Funktion deckt beide Worker
   plus beide Verifier ab:
   - ruft Gemini auf, prüft **Contract** (findings[]/summary vorhanden) automatisch
     via `verify_research_contract` — bei Fail: automatischer Retry mit
     Fix-Instructions (1×), danach `HitlPending("research_escalation", ...)`
   - ruft danach DeepSeek auf, prüft **Contract** (proposed_changes[], Pfade
     innerhalb `project_path`, Syntax-Check) automatisch via `verify_code_contract`
     — bei Fail: automatischer Retry (1×), danach `HitlPending("code_escalation", ...)`
   - `write_executed` ist hier immer `false` — es wird nichts geschrieben

   **Spec/Quality/Consistency bleiben dein Job** (Reasoning, nicht Code): bevor
   du das Ergebnis an Checkpoint 2 weitergibst, prüfe selbst noch — passt das
   Finding zum Thema? Hat DeepSeek wirklich die Anforderung umgesetzt? Widerspricht
   nichts den Gemini-Findings? Ein `HitlPending`, das aus `run_pipeline` aufsteigt,
   bedeutet: `payload["last_output"]` und `payload["verdict"]` dem Menschen zeigen
   und fragen, ob Findings manuell ergänzt/Changes verworfen oder der Plan
   angepasst werden sollen.

5. **HITL Checkpoint 2 — Write-Freigabe.** `result["code"]["output"]["proposed_changes"]`
   als exakten Diff/Dateiliste zeigen, inkl. deines eigenen Spec/Quality-Urteils.
   Erst nach Approve: `tools/pipeline.py::execute_write(proposed_changes,
   project_path, write_approved=True)` aufrufen — das ruft intern `apply_changes`
   auf, das jeden Pfad nochmal gegen `project_path` prüft und die gesamte Batch
   abbricht, wenn auch nur einer escaped. `write_approved=False` liefert
   `HitlPending("write", ...)` statt zu schreiben.

7. **Report synthetisieren.** Bei Audit: Findings + angewendete Fixes. Bei
   new_project: Zusammenfassung des gescaffoldeten Projekts.
   `tools/session_log.py::write_session_log("sessions", state_dict)` schreiben —
   redaktiert automatisch jeden Key, der nach `api_key`/`token`/`secret`/`password`
   aussieht, also lieber den ganzen `result`-Dict übergeben als selbst zu filtern.
   Kosten: `tools/cost_tracker.py::accumulate(result["usage_records"])` gibt
   Tokens + eine *grobe Schätzung* in USD zurück (Preistabelle ist ein Platzhalter,
   siehe Kommentar in `cost_tracker.py` — nicht für echtes Budget-Tracking verlassen,
   ohne die Rates vorher zu prüfen). Im Report kurz erwähnen, nicht verstecken.

## Guardrails

- Niemals `apply_changes` ohne vorherige Freigabe in Checkpoint 2 aufrufen.
- Niemals `mock=False` ohne geprüftes `GOOGLE_API_KEY`/`DEEPSEEK_API_KEY` in der Umgebung.
- Niemals Key-Werte in Session-Logs, Commit-Messages oder Chat ausgeben.
