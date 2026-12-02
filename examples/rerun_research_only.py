import json
import sys
from pathlib import Path

sys.path.insert(0, "/home/franz/agent-org-sandbox")

from tools.pipeline import run_research_step
from tools.context import load_project_context

PROJECT_PATH = "/home/franz/golang/gogin"
OUT_DIR = Path("/home/franz/agent-org-sandbox/sessions/gogin-audit")

STEPS = [
    {
        "name": "backend-realtime",
        "prompt": (
            "Gruendliches Code-Audit des Go-Backends eines IMAP/SMTP-Webmail-Clients "
            "(gogin/CatMail). Fokus: warum werden neue Mails spaet erkannt und nicht "
            "automatisch abgeholt (Polling vs. IMAP IDLE, Intervalle, das am 2026-11-27 "
            "bewusst pausierte 'Account Worker Queue'-Feature mit use-worker=0), warum "
            "reagiert gelesen/ungelesen nicht in Echtzeit (Flag-Sync zwischen IMAP, "
            "Cache und Server-Antwort), Race Conditions um die geteilte IMAP-Connection, "
            "tote Funktionen, unsichere Fehlerbehandlung (verschluckte Fehler, fehlende "
            "nil-Checks, Panics in Request-Pfaden), sowie konkrete Verbesserungsvorschlaege. "
            "Liefere jedes Finding mit Dateipfad, Zeilennummer (falls im Kontext sichtbar) "
            "und Schweregrad (kritisch/hoch/mittel/niedrig) in 'finding', Begruendung in "
            "'relevance'. NICHT als neuen Bug melden, was laut Git-Historie bereits in "
            "D-017 bis D-020 (vibe/DECISIONS.md) gefixt wurde -- das bewusste Pausieren "
            "von use-worker ist eine Produktentscheidung, keine Bug, aber bewerte, ob der "
            "aktuelle Polling-Fallback-Zustand selbst Probleme hat."
        ),
        "files": [
            "pkg/mailwork/worker.go",
            "pkg/mailwork/sync.go",
            "pkg/mailwork/cache.go",
            "pkg/mailwork/mailwork.go",
            "pkg/models/models.go",
            "pkg/set/set.go",
            "main.go",
        ],
    },
    {
        "name": "frontend-reactivity",
        "prompt": (
            "Gruendliches Code-Audit des Vanilla-ES6-JS-Frontends eines Webmail-Clients "
            "(gogin/CatMail), kein Framework, kein Build-Step. Fokus: gelesen/ungelesen "
            "soll in Echtzeit reagieren (pruefe insbesondere das Kontextmenue in "
            "maillist.js -- Verdacht: 'mark-read'/'mark-unread' aendern nur eine "
            "CSS-Klasse am DOM-Element, ohne API-Call, Cache-Invalidierung oder "
            "Zaehler-Update), Polling-Intervalle in index.js (CheckNewMail alle 100s, "
            "RefreshFolderStatuses alle 30s -- nur fuer den aktiven Ordner), "
            "State-Sync-Luecken zwischen UI und Server, tote Funktionen, unsichere "
            "DOM-Muster (innerHTML/XSS-Risiken), und was den Client 'fluessig wie "
            "Outlook' statt traege wirken lassen wuerde. Liefere jedes Finding mit "
            "Dateipfad, Zeilennummer, Schweregrad (kritisch/hoch/mittel/niedrig) in "
            "'finding', Begruendung in 'relevance'."
        ),
        "files": [
            "html/dashboard/js/maillist.js",
            "html/dashboard/js/index.js",
            "html/dashboard/js/mailreader.js",
            "html/dashboard/js/mailops.js",
            "html/dashboard/js/folders.js",
            "html/dashboard/js/api.js",
            "html/dashboard/js/mod_view.js",
        ],
    },
]

summary = []
for step in STEPS:
    print(f"=== research-only: {step['name']} ===", flush=True)
    project_context = load_project_context(PROJECT_PATH, step["files"])
    research = run_research_step(
        f"[audit] {step['prompt']}",
        step["files"],
        "audit",
        project_context=project_context,
        mock=False,
    )
    out_path = OUT_DIR / f"{step['name']}.research_only.json"
    out_path.write_text(json.dumps(research, indent=2, ensure_ascii=False))
    n = len(research["output"].get("findings", []))
    print(f"  -> findings={n} saved to {out_path}", flush=True)
    summary.append({"step": step["name"], "findings": n, "path": str(out_path)})

print("=== DONE ===")
print(json.dumps(summary, indent=2, ensure_ascii=False))
