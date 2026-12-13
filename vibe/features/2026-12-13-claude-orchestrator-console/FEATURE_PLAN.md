# FEATURE_PLAN — Claude als Orchestrator-Provider (interaktiv, ohne API-Key)
> Folder: vibe/features/2026-12-13-claude-orchestrator-console/

## 1. Impact map

**Neue Dateien:**
- `tools/call_claude_console.py`
- `tools/call_orchestrator.py`
- `tests/test_call_claude_console.py`
- `tests/test_call_orchestrator.py`
- `howto/CLAUDE_CONSOLE.md`

**Geänderte Dateien:**
- `tools/orchestrator.py` — 3 Call-Stellen umgestellt
- `config.py` — Provider-Switch + Claude-Console-Konstanten
- `tools/usage.py` — neue Normalizer-Funktion
- `.claude/skills/superhirn/SKILL.md` — neuer Abschnitt für den
  `claude_console`-Modus (siehe Abschnitt 4a)

**Unverändert, aber als Regressionscheck mitgeprüft:**
- `tests/test_orchestrator.py`, `tests/test_call_deepseek.py`,
  `tests/test_call_researcher.py` (und alle übrigen 203 Tests)

## 2. Explizit außerhalb des Scopes — nicht anfassen

- `tools/call_deepseek.py`, `tools/call_gemini.py`, `tools/call_huggingface.py`,
  `tools/call_researcher.py` — Coder/Researcher-Pfad bleibt exakt wie er ist.
- `tools/plan_gates.py`, `tools/plan_contract.py`, `tools/apply_changes.py` —
  HITL-Checkpoints bleiben unangetastet.
- `tools/mcp_client.py`, `tools/mcp_policy.py`, `tools/mcp_tool_bridge.py`.
- `tools/pipeline.py`, `tools/agent_runtime.py` — rufen weiterhin
  `tools/orchestrator.py`-Funktionen wie bisher auf; deren Signatur ändert
  sich nicht (nur die interne Modellquelle).
- `tests/test_apply_changes.py` (dort steht noch der separate, bereits
  bekannte Ruff-Fund zum ungenutzten `Path`-Import — läuft außerhalb dieses
  Features).

## 3. DB migration plan

Keine — kein persistentes Datenmodell betroffen.

## 4. Backend changes (CLI-Runtime)

**`config.py`** — ergänzen, bestehende Variablen unverändert lassen:
```python
ORCHESTRATOR_PROVIDER = os.environ.get(
    "SUPERHIRN_ORCHESTRATOR_PROVIDER", "deepseek"
).strip().lower()

CLAUDE_CONSOLE_DIR = os.environ.get(
    "SUPERHIRN_CLAUDE_CONSOLE_DIR", "sessions/claude_console"
)
CLAUDE_CONSOLE_TIMEOUT_SECONDS = int(
    os.environ.get("SUPERHIRN_CLAUDE_CONSOLE_TIMEOUT_SECONDS", "1800")
)
CLAUDE_CONSOLE_POLL_SECONDS = float(
    os.environ.get("SUPERHIRN_CLAUDE_CONSOLE_POLL_SECONDS", "2")
)


def orchestrator_provider() -> str:
    return ORCHESTRATOR_PROVIDER
```
Pattern folgt 1:1 `researcher_provider()` — kein neuer Stil.

**`tools/call_claude_console.py`** — neues Modul:
- `call_claude_console_json(*, model: str, system_prompt: str, prompt: str, role: str, mock=False, mock_payload=None) -> dict`
- Schreibt `{CLAUDE_CONSOLE_DIR}/{role}-{timestamp}.request.json` mit
  `{"role": role, "system_prompt": ..., "prompt": ...}`.
- Pollt (Intervall `CLAUDE_CONSOLE_POLL_SECONDS`, Zeitlimit
  `CLAUDE_CONSOLE_TIMEOUT_SECONDS`) auf die gleichnamige `...response.json`.
- Response-Schema: `{"content": "<JSON-Text, vom Claude-Code-Agent geschrieben>"}`
  — `content` wird durch `tools/jsonutil.extract_json_object` geparst (exakt
  wie bei DeepSeek/Gemini/HF — kein neues Parsing-Format).
- Nach Erfolg: beide Dateien nach `{CLAUDE_CONSOLE_DIR}/archive/` verschieben.
- Nach Timeout: `TimeoutError` mit Pfad zur noch offenen Request-Datei in der
  Fehlermeldung (damit der Mensch sofort weiß, wo die Antwort fehlt).
- `mock=True` → kein Dateisystemzugriff, verhält sich wie
  `call_deepseek_json(mock=True)` (liefert `mock_payload` direkt zurück).
