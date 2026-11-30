import json
import sys
import traceback

sys.path.insert(0, "/home/franz/agent-org-sandbox")

from tools.call_deepseek import call_deepseek
from tools.context import load_project_context

PROJECT_PATH = "/home/franz/golang/gogin"
OUT_DIR = "/home/franz/agent-org-sandbox/sessions/gogin-audit"

files = [
    "html/dashboard/js/folders.js",
    "html/dashboard/js/mailops.js",
    "html/dashboard/js/index.js",
]
project_context = load_project_context(PROJECT_PATH, files)

prompt = (
    "Das alte opt-in 'use-worker'-Kontofeature wird komplett entfernt "
    "(Backend hat es bereits verloren, kein Account-JSON hat das Feld "
    "mehr). Raeume die letzten JS-seitigen Reste auf:\n\n"
    "1. html/dashboard/js/folders.js: Entferne die exportierte Funktion "
    "isWorker(box) komplett (liest mboxReg.getProperty(box, 'use-worker')). "
    "Entferne in FillmboxRegistry (oder wo immer mboxReg.setProperty(...,"
    "'use-worker', ...) aufgerufen wird) genau diesen einen setProperty-"
    "Aufruf fuer 'use-worker' (Zeile mit "
    "\"mboxReg.setProperty(data[i]['account-name'], 'use-worker', "
    "data[i]['use-worker'] === \\\"1\\\")\" o.ae.) -- die anderen "
    "setProperty-Aufrufe (z.B. 'Standardkonto'/default-account) bleiben "
    "unveraendert. Passe betroffene Kommentare an, die noch 'use-worker' "
    "erwaehnen.\n"
    "2. html/dashboard/js/mailops.js: In drei Stellen gibt es die "
    "Bedingung '_isQueued(data) || isWorker(box) || ...' (einmal in einer "
    "Lösch-Funktion, zweimal aehnlich in move-to-trash/emptytrash-Pfaden) "
    "-- entferne jeweils NUR das 'isWorker(box) || '-Teilstueck aus der "
    "Bedingung (die Kommentare direkt darueber sagen bereits korrekt 'The "
    "backend queues this for every account' -- isWorker(box) war dort "
    "schon redundant). Der Import von folders.js (falls isWorker von dort "
    "importiert wird) verliert entsprechend diesen einen Namen, andere "
    "Importe aus folders.js bleiben.\n"
    "3. html/dashboard/js/index.js: Der Kommentar ueber _setupInterval "
    "(' ... (TASK-27, Account Worker Queue) the queue_status rollback "
    "check every 5s -- a no-op network-wise unless the active folder's "
    "account has \"use-worker\" enabled.') ist bereits SACHLICH VERALTET -- "
    "der eigentliche Code in maillist.js::CheckQueueStatus() pollt laengst "
    "fuer JEDEN Account (das steht auch schon so in deren eigenem "
    "Doc-Kommentar: 'Every account now uses the persistent outbox, so "
    "this poll is no longer gated on the use-worker setting'). Es gibt "
    "HIER KEINE Code-Aenderung zu machen -- nur den Kommentar korrigieren, "
    "damit er nicht mehr von 'use-worker'/'Account Worker Queue' redet, "
    "sondern einfach beschreibt, dass queue_status fuer jedes Konto alle "
    "5s gepollt wird, unabhaengig von irgendeinem Opt-in.\n\n"
    "Fasse SONST NICHTS an diesen drei Dateien an -- insbesondere nicht "
    "api.js-Importe/-Aufrufe, Kontextmenue-Code oder andere Funktionen."
)

try:
    result = call_deepseek(prompt, None, files, PROJECT_PATH, project_context=project_context, mock=False)
    out_path = f"{OUT_DIR}/step4-07-frontend-rest.json"
    with open(out_path, "w") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
    print(f"OK proposed_changes={len(result.get('proposed_changes', []))} saved to {out_path}")
    for c in result.get("proposed_changes", []):
        print(f"  - {c['file']} ({c['action']}) len={len(c.get('content') or '')}")
except Exception as e:
    print("EXCEPTION:", type(e).__name__, str(e))
    traceback.print_exc()
