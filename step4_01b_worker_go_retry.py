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

# Feed the PREVIOUS attempt back in as context so DeepSeek fixes the real bug
# instead of starting over and possibly reintroducing something else.
with open("/tmp/step4_worker.go") as f:
    previous_attempt = f.read()

prompt = (
    "Du hast bereits eine neue Version von pkg/mailwork/worker.go geliefert "
    "(siehe PREVIOUS_ATTEMPT unten), die ein altes opt-in Worker-Queue-"
    "Feature durch einen immer aktiven IMAP-IDLE-Listener pro Konto ersetzt. "
    "Ein Code-Review hat darin einen ECHTEN, schwerwiegenden Bug gefunden, "
    "den du jetzt beheben musst -- sonst nichts an der Datei aendern.\n\n"
    "BUG: idleListener.idleOnce() fuehrt SELECT+IDLE innerhalb EINES "
    "einzigen RunOnWorker-Aufrufs aus und wartet darin per 'select' NUR auf "
    "'<-l.pushCh' oder '<-l.stop', ohne jedes Zeitlimit. Das bedeutet: der "
    "passthroughLock-Mutex fuer dieses Konto bleibt fuer die GESAMTE Dauer "
    "des IDLE gehalten -- das koennen IMAP-serverseitig viele Minuten sein, "
    "manche Server terminieren ein IDLE nie von sich aus. Waehrenddessen "
    "blockiert JEDER andere RunOnWorker-Aufruf fuer dieses Konto komplett: "
    "ein per HTTP geoeffnetes Mail, eine Loeschaktion, UND der unabhaengige "
    "periodische Sync-Worker aus sync.go (der ebenfalls RunOnWorker nutzt). "
    "Im Ergebnis waere die Oberflaeche WAEHREND des Idlens voellig "
    "eingefroren, bis entweder eine neue Mail eintrifft oder das Konto "
    "getrennt wird -- schlimmer als das bisherige reine Polling, das genaue "
    "Gegenteil des Ziels ('fluessig wie Outlook').\n\n"
    "FIX: idleOnce() braucht ein kurzes, hartes Zeitlimit fuer die IDLE-"
    "Phase -- z.B. per zusaetzlichem 'case <-time.After(X)'-Zweig im "
    "select (X z.B. 15 Sekunden als neue benannte Konstante, etwa "
    "'idleLockFairnessInterval', mit Kommentar WARUM: damit der Mutex "
    "periodisch freigegeben wird und wartende Vordergrund-Requests oder der "
    "Sync-Worker drankommen koennen, auch wenn keine neue Mail eintrifft). "
    "Bei Ablauf dieses Zeitlimits: IDLE abbrechen (breakIdle), "
    "RunOnWorker-Aufruf beenden (Mutex wird freigegeben), OHNE SyncMailNow "
    "aufzurufen (es gab ja keinen echten Push -- nur Lock-Fairness), danach "
    "die aeussere Schleife (run()) einfach erneut SELECT+IDLE machen lassen "
    "(neuer RunOnWorker-Aufruf, neue Chance fuer andere Goroutinen den Lock "
    "zu bekommen, bevor dieser Goroutine ihn wieder nimmt). Die bestehende "
    "pushed/stopped-Unterscheidung in idleOnce() muss um einen dritten Fall "
    "(Timeout, kein echter Push) erweitert werden, ohne die bestehende "
    "Logik fuer pushed/stopped zu veraendern.\n\n"
    "Liefere die VOLLSTAENDIGE, korrigierte Datei (nicht nur den Diff) -- "
    "alles andere aus PREVIOUS_ATTEMPT bleibt exakt gleich, nur idleOnce() "
    "(und ggf. eine neue Konstante) aendern sich.\n\n"
    "PREVIOUS_ATTEMPT:\n" + previous_attempt
)

try:
    result = call_deepseek(prompt, None, files, PROJECT_PATH, project_context=project_context, mock=False)
    out_path = f"{OUT_DIR}/step4-01b-worker-go-retry.json"
    with open(out_path, "w") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
    print(f"OK proposed_changes={len(result.get('proposed_changes', []))} saved to {out_path}")
    for c in result.get("proposed_changes", []):
        print(f"  - {c['file']} ({c['action']}) len={len(c.get('content') or '')}")
except Exception as e:
    print("EXCEPTION:", type(e).__name__, str(e))
    traceback.print_exc()