- Rückgabeform identisch zu `call_deepseek_json`: `{..., "usage": ..., "model": ...}`,
  `usage` kommt aus `tools/usage.normalize_claude_console_usage({})`.

**`tools/call_orchestrator.py`** — neues Dispatch-Modul (Vorbild
`tools/call_researcher.py`):
```python
def call_orchestrator_json(*, system_prompt: str, prompt: str, role: str,
                            mock: bool = False, mock_payload: dict | None = None) -> dict:
    provider = config.orchestrator_provider()
    if provider == "deepseek":
        return call_deepseek_json(
            model=config.DEEPSEEK_ORCHESTRATOR_MODEL,
            system_prompt=system_prompt, prompt=prompt,
            mock=mock, mock_payload=mock_payload,
        )
    if provider == "claude_console":
        return call_claude_console_json(
            model="claude-console", system_prompt=system_prompt, prompt=prompt,
            role=role, mock=mock, mock_payload=mock_payload,
        )
    raise ValueError(
        f"Unknown orchestrator provider {provider!r}; "
        "set SUPERHIRN_ORCHESTRATOR_PROVIDER to 'deepseek' or 'claude_console'"
    )
```

**`tools/orchestrator.py`** — in `create_plan`, `review_output`,
`synthesize_report`: Import von `call_deepseek_json` durch
`call_orchestrator_json` aus `tools.call_orchestrator` ersetzen, Aufruf um
`role="plan"` / `role="review"` / `role="report"` ergänzen. `mock=True`-Zweige
bleiben wie sie sind (nutzen weiterhin `config.DEEPSEEK_ORCHESTRATOR_MODEL`
nur als Anzeige-Label im Mock-Rückgabewert — das ist für die Default-Tests
irrelevant, siehe Abschnitt 9).

**`tools/usage.py`** — ergänzen:
```python
def normalize_claude_console_usage(raw: dict) -> dict:
    """Die Konsolenantwort liefert keine Token-Zahlen; Kostentracking ist in
    diesem Modus bewusst ein Platzhalter, nicht real."""
    return {
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "total_tokens": 0,
        "cost_tracking": "unavailable",
    }
```

## 4a. Skill changes — `.claude/skills/superhirn/SKILL.md`

