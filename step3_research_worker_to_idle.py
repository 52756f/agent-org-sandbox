import json
import sys
import traceback

sys.path.insert(0, "/home/franz/agent-org-sandbox")

from tools.pipeline import run_research_step
from tools.context import load_project_context

PROJECT_PATH = "/home/franz/golang/gogin"
OUT_DIR = "/home/franz/agent-org-sandbox/sessions/gogin-audit"

prompt = (
    "Architektur-Umbauplan fuer einen Go/Gin Webmail-Client (gogin/CatMail). "
    "IST-ZUSTAND: Es existiert ein voll funktionsfaehiges, aber bewusst "
    "deaktiviertes ('use-worker' Flag, Checkbox in den Kontoeinstellungen) "
    "'Account Worker Queue'-Feature in pkg/mailwork/worker.go: ein "
    "Task-Channel-basierter Worker pro Konto mit IDLE-Loop, In-Memory-"
    "Mail-Snapshot-Cache (GetSnapshot/SetTrackedFolder/refreshSnapshot), "
    "optimistic-UI async-dispatchten Mutationen (DispatchAsync/"
    "DispatchMutation/RecordFailure/DrainFailed, 5 Mutationsaktionen in "
    "main.go), Start/Stop-Lifecycle (PrepareWorker/StartWorker/StopWorker/"
    "StopAllWorkers), IsWorkerEnabled. Daneben existiert UNABHAENGIG davon "
    "(seit 2026-11-27, NACH der Pause-Entscheidung des alten Features "
    "gebaut) ein 'local-first cache'-System: ein pro-Konto syncWorker "
    "(pkg/mailwork/sync.go) der alle 3 Minuten unabhaengig vom use-worker-"
    "Flag einen Sync-Pass macht (Header/Flags in pkg/mailstore/headers.go "
    "persistiert) und SyncMailNow(box) fuer einen sofortigen Zusatzlauf "
    "anbietet; sowohl der syncWorker als auch alle normalen IMAP-Aufrufe "
    "gehen bereits durch RunOnWorker (pkg/mailwork/worker.go), das fuer "
    "Konten OHNE aktivierten Worker einen simplen Per-Account-"
    "Passthrough-Mutex nutzt statt des Task-Channels.\n\n"
    "AUFTRAG (zwei Teile, gleicher Dateiumfang):\n"
    "TEIL A -- Entfernen: Das komplette alte 'Account Worker Queue'-Feature "
    "muss restlos entfernt werden -- Code in worker.go (Task-Channel, "
    "run()/runTask()/waitIdleOrPoll()/breakIdle()/notifyPush(), "
    "GetSnapshot/refreshSnapshot/SetTrackedFolder/refreshTrackedSnapshot, "
    "PrepareWorker/StartWorker/StopWorker/StopAllWorkers, IsWorkerEnabled, "
    "DispatchAsync/DispatchMutation/RecordFailure/DrainFailed), die "
    "entsprechenden main.go-Handler-Zweige (die 5 optimistic-dispatch "
    "Mutationspfade, die /maillist Snapshot-Serving-Verzweigung, der "
    "queue_status-Endpoint, der StopAllWorkers-Aufruf beim Shutdown), das "
    "UseWorker-Feld in pkg/models/models.go und pkg/set/set.go, die "
    "Checkbox in html/tpl/settings-konto.tmpl, sowie saemtliche JS-seitigen "
    "UseWorker-Verzweigungen und das 5-Sekunden-queue_status-Polling in "
    "index.js/settings.js/folders.js/maillist.js/api.js. RunOnWorker selbst "
    "MUSS bleiben (wird vom local-first cache weiter gebraucht), aber kann "
    "radikal vereinfacht werden, da es nach dem Entfernen nur noch den "
    "Passthrough-Mutex-Pfad braucht (kein getWorker-Branch mehr).\n"
    "TEIL B -- Neu bauen: Ein schlanker, immer aktiver (kein Opt-in, keine "
    "Checkbox) IMAP-IDLE-Listener pro Konto, der bei einem Server-Push "
    "sofort SyncMailNow(box) ausloest statt auf das 3-Minuten-Intervall zu "
    "warten. Muss ueber die bestehende RunOnWorker-Passthrough-Mutex-"
    "Serialisierung laufen (keine eigene Nebenlaeufigkeit auf derselben "
    "Connection parallel zu Foreground-Requests), Fallback auf das "
    "bestehende 3-Minuten-Polling fuer Server ohne IDLE-Capability "
    "(idleFallbackInterval existiert schon), sauberer Stop beim "
    "Account-Loeschen/CloseMailBox/Shutdown.\n\n"
    "LIEFERE: Eine vollstaendige Liste aller betroffenen Dateien mit "
    "jeweils einer kurzen Beschreibung WAS genau entfernt/geaendert/neu "
    "gebaut werden muss (Funktionsnamen, ungefaehre Zeilenbereiche wo im "
    "Kontext erkennbar), in sinnvoller Reihenfolge (was zuerst geaendert "
    "werden muss, damit nichts zwischendurch nicht mehr kompiliert), sowie "
    "eine Einschaetzung des Risikos pro Datei (z.B. 'main.go Shutdown-Pfad: "
    "hohes Risiko, Server startet sonst nicht' vs 'settings-konto.tmpl: "
    "niedriges Risiko, reines HTML'). Kein Code -- nur der Plan."
)
files = [
    "pkg/mailwork/worker.go",
    "pkg/mailwork/sync.go",
    "pkg/mailwork/mailwork.go",
    "pkg/models/models.go",
    "pkg/set/set.go",
    "main.go",
    "html/tpl/settings-konto.tmpl",
    "html/dashboard/js/settings.js",
    "html/dashboard/js/folders.js",
    "html/dashboard/js/index.js",
    "html/dashboard/js/maillist.js",
    "html/dashboard/js/api.js",
    "pkg/mailwork/worker_test.go",
    "pkg/mailwork/regression_test.go",
    "pkg/mailwork/outbox_test.go",
]

try:
    project_context = load_project_context(PROJECT_PATH, files)
    research = run_research_step(
        f"[audit] {prompt}", files, "audit", project_context=project_context, mock=False
    )
    out_path = f"{OUT_DIR}/step3-worker-to-idle-plan.json"
    with open(out_path, "w") as f:
        json.dump(research, f, indent=2, ensure_ascii=False)
    print(f"OK findings={len(research['output'].get('findings', []))} saved to {out_path}")
except Exception as e:
    print("EXCEPTION:", type(e).__name__, str(e))
    traceback.print_exc()
