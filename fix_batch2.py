import json
import sys
import traceback

sys.path.insert(0, "/home/franz/agent-org-sandbox")

from tools.call_deepseek import call_deepseek
from tools.context import load_project_context

PROJECT_PATH = "/home/franz/golang/gogin"
OUT_DIR = "/home/franz/agent-org-sandbox/sessions/gogin-audit"

TARGETS = {
    "foldertree-xss": {
        "files": ["pkg/foldertree/foldertree.go"],
        "prompt": (
            "Fixe GENAU einen Bug in pkg/foldertree/foldertree.go: in "
            "generateNodeHTML() wird node.Name (ein IMAP-Ordnername vom Server) "
            "ungeescaped per fmt.Fprintf/fmt.Sprintf in HTML eingefuegt -- das ist "
            "ein Stored-XSS-Risiko, falls ein Ordnername Markup enthaelt. Escape "
            "node.Name mit html.EscapeString vor der Einfuegung in die HTML-Strings "
            "(import \"html\" hinzufuegen, nicht \"html/template\" -- es wird reiner "
            "String-Output per strings.Builder erzeugt, kein html/template.Template). "
            "Minimale, chirurgische Aenderung -- der Rest der Datei bleibt "
            "zeichengenau gleich."
        ),
        "findings": [{
            "topic": "Stored XSS ueber IMAP-Ordnernamen",
            "finding": "node.Name wird ungeescaped in HTML eingefuegt",
            "source": "pkg/foldertree/foldertree.go:264-288 (generateNodeHTML)",
            "relevance": "Boesartig benannte IMAP-Ordner koennten Skriptcode ins Frontend-DOM einschleusen",
        }],
    },
    "set-path-traversal": {
        "files": ["pkg/set/set.go"],
        "prompt": (
            "Fixe GENAU ein Problem in pkg/set/set.go: DeleteKonto(kontoname), "
            "SaveSignature(signature) (nutzt signature.Sig4konto) und "
            "LoadSignature(konto) bauen Dateipfade per filepath.Join(\"konten\", "
            "<input>+\".json\") bzw. filepath.Join(\"konten\", \"signature\", "
            "\"sig-\"+<input>+\".json\") ohne Sanitisierung des Eingabewerts -- "
            "enthaelt der Wert eine '../'-Sequenz, kann das außerhalb von konten/ "
            "lesen/schreiben/loeschen (Path Traversal). Fixe das, indem du den "
            "jeweiligen Eingabewert vor der Pfadbildung mit filepath.Base() "
            "normalisierst (oder analog pruefst, dass er nach dem Join weiterhin "
            "unterhalb des erwarteten Basisverzeichnisses liegt) und bei einem "
            "leeren oder abweichenden Ergebnis einen Fehler zurueckgibst statt "
            "stillschweigend einen falschen Pfad zu verwenden. Minimale, "
            "chirurgische Aenderung an genau diesen drei Funktionen -- der Rest "
            "der Datei bleibt zeichengenau gleich."
        ),
        "findings": [{
            "topic": "Path Traversal in Datei-basierten Konto-/Signatur-Operationen",
            "finding": "Ungefilterte Parameter in filepath.Join",
            "source": "pkg/set/set.go: DeleteKonto, SaveSignature, LoadSignature",
            "relevance": "Eingaben mit '../' koennten Dateizugriffe ausserhalb von konten/ ermoeglichen",
        }],
    },
    "gmail-fatal": {
        "files": ["pkg/gmail/gmail.go"],
        "prompt": (
            "Fixe GENAU ein Problem in pkg/gmail/gmail.go: saveToken(path, token) "
            "nutzt log.Fatalf bei einem Dateifehler (os.OpenFile schlaegt fehl) -- "
            "das beendet den GESAMTEN Serverprozess bei einem simplen, transienten "
            "Dateifehler waehrend des OAuth-Callbacks, was gegen die Projektkonvention "
            "'kein Panic/Fatal in Request-Handling-Pfaden, Fehler immer explizit "
            "zurueckgeben' verstoesst. Aendere die Signatur von saveToken so, dass "
            "sie einen error zurueckgibt statt log.Fatalf aufzurufen, und passe den "
            "(oder die) Aufrufer dieser Funktion in derselben Datei entsprechend an "
            "(Fehler explizit loggen/zurueckgeben statt den Prozess zu beenden). "
            "Minimale, chirurgische Aenderung -- der Rest der Datei bleibt "
            "zeichengenau gleich. Fasse NICHT CreateLabelOption oder andere "
            "Funktionen an, die nicht Teil dieser Aufgabe sind."
        ),
        "findings": [{
            "topic": "log.Fatalf im Request-Pfad",
            "finding": "saveToken beendet den Prozess bei Dateifehler",
            "source": "pkg/gmail/gmail.go:163-170 (saveToken)",
            "relevance": "Ein einzelner Dateifehler waehrend des OAuth-Flows darf nicht den ganzen Mailserver toeten",
        }],
    },
    "snippets-deadcode": {
        "files": ["pkg/snippets/snippets.go"],
        "prompt": (
            "Entferne GENAU die ungenutzte Funktion ClearScreen (ca. Zeile 54-70) "
            "aus pkg/snippets/snippets.go -- sie wird nirgendwo im Projekt "
            "aufgerufen (bereits per grep bestaetigt). Entferne auch dadurch nicht "
            "mehr benoetigte Imports, falls ClearScreen der einzige Nutzer eines "
            "Imports war, sonst lass Imports unveraendert. Fasse sonst NICHTS in "
            "der Datei an, insbesondere nicht models.Keyvalue (Zeile ~392) -- das "
            "ist KEIN toter Code, sondern wird aktiv gesetzt und an anderer Stelle "
            "gelesen."
        ),
        "findings": [{
            "topic": "Toter Code",
            "finding": "ClearScreen ist unbenutzt",
            "source": "pkg/snippets/snippets.go:54-70",
            "relevance": "Reduziert Code-Ballast",
        }],
    },
    "kontakte-atomicwrite": {
        "files": ["pkg/kontakte/kontakte.go"],
        "prompt": (
            "Fixe GENAU zwei Dinge in pkg/kontakte/kontakte.go: (1) backupFile "
            "nutzt os.TempDir() mit einem FESTEN Dateinamen ('contacts.db.backup' "
            "o.ae.) -- das ist in Multi-User-Umgebungen anfaellig fuer Race "
            "Conditions/Symlink-Angriffe. Verschiebe das Backup stattdessen in "
            "dasselbe Verzeichnis wie die echte contacts.db-Datei (z.B. "
            "<dateipfad>.backup), nicht in os.TempDir(). (2) writeContacts "
            "schreibt die Kontakte-Datei direkt (os.Create + Write), nicht atomar "
            "-- ein Absturz waehrend des Schreibens kann die Datei beschaedigen. "
            "Aendere das auf write-to-temp-then-rename: in dasselbe Zielverzeichnis "
            "in eine temporaere Datei schreiben, fsync falls bereits ein Pattern "
            "dafuer existiert, dann per os.Rename atomar ueber die Zieldatei "
            "verschieben. Minimale, chirurgische Aenderung an genau diesen zwei "
            "Funktionen -- der Rest der Datei bleibt zeichengenau gleich."
        ),
        "findings": [{
            "topic": "Unsichere Backup-Datei & nicht-atomares Schreiben",
            "finding": "os.TempDir() mit festem Namen, kein atomares Schreiben",
            "source": "pkg/kontakte/kontakte.go: backupFile, writeContacts",
            "relevance": "Race-Condition/Symlink-Risiko und Datenverlust bei Absturz waehrend des Schreibens",
        }],
    },
    "main-deadcode-logger": {
        "files": ["main.go"],
        "prompt": (
            "Entferne GENAU die Middleware LoggerMiddleware aus main.go (Definition "
            "und die Registrierung router.Use(LoggerMiddleware)) -- sie reicht "
            "Requests trotz ihres Namens nur durch (c.Next()) und loggt nichts, ist "
            "also ein funktionsloser No-Op. Entferne beides, sonst NICHTS an der "
            "Datei aendern (main.go wurde bereits fuer einen anderen Fix leicht "
            "veraendert -- arbeite mit dem aktuellen Dateiinhalt wie im Kontext "
            "gegeben, nicht mit einer angenommenen alten Version)."
        ),
        "findings": [{
            "topic": "Toter Code (No-Op Middleware)",
            "finding": "LoggerMiddleware loggt nichts",
            "source": "main.go (LoggerMiddleware)",
            "relevance": "Irrefuehrender Name, keine Funktion",
        }],
    },
    "models-deadcode": {
        "files": ["pkg/models/models.go"],
        "prompt": (
            "Entferne GENAU den ungenutzten Struct-Typ Emailsend aus "
            "pkg/models/models.go (ca. Zeile 10) -- per grep bestaetigt: wird "
            "nirgendwo im Projekt referenziert (ersetzt durch FormData). Fasse "
            "sonst NICHTS an der Datei an, insbesondere NICHT das Feld/die "
            "Variable Keyvalue (ca. Zeile 195-199) -- das ist aktiv genutzt, kein "
            "toter Code."
        ),
        "findings": [{
            "topic": "Toter Code",
            "finding": "Emailsend-Struct unbenutzt",
            "source": "pkg/models/models.go:10",
            "relevance": "Reduziert Code-Ballast",
        }],
    },
    "frontend-fetch-and-cache": {
        "files": [
            "html/dashboard/js/mailops.js",
            "html/dashboard/js/mod_smtp.js",
            "html/dashboard/js/api.js",
        ],
        "prompt": (
            "Fixe GENAU zwei Dinge, sonst nichts:\n"
            "(1) html/dashboard/js/mailops.js: DragMoveEmail() ruft nach "
            "erfolgreichem Verschieben KEIN invalidateFolderCache() fuer den "
            "Zielordner auf (die Funktion wird von maillist.js exportiert -- "
            "pruefe den bestehenden Import/Export-Mechanismus in mailops.js, "
            "erfinde keinen neuen). Ergaenze den Aufruf fuer sowohl Quell- als "
            "auch Zielordner nach dem erfolgreichen Verschieben.\n"
            "(2) html/dashboard/js/mailops.js (DragMoveEmail, 'await fetch(...)') "
            "und html/dashboard/js/mod_smtp.js (sendmail-Aufruf, 'await fetch(...)') "
            "rufen direkt fetch() auf statt ueber das zentrale 'api'-Objekt in "
            "api.js -- das verletzt die Projektkonvention 'API-Aufrufe immer "
            "ueber api.js'. Ergaenze in api.js jeweils eine passende Funktion nach "
            "dem bestehenden Muster der anderen api.js-Funktionen (gleicher Stil: "
            "X-Sender-Header, Fehlerbehandlung) und rufe diese stattdessen aus "
            "mailops.js bzw. mod_smtp.js auf. Erfinde keine Business-Logik, die es "
            "vorher nicht gab -- die neuen api.js-Funktionen sollen nur exakt das "
            "tun, was die bisherigen Inline-fetch-Aufrufe taten (gleiche URL, "
            "Methode, Parameter, Header, Response-Handling). Minimale, "
            "chirurgische Aenderungen -- der Rest jeder Datei bleibt zeichengenau "
            "gleich."
        ),
        "findings": [
            {
                "topic": "Fehlende Cache-Invalidierung beim Drag&Drop-Verschieben",
                "finding": "DragMoveEmail invalidiert den Zielordner-Cache nicht",
                "source": "html/dashboard/js/mailops.js (DragMoveEmail)",
                "relevance": "Bereits besuchte Zielordner zeigen die verschobene Mail erst nach Cache-Ablauf",
            },
            {
                "topic": "Architekturverstoss: direkter fetch() statt api.js",
                "finding": "mailops.js und mod_smtp.js rufen fetch() direkt auf",
                "source": "html/dashboard/js/mailops.js:311, html/dashboard/js/mod_smtp.js:109",
                "relevance": "Verletzt die dokumentierte Konvention 'API-Aufrufe immer ueber das zentrale api-Objekt'",
            },
        ],
    },
    "maillist-keyboard-nav": {
        "files": ["html/dashboard/js/maillist.js"],
        "prompt": (
            "Fixe GENAU ein Problem in html/dashboard/js/maillist.js: in "
            "HandleKeyboardEvents (oder der entsprechenden Funktion, die Tastatur-"
            "events fuer die Mailliste behandelt) sind die Faelle fuer die Pfeil-"
            "tasten hoch/runter leere Stubs ohne Funktion. Implementiere, dass "
            "Pfeil-runter das naechste .mail-item in der aktuell gerenderten "
            "Mailliste (#id_ul_messagelist) selektiert (gleiche .active-Klasse-"
            "Logik wie beim normalen Klick-Handler in dieser Datei verwenden, "
            "nicht neu erfinden) und Pfeil-hoch das vorherige; am Anfang/Ende der "
            "Liste nicht ueber die Grenze hinaus springen. Wenn in dieser Datei "
            "bereits eine Funktion existiert, die ein Mail-Item oeffnet/als aktiv "
            "markiert (z.B. der Klick-Handler in _insertNewMails oder "
            "ReadFolderMessages), rufe dieselbe Logik wieder auf statt sie zu "
            "duplizieren -- am einfachsten durch Ausloesen eines Klick-Events auf "
            "das Ziel-Element (element.click()) oder durch Aufruf der bestehenden "
            "Callback-Funktion, je nachdem was im Code bereits vorhanden ist. "
            "Minimale, chirurgische Aenderung -- der Rest der Datei bleibt "
            "zeichengenau gleich. Diese Datei wurde bereits fuer einen anderen Fix "
            "veraendert -- arbeite mit dem aktuellen Dateiinhalt wie im Kontext "
            "gegeben."
        ),
        "findings": [{
            "topic": "Unvollstaendige Tastaturnavigation",
            "finding": "arrowup/arrowdown sind leere Stubs",
            "source": "html/dashboard/js/maillist.js (HandleKeyboardEvents)",
            "relevance": "Traegt zum unfertigen statt fluessigen Outlook-artigen Bedienerlebnis bei",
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
    out_path = f"{OUT_DIR}/fix-{name}.json"
    with open(out_path, "w") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
    print(f"OK name={name} proposed_changes={len(result.get('proposed_changes', []))} saved to {out_path}")
    for c in result.get("proposed_changes", []):
        print(f"  - {c['file']} ({c['action']}) len={len(c.get('content') or '')}")
except Exception as e:
    print("EXCEPTION:", name, type(e).__name__, str(e))
    traceback.print_exc()