Heute steht dort explizit: *"Dieses Skill ist nicht der Orchestrator ... darf
Plan/Code nicht selbst bewerten; das ist die Aufgabe des Orchestrators."* Das
gilt unverändert für den `deepseek`-Default (Abschnitt „Ablauf" 1-6 und
„Guardrails" bleiben wortgleich stehen).

Neuer Abschnitt **„Claude-Console-Modus"**, nur aktiv wenn
`SUPERHIRN_ORCHESTRATOR_PROVIDER=claude_console` gesetzt ist:

1. Der Claude-Code-Agent beobachtet `sessions/claude_console/` während das
   CLI läuft (z.B. über die Bash-`run_in_background`-Ausgabe oder weil der
   Mensch sagt "superhirn wartet").
2. Erscheint `<role>-<timestamp>.request.json`: Inhalt lesen
   (`system_prompt`, `prompt`, `role`).
3. Je nach `role`:
   - `plan` — den Auftrag in Researcher-Schritt(e) (`agent: "gemini"`) und/oder
     Coder-Schritt(e) (`agent: "deepseek"`) einteilen, Plan nach dem im Prompt
     mitgelieferten JSON-Schema zusammenstellen.
   - `review` — den mitgelieferten Worker-Output gegen die Rubrik
     (Spec/Quality/Consistency) prüfen, Verdikt zurückgeben.
   - `report` — Plan, Research, Code-Metadaten und Reviews zu einem knappen
     Markdown-Report zusammenfassen.
4. Antwort als `{"content": "<JSON-Text exakt nach Schema>"}` in die
   gleichnamige `...response.json` schreiben.
5. **Unverändert aus den bestehenden Guardrails:** keine Projektdateien
   selbst editieren, kein Schreibpfad außer dem CLI nach Checkpoint 2, keine
   API-Keys in Chat/Logs ausgeben.
6. Das ist pro Runde **eine** Orchestrator-Antwort — der Mensch sieht Plan
   (Checkpoint 1) und Diff (Checkpoint 2) weiterhin über das CLI, nicht über
   diesen Skill-Schritt.

## 5. Frontend changes

Keine — CLI-Tool ohne UI.

## 6. Conventions to follow (aus CODEBASE.md §10 / ARCHITECTURE.md)

- Module importieren `tools.*` nach Einfügen des Repo-Roots in `sys.path`
  (nur relevant für `superhirn.py`, hier nicht betroffen).
- Workers/Provider antworten ausschließlich mit JSON — `call_claude_console_json`
  hält sich daran (Response-Datei trägt JSON-Text im Feld `content`).
- Externe Calls sind mockbar und testen nie das Netz — hier: Dateisystem statt
  Netz, aber dasselbe Prinzip (Tests mocken `pathlib`/Zeit, nie echtes Warten).
- snake_case-Dateien/-Funktionen, PascalCase-Klassen, UPPER_SNAKE-Konstanten.
- Nicht erreichbare externe Abhängigkeiten werden als Event gemeldet statt
  still übersprungen (`tools/event_log.emit`) — `call_claude_console_json`
  emittiert `claude_console_request_written` und `claude_console_response_received`
  analog zu `deepseek_response`/`deepseek_orchestrator_response`.

## 7. Task breakdown (siehe FEATURE_TASKS.md für Details)

1. Data/Config-Layer: `config.py` Provider-Switch + Konstanten
2. `tools/usage.py` Normalizer
3. `tools/call_claude_console.py` (Kernmodul)
4. `tools/call_orchestrator.py` (Dispatch)
5. `tools/orchestrator.py` umstellen (3 Call-Stellen)
6. Tests: `test_call_claude_console.py`, `test_call_orchestrator.py`
7. Regressionscheck: volle Suite + Ruff
8. `howto/CLAUDE_CONSOLE.md` + `vibe/CODEBASE.md`-Update
9. `.claude/skills/superhirn/SKILL.md` um den Claude-Console-Abschnitt ergänzen

(Kein Frontend-Schritt — übersprungen.)

## 8. Rollback plan

- Jede Datei ist additiv oder lokal begrenzt veränderbar: `git checkout --
  tools/orchestrator.py config.py tools/usage.py` macht die Umstellung
  rückgängig; die drei neuen Dateien (`call_claude_console.py`,
  `call_orchestrator.py`, Tests) einfach löschen.
- Da der Default-Provider `deepseek` bleibt, ist das Feature im Ruhezustand
  (ohne `SUPERHIRN_ORCHESTRATOR_PROVIDER=claude_console`) wirkungslos — ein
  Rollback ist nur zur Code-Hygiene nötig, nie zur Schadensbegrenzung im
  Betrieb.

## 9. Testing strategy

- **Neue Unit-Tests** (gemockt, kein echtes Warten):
  - `call_claude_console_json` schreibt Request-Datei mit erwartetem Inhalt.
  - Response-Datei vorhanden → korrektes Parsing, Rückgabeform stimmt.
  - Response-Datei mit kaputtem JSON → `ValueError`.
  - Keine Response-Datei vor Timeout (Zeit gemockt, kein echtes `sleep`) →
    `TimeoutError`.
  - `call_orchestrator_json` routet korrekt zu `deepseek`/`claude_console`,
    unbekannter Provider → `ValueError`.
- **Regression:** komplette Suite (`.venv/bin/python3 -m pytest -q`) muss bei
  204/206 identisch grün bleiben + die neuen Tests on top. Insbesondere
  `tests/test_orchestrator.py` darf **nicht** angepasst werden müssen — das
  wäre ein Signal, dass der Default-Pfad doch berührt wurde.
- **Lint:** `~/.local/bin/ruff check .` auf allen 6 neuen/geänderten Dateien
  sauber.

## 10a. ARCHITECTURE.md sections to update

- „Backend architecture" — Satz ergänzen, dass der `claude_console`-
  Orchestrator-Pfad bewusst kein HTTP/JSON-API-Muster ist, sondern ein
  lokaler Datei-Handoff mit einem Menschen in der Schleife (siehe
  Spec-Review P1-001).
- „Error handling" — Satz ergänzen: Backoff/Retry (`tools/retry.py`) gilt
  für die HTTP-Provider (DeepSeek/Gemini/HF); der `claude_console`-Pfad hat
  stattdessen Timeout+TimeoutError statt Retry, weil kein Netzwerk beteiligt
  ist.

## 10. CODEBASE.md sections to update

- §4 Key files — `tools/call_claude_console.py`, `tools/call_orchestrator.py`
  ergänzen.
- §8 Services/modules — Eintrag für den neuen Dispatch/Console-Pfad.
- §9 Integration points — neue Zeile: Claude-Console-Handoff, explizit
  "kein API-Key, kein Netzwerk" vermerken, plus den Kostentracking-Hinweis
  aus FEATURE_SPEC.md §9.
- Changelog-Zeile mit heutigem Datum.
