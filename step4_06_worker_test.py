import json
import sys
import traceback

sys.path.insert(0, "/home/franz/agent-org-sandbox")

from tools.call_deepseek import call_deepseek
from tools.context import load_project_context

PROJECT_PATH = "/home/franz/golang/gogin"
OUT_DIR = "/home/franz/agent-org-sandbox/sessions/gogin-audit"

files = ["pkg/mailwork/worker_test.go"]
project_context = load_project_context(PROJECT_PATH, files)

with open("/tmp/step4_worker_v2.go") as f:
    new_worker_go = f.read()

prompt = (
    "pkg/mailwork/worker.go wurde komplett umgebaut (siehe NEW_WORKER_GO "
    "unten als autoritative Referenz fuer die neue API). Das alte Test-File "
    "pkg/mailwork/worker_test.go testet fast ausschliesslich das ALTE, jetzt "
    "entfernte Feature (Task-Channel-Worker, Snapshot-Cache, "
    "PrepareWorker/StartWorker/StopWorker/DispatchAsync/DispatchMutation/"
    "SetTrackedFolder/GetSnapshot/waitIdleOrPoll/worker-Struct) und muss "
    "ueberarbeitet werden. Gehe JEDE der 18 bestehenden Testfunktionen "
    "einzeln durch:\n\n"
    "BEHALTEN, nur minimal anpassen (Funktionsname/Kommentar falls noetig, "
    "Logik bleibt gleich -- diese testen Verhalten, das in der neuen Welt "
    "unveraendert gilt, nur dass JETZT ALLE Konten den Passthrough-Pfad "
    "nehmen, nicht nur 'Nicht-Worker'-Konten):\n"
    "- TestRunOnWorker_PassthroughForNonWorkerBox -> TestRunOnWorker_Passthrough\n"
    "- TestRunOnWorker_SerializesNonWorkerPassthrough -> TestRunOnWorker_SerializesPassthrough\n"
    "- TestRunOnWorker_PassthroughErrorsForUnknownBox (Name/Logik bleibt)\n"
    "- TestRunOnWorker_PassthroughHandlesDisconnectedKnownAccountWithoutPanicking (Name/Logik bleibt)\n"
    "- TestDrainFailed_ConsumesOnRead (Name/Logik bleibt)\n"
    "- TestDrainFailed_ReturnsNilForBoxWithNoWorker -> TestDrainFailed_ReturnsNilWhenNothingRecorded "
    "(kein 'Worker'-Konzept mehr, einfach: fuer eine Box ohne je aufgezeichnete "
    "Failures liefert DrainFailed nil)\n"
    "- TestQueueStatusResponse_NeverSerializesAsNull (Logik bleibt, aber der "
    "Kommentar der auf TestDrainFailed_ReturnsNilForBoxWithNoWorker verweist "
    "muss den neuen Namen TestDrainFailed_ReturnsNilWhenNothingRecorded nutzen)\n\n"
    "ANPASSEN (Konzept bleibt sinnvoll, aber der Mechanismus unter der Haube "
    "ist jetzt anders -- siehe NEW_WORKER_GO fuer die exakte neue API):\n"
    "- TestWorkerLifecycle_StartStopIsIdempotentAndLeavesNoGoroutine -> "
    "TestIdleListenerLifecycle_StartStopIsIdempotentAndLeavesNoGoroutine: "
    "testet jetzt StartIdleListener/StopIdleListener statt StartWorker/"
    "StopWorker (gleiche Idempotenz-Eigenschaft: zweimal Start startet nur "
    "eine Goroutine, Stop wartet bis sie beendet ist). WICHTIG: ein echter "
    "Idle-Listener fuer einen Test-Account ohne echten IMAP-Server mit "
    "IDLE-Capability wuerde sich sofort selbst beenden (siehe capOnce/idleOK "
    "in NEW_WORKER_GO) -- pruefe trotzdem, dass StartIdleListener() keinen "
    "Fehler zurueckgibt und zweimaliger Aufruf keine zweite Goroutine startet "
    "(z.B. ueber direkten Zugriff auf idleListeners-Map/started-Flag wie es "
    "die Tests in dieser Datei bereits fuer interne State-Pruefung tun).\n"
    "- TestGetAllFolders_RoutesThroughWorkerInsteadOfTouchingClientDirectly: "
    "nutzt aktuell StartWorker(box)/StopWorker(box) nur um ueberhaupt einen "
    "RunOnWorker-Pfad mit Serialisierung zu testen -- das ist jetzt ueberfluessig, "
    "da JEDER Account (auch ohne Listener) ueber passthroughLock serialisiert "
    "wird. Entferne die StartWorker/StopWorker-Aufrufe ersatzlos, der Rest der "
    "Testlogik (eine Goroutine haelt RunOnWorker besetzt, GetAllFolders soll "
    "darauf warten statt parallel durchzulaufen) bleibt unveraendert gueltig.\n"
    "- TestWaitIdleOrPoll_SkipsRedundantSelectWhenAlreadyOnTrackedFolder -> "
    "TestIdleOnce_SkipsRedundantSelectWhenAlreadyOnTrackedFolder: testet "
    "jetzt idleListener.idleOnce() statt worker.waitIdleOrPoll() -- das "
    "DebugWriter-Verdrahtungsmuster (syncBuffer-Helfer bleibt) und die "
    "Kernidee (SELECT-Kommandos zaehlen, bei schon-selectetem Folder keine "
    "erneute SELECT) bleiben, aber die Konstruktion des Test-Listeners "
    "(idleListener{box:..., pushCh:..., stop:..., done:...} statt "
    "worker{...}) und der Aufruf von idleOnce() statt waitIdleOrPoll(cl) "
    "muessen an die neue API angepasst werden. idleFolder ist jetzt "
    "hartkodiert 'INBOX' statt eines per SetTrackedFolder gesetzten Feldes "
    "-- verwende testweise 'INBOX' als Zielordner.\n\n"
    "ENTFERNEN (reine Task-Channel/Snapshot/Dispatch-Mechanik, kein Ersatz "
    "noetig):\n"
    "- TestWorkerFIFO_PreservesSubmissionOrderFromOneGoroutine\n"
    "- TestSetTrackedFolder_SeedsSnapshotOnFirstCall\n"
    "- TestSetTrackedFolder_NoOpWhenFolderUnchanged\n"
    "- TestWorker_IdleBreaksForTaskAndResumesAfterward\n"
    "- TestDispatchMutation_RefreshesSnapshotAfterSuccess\n"
    "- TestDispatchAsync_EnqueueDoesNotBlockWhileWorkerBusy\n\n"
    "NEU SCHREIBEN (wichtige Abdeckung fuer neuen Code, die sonst fehlen "
    "wuerde -- siehe NEW_WORKER_GO fuer die genaue Semantik):\n"
    "- Ersatz fuer TestWorker_IdleBreaksAndRefreshesOnServerPush: ein Test "
    "fuer idleListener, der verifiziert, dass ein Push ueber pushCh/"
    "NotifyMailboxPush idleOnce() dazu bringt, zurueckzukehren und (ueber "
    "den aufrufenden run()-Kontext oder direkt pruefbar) SyncMailNow fuer "
    "die Box ausloest -- falls SyncMailNow schwer isoliert zu testen ist "
    "(z.B. weil es einen echten lokalen Store braucht), reicht es zu "
    "verifizieren, dass idleOnce() nach einem Push zuegig zurueckkehrt "
    "(stop=false) statt auf das Timeout zu warten, und dass idleOnce() bei "
    "einem Stop-Signal zuegig mit stop=true zurueckkehrt.\n"
    "- Ein Test fuer DEN Bug, der im Review gefunden und gefixt wurde: "
    "idleLockFairnessInterval sorgt dafuer, dass idleOnce() den "
    "passthroughLock NICHT unbegrenzt haelt, wenn weder Push noch Stop "
    "eintreffen. Da der Produktionswert (15s) fuer einen Unit-Test zu lang "
    "ist, muss der Test diesen Wert temporaer verkleinern (wie es "
    "idleFallbackInterval im alten Code fuer genau diesen Zweck als 'var, "
    "nicht const' vorsah -- mache idleLockFairnessInterval in worker.go "
    "selbst zu einer 'var' statt 'const', falls das fuer einen sauberen "
    "Test noetig ist, aendere NUR DAS an worker.go und erklaere es im "
    "Testkommentar; wenn du worker.go NICHT aendern willst/kannst, schreibe "
    "stattdessen einen Test, der ueber eine sehr kurze eigene Instanz-"
    "Konfiguration das Verhalten auf Codeebene nachvollzieht, ohne die "
    "Produktionskonstante zu beruehren). Verifiziere: waehrend idleOnce() "
    "in einer Goroutine laeuft (kein Push, kein Stop), kann eine zweite "
    "Goroutine den passthroughLock fuer dieselbe Box nach spaetestens "
    "idleLockFairnessInterval (plus Toleranz) erfolgreich erwerben -- "
    "z.B. indem sie RunOnWorker(box, ...) aufruft und misst, dass es nicht "
    "laenger als etwa 2x idleLockFairnessInterval blockiert.\n\n"
    "Liefere die VOLLSTAENDIGE neue Datei. Behalte den bestehenden Test-"
    "Stil (newTestIMAPClient/withTestConnection/imapmemserver-Helfer etc.) "
    "bei -- erfinde keine neuen Test-Helfer, die es nicht schon in dieser "
    "Datei oder den anderen _test.go-Dateien im Paket gibt.\n\n"
    "NEW_WORKER_GO:\n" + new_worker_go
)

try:
    result = call_deepseek(prompt, None, files, PROJECT_PATH, project_context=project_context, mock=False)
    out_path = f"{OUT_DIR}/step4-06-worker-test.json"
    with open(out_path, "w") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
    print(f"OK proposed_changes={len(result.get('proposed_changes', []))} saved to {out_path}")
    for c in result.get("proposed_changes", []):
        print(f"  - {c['file']} ({c['action']}) len={len(c.get('content') or '')}")
except Exception as e:
    print("EXCEPTION:", type(e).__name__, str(e))
    traceback.print_exc()
