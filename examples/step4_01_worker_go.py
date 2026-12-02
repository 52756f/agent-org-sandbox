import json
import sys
import traceback

sys.path.insert(0, "/home/franz/agent-org-sandbox")

from tools.call_deepseek import call_deepseek
from tools.context import load_project_context

PROJECT_PATH = "/home/franz/golang/gogin"
OUT_DIR = "/home/franz/agent-org-sandbox/sessions/gogin-audit"

files = ["pkg/mailwork/worker.go"]
project_context = load_project_context(PROJECT_PATH, files)

prompt = (
    "Refactor von pkg/mailwork/worker.go: das alte opt-in 'Account Worker "
    "Queue'-Feature (Checkbox/UseWorker-Flag) wird entfernt und durch einen "
    "schlanken, IMMER aktiven (kein Opt-in mehr) IMAP-IDLE-Mechanismus pro "
    "Konto ersetzt, der bei Server-Push sofort mailwork.SyncMailNow(box) "
    "aufruft (diese Funktion existiert bereits in sync.go und macht einen "
    "sofortigen lokalen Cache-Sync-Durchlauf), statt auf das bestehende "
    "3-Minuten-Polling-Intervall des unabhaengigen Sync-Workers zu warten.\n\n"
    "WICHTIG -- was BLEIBEN muss (wird vom unabhaengigen local-first-cache-"
    "System weiter gebraucht, NICHT Teil des alten Worker-Features):\n"
    "- RunOnWorker[T] bleibt als Funktion erhalten, aber radikal vereinfacht: "
    "da es nach diesem Umbau KEINEN Task-Channel-Worker mehr gibt, entfaellt "
    "der komplette 'if w := getWorker(box); w != nil {...}'-Zweig -- "
    "RunOnWorker besteht dann nur noch aus dem heutigen Passthrough-Pfad: "
    "passthroughLock(box) halten, FindMailBox(box) aufrufen, fn(cl) "
    "ausfuehren, nil-Client-Guard beibehalten.\n"
    "- passthroughLock/passthroughLocks bleiben unveraendert (werden "
    "weiterhin fuer die Serialisierung aller IMAP-Kommandos jedes Kontos "
    "gebraucht, jetzt fuer ALLE Konten, nicht nur Nicht-Worker-Konten).\n"
    "- FailedJob-Struct, RecordFailure(), DrainFailed(), globalFailed, "
    "globalFailedMu bleiben VOLLSTAENDIG erhalten -- sie gehoeren NICHT zum "
    "alten Worker-Feature, sondern werden aktiv vom separaten Outbox-System "
    "genutzt (pkg/mailwork/outbox.go ruft RecordFailure direkt auf; main.go "
    "hat einen eigenen /mailaction?action=queue_status Endpoint, der "
    "DrainFailed aufruft -- das bleibt ebenfalls unveraendert). Da es nach "
    "diesem Umbau keine Worker mehr gibt, die getWorker(box) != nil liefern "
    "koennten, vereinfachen sich RecordFailure/DrainFailed automatisch auf "
    "ihren reinen globalFailed-Pfad -- entferne den jetzt toten "
    "'w := getWorker(box); if w != nil {...}'-Zweig in beiden Funktionen, "
    "behalte aber Funktionssignatur und das globalFailed-Verhalten exakt "
    "bei (nichts an der aeusseren API aendern, main.go/outbox.go rufen diese "
    "Funktionen unveraendert weiter auf).\n\n"
    "WAS ENTFERNT wird (gehoert zum alten Worker-Feature): worker-Struct "
    "(inkl. snapshotMu/snapshot/tracked/capOnce/idleOK/failedMu/failed/"
    "started -- failedMu/failed werden nicht mehr gebraucht, da RecordFailure "
    "jetzt nur noch globalFailed nutzt), task/taskResult-Typen, "
    "taskQueueCapacity, run()/runTask(), GetSnapshot(), refreshSnapshot() "
    "(der ALTE In-Memory-Snapshot-Mechanismus, NICHT SyncMailNow), "
    "SetTrackedFolder(), refreshTrackedSnapshot(), PrepareWorker(), "
    "StartWorker(), StopWorker(), StopAllWorkers(), IsWorkerEnabled(), "
    "DispatchAsync(), DispatchMutation(), workers/workersMu.\n\n"
    "WAS NEU GEBAUT wird: ein schlanker Ersatz fuer den alten run()/"
    "waitIdleOrPoll()/breakIdle()/notifyPush()-Mechanismus, der NICHTS mehr "
    "mit Task-Channels/Snapshots zu tun hat, sondern pro Konto einfach: "
    "(1) ein gepuffertes pushCh chan struct{} (Kapazitaet 1) besitzt, das "
    "von aussen (ConnectIMAP's UnilateralDataHandler.Mailbox-Callback, wird "
    "in einem SEPARATEN Schritt in mailwork.go angepasst, hier nicht noetig) "
    "nicht-blockierend befuellt werden kann -- biete dafuer eine exportierte "
    "Funktion wie 'NotifyMailboxPush(box string)' an, die intern das "
    "richtige pushCh fuer box findet (oder anlegt) und non-blocking befuellt "
    "-- analog zum alten notifyPush, aber ohne dass ein ganzer Worker dafuer "
    "noetig ist; (2) pro Konto EINE Goroutine (gestartet von einer neuen "
    "Funktion z.B. StartIdleListener(box string) error, gestoppt von "
    "StopIdleListener(box string)/StopAllIdleListeners()), die in einer "
    "Schleife: ueber RunOnWorker(box, ...) (den jetzt vereinfachten "
    "Passthrough-Pfad) eine Folder (z.B. 'INBOX', als Parameter oder "
    "Konstante -- schau nach ob es dafuer schon eine Konvention/Konstante im "
    "restlichen Code gibt, sonst 'INBOX' hart hinterlegen) SELECTed und dann "
    "cl.Idle() aufruft, dabei auf Server-Push ODER das pushCh ODER ein Stop-"
    "Signal wartet; bei Push: IDLE abbrechen (wie das alte breakIdle(), darf "
    "wiederverwendet/angepasst werden), mailwork.SyncMailNow(box) aufrufen "
    "(ausserhalb des IDLE, NICHT innerhalb des RunOnWorker-Aufrufs der nur "
    "fuer SELECT+IDLE selbst gilt, da SyncMailNow selbst schon ueber "
    "RunOnWorker serialisiert), danach die Schleife neu starten; wenn der "
    "Server keine IDLE-Capability hat (cl.Caps().Has(imap.CapIdle) wie im "
    "alten Code), KEINE eigene Polling-Schleife hier aufbauen -- das normale "
    "3-Minuten-Sync-Intervall des unabhaengigen sync.go-Systems deckt das "
    "bereits ab, die Goroutine soll sich in diesem Fall einfach beenden "
    "(oder gar nicht erst starten -- Capability-Check vor dem ersten SELECT "
    "machen, einmalig, wie das alte capOnce/idleOK-Muster, darf "
    "wiederverwendet werden). Baue daher wenn sinnvoll auf vorhandenen "
    "Bauteilen auf (breakIdle-Logik, capOnce/idleOK-Muster), aber OHNE jede "
    "Kopplung an task-Channel/Snapshot/Dispatch.\n\n"
    "Behalte den bestehenden Go-Stil, Kommentar-Stil und Dokumentations-"
    "Konventionen der Datei bei (Doc-Kommentare ueber jeder exportierten "
    "Funktion erklaeren WARUM, nicht nur WAS)."
)

try:
    result = call_deepseek(prompt, None, files, PROJECT_PATH, project_context=project_context, mock=False)
    out_path = f"{OUT_DIR}/step4-01-worker-go.json"
    with open(out_path, "w") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
    print(f"OK proposed_changes={len(result.get('proposed_changes', []))} saved to {out_path}")
    for c in result.get("proposed_changes", []):
        print(f"  - {c['file']} ({c['action']}) len={len(c.get('content') or '')}")
except Exception as e:
    print("EXCEPTION:", type(e).__name__, str(e))
    traceback.print_exc()
