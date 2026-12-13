---
name: superhirn
description: Startet den Superhirn-Audit/Scaffold-Lauf. Orchestrator ist DeepSeek v4 Pro, Coder ist DeepSeek Flash, Researcher ist GLM-5.3 über Hugging Face. Trigger auf "/superhirn <prompt>".
---

# Superhirn

**Wichtig: Dieses Skill ist nicht der Orchestrator.** Planung, Reviews und der
Abschlussreport laufen über `deepseek-v4-pro`; der Coder ist `deepseek-flash`,
der Researcher läuft standardmäßig als GLM-5.3 über Hugging Face. Dieses Skill ist nur noch ein duenner Launcher,
damit nicht fuer jede Planungs-/Pruefrunde teure Tokens verbraucht werden.

Vollstaendige Architektur: `AGENT_ARCH.md` im Repo-Root. Repo-Root ist das
Verzeichnis mit `AGENT_ARCH.md`, `superhirn.py` und `tools/orchestrator.py`.
Es steht in `$SUPERHIRN_ROOT` (siehe `howto/README.md`); falls die Variable
fehlt, vom Skill-Verzeichnis aus aufwaerts suchen.

## Ablauf

1. **Nichts selbst analysieren.** Kein Projekt lesen, kein Plan im Kopf
   erstellen, keine Findings/Code-Reviews selbst schreiben. Das macht der
   DeepSeek-Orchestrator im CLI.

2. **CLI starten** (autonomer Modus; aus dem Repo-Root, damit `tools/`
   importierbar ist):

   ```bash
   python3 "$SUPERHIRN_ROOT/superhirn.py" "<user-prompt>" \
     --path "<project_path>" --task audit --mode autonomous
   ```

   Bei neuen Projekten `--task new_project`. Optional:
   `--files a.py b.go`, `--sessions <dir>`, `--mock` (keine API-Calls),
   `--yes` (HITL automatisch freigeben, nur wenn der Mensch das explizit will),
   `--max-agent-calls`, `--max-iterations`, `--max-cost`.

   `--mode pipeline` ist der alte feste Ablauf (Research → Code) als Fallback.

3. **Autonome Schleife.** Der DeepSeek-v4-Pro-Orchestrator entscheidet pro
   Runde selbst, ob er Research (`delegate_research`), Coding
   (`delegate_coding`), einen Plan (`submit_plan`), Changes
   (`submit_changes`), Abschluss (`finish`) oder Abbruch (`abort`) braucht.
   Das CLI fuehrt das Tool aus und gibt das Ergebnis zurueck.

4. **HITL Checkpoint 1 — Plan.** Sobald der Orchestrator `submit_plan` aufruft,
   zeigt das CLI den Plan und fragt `Plan freigeben?` (`y`/`n`/`e` + Feedback).
   Erst danach ist `delegate_coding` erlaubt. Bei Ablehnung bekommt der
   Orchestrator das Feedback und kann den Plan ueberarbeiten.

5. **HITL Checkpoint 2 — Write.** Bei `submit_changes` zeigt das CLI pro Datei
   den Diff und fragt `Write freigeben?`. Optionen: `y`, `n`, `only 1,2`,
   `exclude 2`. Erst danach schreibt `execute_write` — mit Pfad-Whitelist und
   All-or-Nothing pro Batch. Weitere Iterationen sind danach moeglich.

6. **Report.** Das CLI schreibt den DeepSeek-Report, die Kostenschaetzung und
   das Session-Log nach `sessions/`. Dieses Skill gibt die Ausgabe nur weiter.

## Guardrails

- Dieses Skill darf **keine** Projektdateien editieren. Der einzige Schreibpfad
  ist das CLI nach Checkpoint 2.
- Dieses Skill darf Plan/Code nicht selbst bewerten; das ist die Aufgabe des
  Orchestrators (`tools/orchestrator.py`).
- `--yes` nur verwenden, wenn der Mensch beide Checkpoints ausdruecklich
  vorab freigegeben hat.
- Keine API-Key-Werte in Chat, Logs oder Commit-Messages ausgeben.
- Wenn `superhirn.py` mit einem Fehler abbricht: Ausgabe melden und stoppen —
  nicht ersatzweise selbst auditieren oder implementieren.

## Claude-Console-Modus

Nur aktiv, wenn `SUPERHIRN_ORCHESTRATOR_PROVIDER=claude_console` gesetzt ist.
"Ablauf" und "Guardrails" oben gelten unveraendert fuer den `deepseek`-Default
— in diesem Modus uebernimmt der Claude-Code-Agent zusaetzlich die
Orchestrator-Rolle fuer einzelne Antworten, per Datei-Handoff statt API-Call.
Details und Troubleshooting: `howto/CLAUDE_CONSOLE.md`.

1. Waehrend das CLI laeuft (z.B. im Hintergrund via Bash `run_in_background`),
   auf eine neue Datei `sessions/claude_console/<role>-<timestamp>.request.json`
   achten.
2. Inhalt lesen (`system_prompt`, `prompt`, `role`). Je nach `role`:
   - `plan` — den Auftrag in Researcher-Schritt(e) (`agent: "gemini"`) und/oder
     Coder-Schritt(e) (`agent: "deepseek"`) einteilen, Plan nach dem im
     `prompt` mitgelieferten JSON-Schema zusammenstellen.
   - `review` — den mitgelieferten Worker-Output gegen die Rubrik
     (Spec/Quality/Consistency) pruefen, Verdikt zurueckgeben.
   - `report` — Plan, Research, Code-Metadaten und Reviews zu einem knappen
     Markdown-Report zusammenfassen.
3. Antwort als `{"content": "<JSON-Text exakt nach Schema>"}` in die
   gleichnamige `...response.json` im selben Ordner schreiben.
4. Das ist pro Runde **eine** Orchestrator-Antwort — der Mensch sieht Plan
   (Checkpoint 1) und Diff (Checkpoint 2) weiterhin ausschliesslich ueber das
   CLI, nicht ueber diesen Skill-Schritt.
5. Die Guardrails oben gelten unveraendert auch hier: keine Projektdateien
   selbst editieren, kein Schreibpfad ausser dem CLI nach Checkpoint 2, keine
   API-Key-Werte ausgeben.
