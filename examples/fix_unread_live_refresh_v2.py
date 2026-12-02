import json
import sys
import traceback

sys.path.insert(0, "/home/franz/agent-org-sandbox")

from tools.call_deepseek import call_deepseek
from tools.context import load_project_context

PROJECT_PATH = "/home/franz/golang/gogin"
OUT_DIR = "/home/franz/agent-org-sandbox/sessions/gogin-audit"

files = ["html/dashboard/js/maillist.js"]
project_context = load_project_context(PROJECT_PATH, files)

with open("/tmp/fix_unread_maillist.js") as f:
    previous_attempt = f.read()

prompt = (
    "Du hast bereits eine neue Version von html/dashboard/js/maillist.js "
    "geliefert (siehe PREVIOUS_ATTEMPT unten), die CheckNewMail() um einen "
    "Zweig _refreshUnreadView(activeFolder) fuer die synthetische "
    "'Ungelesen'-Ansicht erweitert. Ein Review hat darin eine echte Luecke "
    "gefunden, die du jetzt beheben musst -- sonst nichts an der Datei "
    "aendern.\n\n"
    "BUG: _refreshUnreadView() holt per api.getLocalMails(...) IMMER NUR "
    "die ERSTE Seite (limit 40, cursor null). Hat der Nutzer die Liste "
    "aber schon per Scroll-Pagination weiter geladen (initScrollPagination "
    "haengt dann weitere .mail-item-Zeilen jenseits der ersten 40 an "
    "#id_ul_messagelist an, siehe ReadFolderMessages: 'if (reload || "
    "!scroller) { ul.innerHTML = ''; }' -- bei einem Scroller-Aufruf wird "
    "NICHT geleert), dann enthaelt 'existingRows' mehr Zeilen als die "
    "aktuell abgerufene erste Seite abdeckt. Der bestehende Reconcile-"
    "Schritt '(b) Drop rows the server no longer returns' iteriert aber "
    "ueber ALLE existingRows und entfernt jede, deren id nicht in "
    "serverRows (= nur die erste Seite) vorkommt -- das loescht faelschlich "
    "alle bereits gescrollten Zeilen jenseits der ersten 40, obwohl die "
    "serverseitig weiterhin gueltig sind.\n\n"
    "FIX: _refreshUnreadView() darf das Drop/Update-Reconcile (Schritte b "
    "und c) NUR auf die ersten messages.length (bzw. min(existingRows.length, "
    "messages.length), siehe unten) Zeilen der aktuellen Renderreihenfolge "
    "anwenden -- also nur den Teil, den diese Erste-Seite-Abfrage "
    "tatsaechlich autoritativ abdeckt. Konkret: nimm "
    "'existingRows.slice(0, messages.length)' als die Teilmenge, auf die "
    "Drop/Update angewendet wird; alle existingRows ab Index "
    "messages.length (bereits gescrollte, ueber die erste Seite "
    "hinausgehende Zeilen) bleiben unangetastet -- weder entfernt noch "
    "auf Lesestatus abgeglichen. Insert (Schritt a, neue Nachrichten oben "
    "einfuegen) bleibt unveraendert, das betrifft nur Positionen vor dem "
    "bestehenden Inhalt.\n\n"
    "AUSSERDEM: localMode/localCursor/allEmailsLoaded duerfen nur dann auf "
    "Basis dieser Erste-Seite-Antwort neu gesetzt werden, wenn der Nutzer "
    "NICHT schon weiter gescrollt hat -- sonst wuerde ein gerade erst "
    "geladener spaeterer Cursor wieder auf den Stand nach Seite 1 "
    "zurueckgesetzt und ein erneutes Scrollen wuerde Seite 2 doppelt laden. "
    "Pruefe dafuer VOR dem Reconcile, ob bereits mehr Zeilen gerendert "
    "sind als messages.length (= Nutzer hat schon weiter gescrollt) -- "
    "wenn ja, ueberspringe das Setzen von localMode/localCursor/"
    "allEmailsLoaded komplett in diesem Durchlauf (das bestehende Scroll-"
    "Pagination-Tracking bleibt dann unberuehrt); nur wenn noch nicht "
    "weiter gescrollt wurde (existingRows.length <= messages.length), wie "
    "bisher setzen.\n\n"
    "Liefere die VOLLSTAENDIGE, korrigierte Datei -- alles andere aus "
    "PREVIOUS_ATTEMPT bleibt exakt gleich, nur _refreshUnreadView() aendert "
    "sich.\n\n"
    "PREVIOUS_ATTEMPT:\n" + previous_attempt
)

try:
    result = call_deepseek(prompt, None, files, PROJECT_PATH, project_context=project_context, mock=False)
    out_path = f"{OUT_DIR}/fix-unread-live-refresh-v2.json"
    with open(out_path, "w") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
    print(f"OK proposed_changes={len(result.get('proposed_changes', []))} saved to {out_path}")
    for c in result.get("proposed_changes", []):
        print(f"  - {c['file']} ({c['action']}) len={len(c.get('content') or '')}")
except Exception as e:
    print("EXCEPTION:", type(e).__name__, str(e))
    traceback.print_exc()
