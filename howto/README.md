# Superhirn — Setup auf einem neuen Server

Kurzanleitung, um `/superhirn` auf einer frischen Maschine lauffähig zu
bekommen. Für die Architektur selbst siehe [`../AGENT_ARCH.md`](../AGENT_ARCH.md)
im Repo-Root — das hier ist nur der praktische Teil.

---

## 1. Repo klonen

```bash
git clone https://github.com/52756f/agent-org-sandbox.git
cd agent-org-sandbox
```

## 2. Python-Version prüfen

```bash
python3 --version   # muss >= 3.10 sein
```

Der Code nutzt `dict | None`-Syntax (PEP 604), die braucht mindestens Python 3.10.

Keine weiteren Pakete nötig für den Betrieb selbst — `call_gemini.py`/`call_deepseek.py`
laufen über stdlib `urllib`, keine SDK-Abhängigkeit. `requirements.txt` (nur `pytest`)
ist ausschließlich zum Testen relevant, nicht für echte `/superhirn`-Läufe.

## 3. API-Keys einrichten

**Nicht direkt in `~/.bashrc` eintragen.** Viele `.bashrc`-Dateien (Debian/Ubuntu-Default)
haben oben einen Guard, der bei nicht-interaktiven Shells sofort abbricht:

```bash
case $- in
    *i*) ;;
      *) return;;
esac
```

Steht ein `export` *nach* diesem Block, wird er von jedem nicht-interaktiven Shell
übersprungen — auch von jedem Tool-Call, den Claude Code macht. Darum:

1. Eigene Datei anlegen und absichern:
   ```bash
   touch ~/.superhirn_env
   chmod 600 ~/.superhirn_env
   ```
2. Keys dort eintragen (echte Werte, nicht die Platzhalter):
   ```bash
   export GOOGLE_API_KEY="..."
   export DEEPSEEK_API_KEY="..."
export GOOGLE_MODEL_AUDIT="gemini-4-carbon"         # Audit: tiefe Verifikation
export GOOGLE_MODEL_NEW_PROJECT="gemini-4-neon"     # neues Projekt: Multi-File
export GOOGLE_MODEL_FALLBACK="gemini-4-hydrogen"    # sonst: schnell/günstig
export GOOGLE_THINKING_LEVEL="high"                 # low | medium | high | xhigh
# export GOOGLE_MODEL="..."   # optionaler globaler Override für alle Task-Typen
   ```
3. In `~/.bashrc` **vor** dem `case $- in ... return;; esac`-Block einfügen:
   ```bash
   [ -f ~/.superhirn_env ] && . ~/.superhirn_env
   ```

Testen, ob es greift (zeigt nur Variablennamen, keine Werte):
```bash
bash -c 'source ~/.bashrc; env | grep -oE "^(GOOGLE_API_KEY|DEEPSEEK_API_KEY|GOOGLE_MODEL)="'
```

**Niemals** echte Key-Werte in Chat, Commit-Messages oder Issues einfügen — nur
Variablennamen nennen, wenn Hilfe gebraucht wird.

## 4. Claude Code installieren

Der Orchestrator in dieser Architektur ist kein eigener Prozess — es ist Claude
Code selbst, das `.claude/skills/superhirn/SKILL.md` aus diesem Repo liest.
Claude Code muss auf dem Server installiert und mit dem eigenen Account (Pro-Abo)
eingeloggt sein. Sobald Claude Code mit diesem Repo-Verzeichnis als
Arbeitsverzeichnis läuft, ist der `/superhirn`-Befehl automatisch verfügbar —
keine separate Installation des Skills nötig.

## 5. Arbeitsverzeichnis beachten

Python-Aufrufe wie `python3 -c "from tools.pipeline import run_pipeline; ..."`
müssen im Repo-Root laufen (oder `PYTHONPATH` auf den Repo-Pfad gesetzt sein) —
`tools/` ist kein installiertes Package, sondern wird nur gefunden, wenn der
Repo-Root im `sys.path` steht.

## 6. Verifizieren (optional, aber empfohlen)

```bash
pip3 install --break-system-packages pytest   # oder: venv anlegen und dort installieren
python3 -m pytest -q
```

Sollte `82 passed` zeigen (Stand: DeepSeek-Delegations-Fix). Läuft komplett ohne
echte API-Keys — alle Tests arbeiten mit Mocks.

## 7. Erster echter Lauf

Ohne Keys / zum Ausprobieren der Pipeline-Logik: `mock=True` (Standard in den
Beispielen in `tests/test_pipeline.py`).

Mit echten Keys: `/superhirn <Prompt>` in Claude Code eingeben, sobald man im
Repo-Verzeichnis ist. Siehe [`.claude/skills/superhirn/SKILL.md`](../.claude/skills/superhirn/SKILL.md)
für den genauen Ablauf (Plan → HITL Checkpoint 1 → Gemini → DeepSeek → HITL
Checkpoint 2 → Write).

---

## Troubleshooting

| Symptom | Ursache | Fix |
|---|---|---|
| `RuntimeError: GOOGLE_API_KEY is not set` trotz `.bashrc`-Eintrag | Export steht nach dem Interactive-Guard | Siehe Schritt 3 — Datei + `source` davor verschieben |
| `ModuleNotFoundError: No module named 'tools'` | Python läuft nicht im Repo-Root | `cd` ins Repo-Root oder `PYTHONPATH` setzen |
| `pip install` schlägt mit "externally managed environment" fehl | Debian/Ubuntu-Systempython | `--break-system-packages` oder ein venv benutzen (nur für Tests nötig) |
| DeepSeek/Gemini-Call hängt oder schlägt nach 3 Versuchen fehl | Netzwerk/Rate-Limit | `tools/retry.py` versucht automatisch 3× mit Backoff; danach ist es ein echter Fehler, kein Pipeline-Bug |
| `worker error: DeepSeek response was truncated` | Output-Budget zu klein für vollständige Dateiinhalte | `call_deepseek` verdoppelt automatisch 64k→128k; wenn es dann noch scheitert, Step kleiner schneiden oder `DEEPSEEK_MAX_TOKENS_CEILING` erhöhen |
| Timeout bei großen Dateien | Volle Datei-Rückgabe braucht Minuten | `DEEPSEEK_TIMEOUT` (Default 300s) bzw. `GEMINI_TIMEOUT` (180s) erhöhen |
