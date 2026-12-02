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

prompt = (
    "Bug, live verifiziert (Backend liefert korrekte Daten ueber die API, "
    "das Frontend zeigt sie aber nicht, solange die Ansicht schon offen "
    "ist): CheckNewMail() -- die alle 100s aus index.js aufgerufene "
    "Funktion, die den gerade GEOEFFNETEN Ordner live aktualisiert -- "
    "bricht fuer den synthetischen 'Ungelesen'-Suchordner (config."
    "unreadFolderId) sofort ab:\n"
    "    // The synthetic unread view has no IMAP folder to poll.\n"
    "    if (activeFolder.id.startsWith(config.unreadFolderId + config.iddelim)) {\n"
    "        return;\n"
    "    }\n"
    "Die Sidebar-Badge-Zahl fuer diesen Ordner wird dagegen unabhaengig "
    "alle 30s ueber RefreshFolderStatuses/api.unreadCount aktualisiert -- "
    "deshalb zeigt die Badge korrekt '1', waehrend die bereits geoeffnete "
    "Liste darunter nichts anzeigt, bis man den Ordner manuell verlaesst "
    "und erneut oeffnet.\n\n"
    "AUFGABE: Ergaenze in CheckNewMail() einen eigenen Zweig fuer die "
    "Ungelesen-Ansicht, der STATT des sofortigen 'return' Folgendes tut:\n"
    "1. [boxname] aus activeFolder.id.split(config.iddelim) extrahieren "
    "(zweiter Teil, wie es der normale Pfad weiter unten auch tut).\n"
    "2. Die aktuelle Seite ueber api.getLocalMails(config.unreadFolderId, "
    "boxname, null, 40, 'true') abrufen (dieselbe Funktion und dieselben "
    "Default-Parameter, die ReadFolderMessages fuer diese Ansicht nutzt -- "
    "siehe dortigen Aufruf 'await api.getLocalMails(foldname, box, "
    "scroller ? localCursor : null, scroller ? 20 : 40, order)'). Bei "
    "!page || page.ready !== true: einfach zuruekkehren (kein Fehler, "
    "der lokale Cache ist z.B. noch kalt).\n"
    "3. Die aktuell im DOM gerenderten Zeilen in #id_ul_messagelist "
    "(.mail-item) anhand ihrer id (Format "
    "'<folder><iddelim><box><iddelim><message_id><iddelim><uid>', exakt "
    "wie ReadFolderMessages/_dropRowFromUnreadView sie fuer diese Ansicht "
    "vergeben: 'rowFolder = msg.folder || foldname') mit den vom Server "
    "gelieferten Nachrichten abgleichen (Abgleich ueber dieselbe "
    "zusammengesetzte id, nicht nur UID, da UIDs zwischen verschiedenen "
    "Ordnern desselben Kontos kollidieren koennen):\n"
    "   a) Nachrichten, die NEU im Server-Ergebnis sind (ihre id ist noch "
    "nicht im DOM vorhanden): als neue Zeile am Anfang der Liste einfuegen "
    "-- baue die Zeile GENAUSO wie ReadFolderMessages das fuer die "
    "Ungelesen-Ansicht tut (gleicher view.createMailItem-Aufruf, gleiche "
    "id-Zusammensetzung mit msg.folder || foldname als rowFolder, gleicher "
    "Click-Handler der bei isUnreadView nach _callbacks.onMailOpen "
    "_markRowReadInUnreadView(li, box, rowFolder) aufruft -- dupliziere "
    "diese Zeilen-Erzeugung nicht komplett neu, sondern extrahiere sie bei "
    "Bedarf in eine kleine gemeinsame Hilfsfunktion, die sowohl "
    "ReadFolderMessages als auch dieser neue Zweig nutzen, UM "
    "Code-Duplikation zu vermeiden -- aber nur wenn das sauber moeglich "
    "ist, ohne ReadFolderMessages' bestehendes Verhalten sonst zu "
    "veraendern).\n"
    "   b) Zeilen, die im DOM sind, aber NICHT MEHR im Server-Ergebnis "
    "vorkommen (echte Loeschung ODER abgelaufene 60-Minuten-Gnadenfrist): "
    "aus dem DOM entfernen.\n"
    "   c) Zeilen, die in beiden vorkommen, aber deren gelesen/ungelesen-"
    "Status sich geaendert hat (msg.isunseen weicht vom aktuellen "
    "'unread'-Klassenstatus der Zeile ab -- kann durch Lesen in einem "
    "ANDEREN Tab/Fenster oder durch den periodischen Flag-Sync passieren): "
    "'unread'-Klasse und Icon entsprechend aktualisieren.\n"
    "4. Status-Zaehler (#status_ungelesen, #status_nummessages ueber "
    "UpdateStatus oder die bestehenden Hilfsfunktionen) und die Bell-"
    "Anzeige (view.AddBell) passend zum neuen Zustand aktualisieren, "
    "Ordner-Cache dieser Ansicht invalidieren (invalidateFolderCache mit "
    "der zusammengesetzten '<unreadFolderId><iddelim><box>'-id, wie es "
    "_markRowReadInUnreadView bereits tut).\n"
    "5. Bei leerem Ergebnis (keine Nachrichten mehr) darf die Liste nicht "
    "einfach leer bleiben, ohne einen Hinweis zu zeigen -- orientiere dich "
    "am bestehenden 'Keine Nachrichten'-Verhalten in ReadFolderMessages.\n\n"
    "Veraendere NICHT das Verhalten fuer normale (nicht-synthetische) "
    "Ordner in CheckNewMail oder sonst etwas in der Datei ausserhalb dessen, "
    "was fuer diesen neuen Zweig noetig ist. Liefere die VOLLSTAENDIGE "
    "Datei."
)

try:
    result = call_deepseek(prompt, None, files, PROJECT_PATH, project_context=project_context, mock=False)
    out_path = f"{OUT_DIR}/fix-unread-live-refresh.json"
    with open(out_path, "w") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
    print(f"OK proposed_changes={len(result.get('proposed_changes', []))} saved to {out_path}")
    for c in result.get("proposed_changes", []):
        print(f"  - {c['file']} ({c['action']}) len={len(c.get('content') or '')}")
except Exception as e:
    print("EXCEPTION:", type(e).__name__, str(e))
    traceback.print_exc()
