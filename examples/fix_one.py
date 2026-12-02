import json
import sys
import traceback

sys.path.insert(0, "/home/franz/agent-org-sandbox")

from tools.call_deepseek import call_deepseek
from tools.context import load_project_context

PROJECT_PATH = "/home/franz/golang/gogin"

TARGETS = {
    "mailgo-nilcheck": {
        "files": ["main.go"],
        "prompt": (
            "Fixe GENAU zwei Dinge in main.go, sonst nichts: (1) handleGetNumMessages "
            "(ca. Zeile 1105) prueft nach mailwork.FindMailBox(konto) nicht, ob der "
            "zurueckgegebene *imapclient.Client nil ist (FindMailBox kann (nil, nil) "
            "liefern, wenn das Konto bekannt aber aktuell nicht verbunden ist) -- das "
            "fuehrt zu einem nil-pointer-panic in GetNummessageInfo. Ergaenze einen "
            "nil-Check mit passender Fehlerantwort (analog zu den anderen Error-"
            "Branches in dieser Funktion). (2) Route den Aufruf wie die anderen "
            "mailwork-Aufrufe ueber das Worker-Gateway, falls main.go dafuer bereits "
            "ein Hilfsmittel aus pkg/mailwork importiert (pruefe den Code, erfinde "
            "nichts, was es nicht gibt -- wenn kein RunOnWorker-Wrapper fuer main.go "
            "existiert, lass Punkt 2 weg und mach NUR den nil-Check). Minimale, "
            "chirurgische Aenderung -- der Rest der Datei bleibt zeichengenau gleich."
        ),
        "findings": [{
            "topic": "nil-Client Panic-Risiko",
            "finding": "handleGetNumMessages prueft cl nicht auf nil vor Verwendung",
            "source": "main.go:1110-1115",
            "relevance": "FindMailBox kann (nil, nil) zurueckgeben fuer bekannte, aber getrennte Konten",
        }],
    },
    "maillist-markread": {
        "files": ["html/dashboard/js/maillist.js"],
        "prompt": (
            "Fixe GENAU einen Bug in html/dashboard/js/maillist.js, sonst nichts: "
            "In init_mail_contextmenu()'s Kontextmenue-Handler (switch-case "
            "'mark-read'/'mark-unread', aktuell nur ein CSS-Klassentausch am Icon) "
            "wird keine Server-Persistenz ausgeloest. Rufe stattdessen denselben "
            "Mechanismus auf, den normales Oeffnen einer Mail fuer 'gelesen' nutzt "
            "bzw. erganze einen passenden API-Aufruf ueber das zentrale 'api'-Objekt "
            "(siehe api.js-Import oben in der Datei) fuer das Setzen/Entfernen des "
            "IMAP \\Seen-Flags, aktualisiere danach die 'unread'-CSS-Klasse am "
            "<li>-Element (nicht nur das Icon), die Status-Zaehler "
            "(#status_ungelesen, UpdateStatus-Funktion existiert bereits in dieser "
            "Datei) und invalidiere den Ordner-Cache (invalidateFolderCache, "
            "existiert bereits in dieser Datei) fuer den betroffenen Ordner. "
            "Erfinde keine neue API-Funktion, die es in api.js nicht gibt -- wenn "
            "keine passende Funktion existiert, nutze die naheliegendste bestehende "
            "(z.B. die gleiche, die mailops.js fuer move/delete nutzt) oder "
            "kommentiere klar, welche neue api.js-Funktion noetig waere, ohne sie zu "
            "erfinden. Minimale, chirurgische Aenderung -- der Rest der Datei bleibt "
            "zeichengenau gleich."
        ),
        "findings": [{
            "topic": "Kontextmenue mark-read/mark-unread ohne Persistenz",
            "finding": "mark-read/mark-unread aendern nur eine CSS-Klasse, kein API-Call",
            "source": "html/dashboard/js/maillist.js (init_mail_contextmenu, switch-case mark-read/mark-unread)",
            "relevance": "Server-Zustand, Ordner-Cache und Zaehler weichen nach der Aktion vom UI ab",
        }],
    },
}

name = sys.argv[1]
target = TARGETS[name]
project_context = load_project_context(PROJECT_PATH, target["files"])
research_findings = {"findings": target["findings"], "summary": "siehe findings"}

try:
    result = call_deepseek(
        target["prompt"], research_findings, target["files"], PROJECT_PATH,
        project_context=project_context, mock=False,
    )
    out_path = f"/home/franz/agent-org-sandbox/sessions/gogin-audit/fix-{name}.json"
    with open(out_path, "w") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
    print(f"OK name={name} proposed_changes={len(result.get('proposed_changes', []))} saved to {out_path}")
except Exception as e:
    print("EXCEPTION:", type(e).__name__, str(e))
    traceback.print_exc()
