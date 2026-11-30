# Superhirn — Setup auf einem neuen Server

Kurzanleitung, um Superhirn (`superhirn.py`) auf einer frischen Maschine lauffähig zu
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
    export SUPERHIRN_ROOT="/pfad/zu/agent-org-sandbox"
    export GOOGLE_MODEL_AUDIT="gemini-4-carbon"         # Audit: tiefe Verifikation
    export GOOGLE_MODEL_NEW_PROJECT="gemini-4-neon"     # neues Projekt: Multi-File
    export GOOGLE_MODEL_FALLBACK="gemini-4-hydrogen"    # sonst: schnell/günstig
    export GOOGLE_THINKING_LEVEL="high"                 # low | medium | high | xhigh
    # export GOOGLE_MODEL="..."   # optionaler globaler Override für alle Task-Typen
    export DEEPSEEK_ORCHESTRATOR_MODEL="deepseek-v4-pro"  # Top-Level: Plan/Review/Report
    export DEEPSEEK_CODER_MODEL="deepseek-flash"          # Coder
    # export DEEPSEEK_MODEL="..." # Legacy-Override, überschreibt nur den Coder
    # autonome Laufgrenzen (optional)
    # export SUPERHIRN_MAX_AGENT_CALLS="12"
    # export SUPERHIRN_MAX_ITERATIONS="20"
    # export SUPERHIRN_MAX_COST_USD="2.00"
    # export SUPERHIRN_MAX_RUNTIME_SECONDS="1800"
   ```
3. In `~/.bashrc` **vor** dem `case $- in ... return;; esac`-Block einfügen:
   ```bash
   [ -f ~/.superhirn_env ] && . ~/.superhirn_env
   ```

Testen, ob es greift (zeigt nur Variablennamen, keine Werte):
```bash
bash -c 'source ~/.bashrc; env | grep -oE "^(GOOGLE_API_KEY|DEEPSEEK_API_KEY|SUPERHIRN_ROOT|GOOGLE_MODEL[A-Z_]*)="'
```

**Niemals** echte Key-Werte in Chat, Commit-Messages oder Issues einfügen — nur
Variablennamen nennen, wenn Hilfe gebraucht wird.

## 3b. Modell-Verfügbarkeit prüfen

Die Modellnamen in `config.py` sind Defaults, keine Garantie für jeden
API-Account. Vor dem ersten Lauf prüfen:

```bash
# Gemini: carbon/neon/hydrogen müssen in der Liste auftauchen
curl -sS "https://generativelanguage.googleapis.com/v1beta/models?key=$GOOGLE_API_KEY" \
  | python3 -c 'import json,sys; d=json.load(sys.stdin); print("\n".join(m["name"].split("/")[-1] for m in d["models"]))' \
  | grep -E 'gemini-4-(carbon|neon|hydrogen)|gemini-pro-latest'

# DeepSeek: exakte Modell-IDs anzeigen
curl -sS -H "Authorization: Bearer $DEEPSEEK_API_KEY" https://api.deepseek.com/models \
  | python3 -c 'import json,sys; d=json.load(sys.stdin); print("\n".join(m["id"] for m in d["data"]))'
```

Fehlt z. B. `gemini-4-carbon`, in `~/.superhirn_env` auf ein verfügbares Modell
setzen (z. B. `gemini-3.1-pro-preview` oder `gemini-pro-latest`). Bei der
offiziellen DeepSeek-API heißen die Modelle meist `deepseek-chat` /
`deepseek-reasoner`; dann `DEEPSEEK_ORCHESTRATOR_MODEL` und
`DEEPSEEK_CODER_MODEL` auf verfügbare IDs setzen.

## 4. Claude Code (optional)

Der Orchestrator ist **nicht mehr Claude**, sondern `deepseek-v4-pro` im
Python-CLI (`superhirn.py`). Claude Code ist nur noch eine optionale
Eingabemaske und darf nichts selbst planen oder reviewen — sonst zahlt man
wieder Claude-Tokens.

Wenn `/superhirn` trotzdem aus Claude Code heraus starten soll, die Skill
global verlinken:

```bash
mkdir -p ~/.claude/skills
ln -sfn "$SUPERHIRN_ROOT/.claude/skills/superhirn" ~/.claude/skills/superhirn
```

Danach `/superhirn <prompt>` aus dem Zielprojekt starten. Die Skill ruft nur
`$SUPERHIRN_ROOT/superhirn.py` auf; die HITL-Fragen beantwortet der Mensch im
Terminal.

## 5. Arbeitsverzeichnis beachten

Python-Aufrufe wie `python3 -c "from tools.pipeline import run_pipeline; ..."`
müssen im Repo-Root (`$SUPERHIRN_ROOT`) laufen (oder `PYTHONPATH` auf den
Repo-Pfad gesetzt sein) — `tools/` ist kein installiertes Package, sondern wird
nur gefunden, wenn der Repo-Root im `sys.path` steht.

## 6. Verifizieren (optional, aber empfohlen)

```bash
pip3 install --break-system-packages pytest   # oder: venv anlegen und dort installieren
python3 -m pytest -q
```

Sollte `119 passed` zeigen (Stand: autonome Runtime). Läuft komplett ohne
echte API-Keys — alle Tests arbeiten mit Mocks.

## 7. Erster echter Lauf

Ohne Keys / zum Ausprobieren der Pipeline-Logik:

```bash
python3 superhirn.py --mock --yes --path /tmp/testprojekt "Audit das Projekt"
```

Mit echten Keys direkt aus dem Repo-Root:

```bash
python3 superhirn.py "Audit das Projekt auf SQL-Injection" --path /srv/app --mode autonomous
python3 superhirn.py "Baue ein CLI-Tool" --task new_project --path /srv/new --mode autonomous
python3 superhirn.py "Bug: Mails erscheinen nicht" --path /srv/app --mode autonomous
```

`--mode autonomous` ist die neue Architektur: DeepSeek v4 Pro entscheidet pro
Runde selbst über Research, Coding, Plan, weitere Analyse, Abschluss oder
Abbruch. Vor jedem Coding muss der Mensch den Plan freigeben; vor jedem Write
die konkreten Diffs. `--mode pipeline` ist der alte feste Ablauf als Fallback.
`--mock` testet beide Modi ohne API-Calls.

## 8. Betrieb auf einem Server

- Kein Daemon, kein offener Port: Superhirn läuft als Python-CLI-Prozess.
  Benötigt werden nur **ausgehende** HTTPS-Verbindungen zu
  `generativelanguage.googleapis.com`, `api.deepseek.com` und GitHub (Clone).
- Die API-Keys brauchen Guthaben/Quota für die gewählten Modelle.
- `sessions/` enthält lokale JSON-Logs und ist gitignored; Verzeichnis muss
  beschreibbar sein.
- `.bashrc` darf keine weltlesbaren Klartext-Secrets enthalten:
  `chmod 600 ~/.bashrc` und Keys besser ausschließlich in `~/.superhirn_env`.
- Der Zielcode muss für den ausführenden Benutzer lesbar sein; geschrieben wird
  nur nach HITL Checkpoint 2 und nur innerhalb von `project_path`.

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
