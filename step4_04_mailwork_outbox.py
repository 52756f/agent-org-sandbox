import json
import sys
import traceback

sys.path.insert(0, "/home/franz/agent-org-sandbox")

from tools.call_deepseek import call_deepseek
from tools.context import load_project_context

PROJECT_PATH = "/home/franz/golang/gogin"
OUT_DIR = "/home/franz/agent-org-sandbox/sessions/gogin-audit"

files = ["pkg/mailwork/mailwork.go", "pkg/mailwork/outbox.go"]
project_context = load_project_context(PROJECT_PATH, files)

with open("/tmp/step4_worker_v2.go") as f:
    new_worker_go = f.read()

prompt = (
    "pkg/mailwork/worker.go wurde bereits umgebaut (siehe NEW_WORKER_GO "
    "unten als Referenz, NICHT Teil dieser Aufgabe): das alte opt-in "
    "'UseWorker'-Feature (Task-Channel-Worker, Snapshot-Cache, "
    "PrepareWorker/StartWorker/StopWorker/StopAllWorkers/IsWorkerEnabled/"
    "GetSnapshot/refreshSnapshot/SetTrackedFolder/refreshTrackedSnapshot/"
    "DispatchAsync/DispatchMutation) existiert nicht mehr. Stattdessen gibt "
    "es jetzt einen immer aktiven (kein Opt-in) IDLE-Listener pro Konto mit "
    "diesen Funktionen: StartIdleListener(box string) error, "
    "StopIdleListener(box string), StopAllIdleListeners(), "
    "NotifyMailboxPush(box string). pkg/models/models.go und pkg/set/set.go "
    "haben das 'UseWorker'-Feld bereits verloren (gehe davon aus, dass "
    "conn.UseWorker/models.ImapConnInfo.UseWorker NICHT MEHR EXISTIERT).\n\n"
    "AUFGABE in pkg/mailwork/mailwork.go:\n"
    "1. reconnectAccount(box string): die lokale Variable 'useWorker' (Zeile "
    "~569, gesetzt aus 'conn.UseWorker == \"1\"' Zeile ~574) entfaellt "
    "komplett. Der Block 'if useWorker { if err := StartWorker(box); ... }' "
    "(Zeile ~596-599) wird ersetzt durch einen unconditional Aufruf von "
    "StartIdleListener(box) mit demselben Fehlerbehandlungsmuster (log.Printf "
    "bei Fehler, kein Abbruch).\n"
    "2. ConnectIMAP(): der Kommentar und Code-Block 'Worker-enabled accounts "
    "need their worker's push channel...' (Zeile ~624-639) wird ersetzt: JEDE "
    "(nicht nur UseWorker==1) Verbindung bekommt jetzt "
    "'options.UnilateralDataHandler = &imapclient.UnilateralDataHandler{"
    "Mailbox: func(data *imapclient.UnilateralDataMailbox) { "
    "NotifyMailboxPush(conn.AccountName) }}' -- kein PrepareWorker/*worker "
    "mehr noetig, da NotifyMailboxPush selbst (ueber ensureIdleListener) "
    "dafuer sorgt dass ein Listener-Eintrag existiert, bevor der Listener "
    "gestartet wird. Passe den Doc-Kommentar entsprechend an (kein "
    "PrepareWorker-Vorlauf mehr noetig, NotifyMailboxPush ist sicher auch "
    "vor dem Start des Listeners aufzurufen). Der Block 'if conn.UseWorker "
    "== \"1\" { if err := StartWorker(conn.AccountName); ... }' (Zeile ~671-675) "
    "wird durch einen unconditional Aufruf von StartIdleListener(conn.AccountName) "
    "ersetzt, gleiches Fehlerbehandlungsmuster.\n"
    "3. CloseMailBox(box string): der Block 'if err := StopWorker(box); err "
    "!= nil { log.Printf(...) }' (Zeile ~741-744) wird ersetzt durch "
    "'StopIdleListener(box)' (keine Fehlerrueckgabe mehr noetig -- "
    "StopIdleListener gibt nichts zurueck). Kommentar entsprechend anpassen.\n"
    "Fasse SONST NICHTS in mailwork.go an.\n\n"
    "AUFGABE in pkg/mailwork/outbox.go:\n"
    "Der Aufruf 'refreshTrackedSnapshot(w.box)' (nach 'deleteLocalAfterJob' "
    "im Erfolgspfad eines Outbox-Jobs) rief bisher den jetzt entfernten "
    "In-Memory-Snapshot-Cache des alten Worker-Features auf. Diese Zeile "
    "ENTFAELLT ersatzlos -- der lokale Mailstore-Cache wird bereits direkt "
    "durch 'deleteLocalAfterJob' aktualisiert, es gibt keinen Snapshot mehr, "
    "der aufgefrischt werden muesste. Fasse SONST NICHTS in outbox.go an.\n\n"
    "NEW_WORKER_GO (Referenz, nicht aendern):\n" + new_worker_go
)

try:
    result = call_deepseek(prompt, None, files, PROJECT_PATH, project_context=project_context, mock=False)
    out_path = f"{OUT_DIR}/step4-04-mailwork-outbox.json"
    with open(out_path, "w") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
    print(f"OK proposed_changes={len(result.get('proposed_changes', []))} saved to {out_path}")
    for c in result.get("proposed_changes", []):
        print(f"  - {c['file']} ({c['action']}) len={len(c.get('content') or '')}")
except Exception as e:
    print("EXCEPTION:", type(e).__name__, str(e))
    traceback.print_exc()
