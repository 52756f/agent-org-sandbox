import json
import sys
from pathlib import Path

sys.path.insert(0, "/home/franz/agent-org-sandbox")

from tools.pipeline import run_pipeline, HitlPending

PROJECT_PATH = "/home/franz/golang/gogin"
OUT_DIR = Path("/home/franz/agent-org-sandbox/sessions/gogin-audit")
OUT_DIR.mkdir(parents=True, exist_ok=True)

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
    {
        "name": "structure-deadcode-security",
        "prompt": (
            "Gruendliches Code-Audit der restlichen Go-Pakete eines Webmail-Clients "
            "(gogin/CatMail): Struktur, toter Code, unsichere Muster, Verbesserungen. "
            "Fokus: tote Funktionen/Dateien, Secrets-Handling (.env, cert/, OAuth-Token-"
            "Speicherung, Passwort-Verschluesselung), Path-Traversal-Risiken bei IMAP-"
            "Ordnernamen (NFC-Normalisierung, QueryUnescape), Code-Duplikate, fehlende "
            "Eingabevalidierung an HTTP-Handlern, und Strukturverbesserungen (z.B. die "
            "in vibe/TASKS.md bereits vermerkte P1-11: Aufteilung von mailwork.go in "
            "mehrere Dateien -- hier nur bewerten/bestaetigen, nicht neu erfinden). "
            "Liefere jedes Finding mit Dateipfad, Zeilennummer, Schweregrad "
            "(kritisch/hoch/mittel/niedrig) in 'finding', Begruendung in 'relevance'."
        ),
        "files": [
            "pkg/mailstore/folders.go",
            "pkg/mailstore/headers.go",
            "pkg/mailstore/outbox.go",
            "pkg/mailstore/store.go",
            "pkg/kontakte/kontakte.go",
            "pkg/gmail/gmail.go",
            "pkg/foldertree/foldertree.go",
            "pkg/snippets/snippets.go",
            "main.go",
            "pkg/set/set.go",
        ],
    },
]

results_summary = []

for step in STEPS:
    print(f"=== Running step: {step['name']} ===", flush=True)
    try:
        result = run_pipeline(
            user_prompt=step["prompt"],
            task_type="audit",
            project_path=PROJECT_PATH,
            project_files=step["files"],
            plan_approved=True,
            mock=False,
        )
        out_path = OUT_DIR / f"{step['name']}.json"
        out_path.write_text(json.dumps(result, indent=2, ensure_ascii=False))
        n_findings = len(result["research"]["output"].get("findings", []))
        n_changes = len(result["code"]["output"].get("proposed_changes", []))
        print(f"  -> findings={n_findings} proposed_changes={n_changes} saved to {out_path}", flush=True)
        results_summary.append({"step": step["name"], "status": "ok", "findings": n_findings, "changes": n_changes, "path": str(out_path)})
    except HitlPending as e:
        out_path = OUT_DIR / f"{step['name']}.hitl.json"
        out_path.write_text(json.dumps({"checkpoint": e.checkpoint, "payload": e.payload}, indent=2, ensure_ascii=False))
        print(f"  -> HITL PENDING checkpoint={e.checkpoint} saved to {out_path}", flush=True)
        results_summary.append({"step": step["name"], "status": "hitl_pending", "checkpoint": e.checkpoint, "path": str(out_path)})
    except Exception as e:
        print(f"  -> ERROR: {type(e).__name__}: {e}", flush=True)
        results_summary.append({"step": step["name"], "status": "error", "error": f"{type(e).__name__}: {e}"})

summary_path = OUT_DIR / "run_summary.json"
summary_path.write_text(json.dumps(results_summary, indent=2, ensure_ascii=False))
print("=== DONE ===")
print(json.dumps(results_summary, indent=2, ensure_ascii=False))
