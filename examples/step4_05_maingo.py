import json
import sys
import traceback

sys.path.insert(0, "/home/franz/agent-org-sandbox")

from tools.call_deepseek import call_deepseek
from tools.context import load_project_context

PROJECT_PATH = "/home/franz/golang/gogin"
OUT_DIR = "/home/franz/agent-org-sandbox/sessions/gogin-audit"

files = ["main.go"]
project_context = load_project_context(PROJECT_PATH, files)

prompt = (
    "pkg/mailwork hat ein altes opt-in Worker-Feature verloren: "
    "mailwork.IsWorkerEnabled, mailwork.SetTrackedFolder, mailwork.GetSnapshot "
    "und mailwork.StopAllWorkers EXISTIEREN NICHT MEHR. Ersetzt wurde das "
    "Feature durch einen immer aktiven IDLE-Listener pro Konto mit der neuen "
    "Funktion mailwork.StopAllIdleListeners() (kein Pendant zu "
    "IsWorkerEnabled/SetTrackedFolder/GetSnapshot noetig -- dafuer gibt es "
    "keinen Ersatz, die Funktionalitaet entfaellt ersatzlos).\n\n"
    "AUFGABE in main.go:\n"
    "1. Im /maillist-Handler (case 'maillist'): der Block "
    "'if mailwork.IsWorkerEnabled(box) && cursor == \"40\" && step == \"0\" "
    "{ if serr := mailwork.SetTrackedFolder(...); ... if snap, ok := "
    "mailwork.GetSnapshot(...); ok { ... snapshotServed = true } }' (ca. "
    "Zeilen 257-276, inkl. der snapshotServed-Variable und dem umgebenden "
    "'if !snapshotServed { mails, message, err = mailwork.GetMails(...) }') "
    "wird komplett entfernt. Der verbleibende Code soll in diesem Zweig "
    "(nach der bereits vorhandenen localMode-Pruefung weiter oben) einfach "
    "IMMER 'mails, message, err = mailwork.GetMails(foldername, box, "
    "sortOrder, cursor, step)' ausfuehren -- genau das, was heute im "
    "!snapshotServed-Fall schon passiert, nur ohne die jetzt sinnlose "
    "Verzweigung drumherum.\n"
    "2. Beim Graceful Shutdown: der Aufruf 'mailwork.StopAllWorkers()' "
    "(ca. Zeile 772) samt seines Kommentars wird durch "
    "'mailwork.StopAllIdleListeners()' ersetzt, mit passend angepasstem "
    "Kommentar (ein IDLE-Listener idlet auf der Verbindung und muss vor dem "
    "Schliessen der Connections gestoppt werden, gleiche Begruendung wie "
    "vorher, nur fuer den neuen Mechanismus). Reihenfolge relativ zu "
    "StopAllOutboxWorkers()/StopAllMailSync()/CloseAllConnections() bleibt "
    "unveraendert.\n"
    "Fasse SONST NICHTS in main.go an."
)

try:
    result = call_deepseek(prompt, None, files, PROJECT_PATH, project_context=project_context, mock=False)
    out_path = f"{OUT_DIR}/step4-05-maingo.json"
    with open(out_path, "w") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
    print(f"OK proposed_changes={len(result.get('proposed_changes', []))} saved to {out_path}")
    for c in result.get("proposed_changes", []):
        print(f"  - {c['file']} ({c['action']}) len={len(c.get('content') or '')}")
except Exception as e:
    print("EXCEPTION:", type(e).__name__, str(e))
    traceback.print_exc()
