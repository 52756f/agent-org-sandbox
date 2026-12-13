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

Keine weiteren Pakete nötig für den Betrieb selbst — `call_huggingface.py`/`call_deepseek.py`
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
   export HF_TOKEN="..."
   export DEEPSEEK_API_KEY="..."
    export SUPERHIRN_ROOT="/pfad/zu/agent-org-sandbox"
    export SUPERHIRN_RESEARCHER_PROVIDER="huggingface"
    export HUGGINGFACE_MODEL="zai-org/GLM-5.3:featherless-ai"
    # Der Provider-Suffix ":featherless-ai" pinnt den Inference-Provider.
    # export HUGGINGFACE_MODEL_AUDIT="zai-org/GLM-5.3:featherless-ai"
    # export HUGGINGFACE_MODEL_NEW_PROJECT="zai-org/GLM-5.3:featherless-ai"
    # export HUGGINGFACE_MODEL_FALLBACK="zai-org/GLM-5.3:featherless-ai"
    export DEEPSEEK_ORCHESTRATOR_MODEL="deepseek-v4-pro"  # Top-Level: Plan/Review/Report
    export DEEPSEEK_CODER_MODEL="deepseek-flash"          # Coder
    # export DEEPSEEK_MODEL="..." # Legacy-Override, überschreibt nur den Coder
    # autonome Laufgrenzen (optional)
    # export SUPERHIRN_MAX_AGENT_CALLS="12"
    # export SUPERHIRN_MAX_ITERATIONS="20"
    # export SUPERHIRN_MAX_COST_USD="2.00"
    # export SUPERHIRN_MAX_RUNTIME_SECONDS="1800"
   ```
Der Hugging-Face-Token braucht die Berechtigung **Make calls to Inference
Providers**. Er wird unter https://huggingface.co/settings/tokens erstellt.

3. In `~/.bashrc` **vor** dem `case $- in ... return;; esac`-Block einfügen:
   ```bash
   [ -f ~/.superhirn_env ] && . ~/.superhirn_env
   ```

Testen, ob es greift (zeigt nur Variablennamen, keine Werte):
```bash
bash -c 'source ~/.bashrc; env | grep -oE "^(HF_TOKEN|DEEPSEEK_API_KEY|SUPERHIRN_ROOT|SUPERHIRN_RESEARCHER_PROVIDER|HUGGINGFACE_MODEL[A-Z_]*)="'
```

**Niemals** echte Key-Werte in Chat, Commit-Messages oder Issues einfügen — nur
Variablennamen nennen, wenn Hilfe gebraucht wird.

## 3b. Modell-Verfügbarkeit prüfen

Die Modellnamen in `config.py` sind Defaults, keine Garantie für jeden
API-Account. Vor dem ersten Lauf prüfen:

```bash
# Hugging Face: Token und Modellpfad prüfen, ohne den Token auszugeben
test -n "$HF_TOKEN" && echo "HF_TOKEN gesetzt"
printf '%s\n' "$HUGGINGFACE_MODEL"

# DeepSeek: exakte Modell-IDs anzeigen
curl -sS -H "Authorization: Bearer $DEEPSEEK_API_KEY" https://api.deepseek.com/models \
  | python3 -c 'import json,sys; d=json.load(sys.stdin); print("\n".join(m["id"] for m in d["data"]))'
```

`zai-org/GLM-5.3:featherless-ai` wird über den OpenAI-kompatiblen Hugging-Face-Router
angesprochen. Bei einem 401/403 fehlt die Inference-Providers-Berechtigung des
Tokens; bei einem 404 ist der Modellpfad oder Provider nicht verfügbar. Gemini
bleibt als expliziter Fallback über
`SUPERHIRN_RESEARCHER_PROVIDER="gemini"` und `GOOGLE_API_KEY` erhalten.

## 4. Claude Code (optional)

Der Orchestrator ist standardmäßig **nicht Claude**, sondern `deepseek-v4-pro`
im Python-CLI (`superhirn.py`). Claude Code ist in diesem Default-Fall nur
eine optionale Eingabemaske und darf nichts selbst planen oder reviewen —
sonst zahlt man wieder Claude-Tokens.

Ausnahme: der `claude_console`-Orchestrator-Provider kehrt das für Testläufe
bewusst um — siehe [`CLAUDE_CONSOLE.md`](CLAUDE_CONSOLE.md).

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
  `router.huggingface.co`, `api.deepseek.com` und GitHub (Clone).
- Die API-Keys brauchen Guthaben/Quota für die gewählten Modelle.

## Mitlesen mit --debug

```bash
python3 superhirn.py "..." --mode autonomous --debug
```

`--debug` schreibt die Worker-Rohausgaben redigiert auf `stderr` und zeigt im
CLI ungekürzte Research-/Coding-/MCP-Ergebnisse. `HitlPending`-Payloads werden
außerdem ins Session-Log aufgenommen.

## Event-Hook und Logreader

Alle Teilnehmer (Orchestrator, Hugging Face/Gemini-Fallback, DeepSeek, MCP-Client, Tool-Bridge)
schreiben strukturierte JSONL-Events:

```bash
python3 superhirn.py "..." --mode autonomous \
  --event-log /root/tmp/superhirn-events.jsonl
```

In einem zweiten Terminal live mitlesen:

```bash
python3 superhirn-log.py --event-log /root/tmp/superhirn-events.jsonl --follow
```

`--debug` setzt automatisch `/tmp/superhirn-events.jsonl`, falls kein eigener
`--event-log`-Pfad angegeben ist.

Vor jedem Lauf rotiert das Event-Log: `events.jsonl` wird zu `.1`, `.1` zu
`.2`, alles ab `.3` wird gelöscht. Mit `SUPERHIRN_EVENT_LOG_KEEP=3` lassen sich
drei Dateien behalten.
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
| `RuntimeError: HF_TOKEN is not set` trotz `.bashrc`-Eintrag | Export steht nach dem Interactive-Guard | Siehe Schritt 3 — Datei + `source` davor verschieben |
| `ModuleNotFoundError: No module named 'tools'` | Python läuft nicht im Repo-Root | `cd` ins Repo-Root oder `PYTHONPATH` setzen |
| `pip install` schlägt mit "externally managed environment" fehl | Debian/Ubuntu-Systempython | `--break-system-packages` oder ein venv benutzen (nur für Tests nötig) |
| DeepSeek/Hugging-Face-Call hängt oder schlägt nach 3 Versuchen fehl | Netzwerk/Rate-Limit | `tools/retry.py` versucht automatisch 3× mit Backoff; danach ist es ein echter Fehler, kein Pipeline-Bug |
| `worker error: DeepSeek response was truncated` | Output-Budget zu klein für vollständige Dateiinhalte | `call_deepseek` verdoppelt automatisch 64k→128k; wenn es dann noch scheitert, Step kleiner schneiden oder `DEEPSEEK_MAX_TOKENS_CEILING` erhöhen |
| Timeout bei großen Dateien | Volle Datei-Rückgabe braucht Minuten | `DEEPSEEK_TIMEOUT` (Default 300s) bzw. `HUGGINGFACE_TIMEOUT` (300s) erhöhen |
