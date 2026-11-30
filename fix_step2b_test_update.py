import json
import sys
import traceback

sys.path.insert(0, "/home/franz/agent-org-sandbox")

from tools.call_deepseek import call_deepseek
from tools.context import load_project_context

PROJECT_PATH = "/home/franz/golang/gogin"

# Important: localread.go and headers.go on disk are still the OLD
# (pre-unread-grace-period) versions at this point -- the fix hasn't been
# written yet. So this call must see the NEW versions as context, not what's
# currently on disk. We inject them manually into project_context below.
files = [
    "pkg/mailwork/localread_test.go",
    "pkg/mailwork/localread.go",
    "pkg/mailstore/headers.go",
]
project_context = load_project_context(PROJECT_PATH, files)

# Overwrite with the already-generated (not yet written) new versions so
# DeepSeek reasons against the code as it will actually be after this
# session's step-2 fix is applied, not the stale on-disk version.
with open("/tmp/gogin_verify_step2_pkg__mailwork__localread.go") as f:
    project_context["pkg/mailwork/localread.go"] = f.read()
with open("/tmp/gogin_verify_step2_pkg__mailstore__headers.go") as f:
    project_context["pkg/mailstore/headers.go"] = f.read()

prompt = (
    "pkg/mailwork/localread_test.go enthaelt TestLocalUnreadMailsAggregatesFolders, "
    "das noch das ALTE Verhalten erwartet: es markiert INBOX-UID-2 per "
    "inbox.SetFlags(2, []string{`\\Seen`}) als gelesen und erwartet danach "
    "LocalUnreadCount(box) == 2 (d.h. die gerade gelesene Mail soll sofort "
    "verschwinden). Das widerspricht der NEUEN, gewollten Funktion (siehe "
    "die mitgelieferten aktuellen Inhalte von localread.go und headers.go, "
    "die bereits die 60-Minuten-Gnadenfrist implementieren): eine gerade "
    "gelesene Mail bleibt fuer mailstore.UnreadGracePeriod (60 Minuten) im "
    "synthetischen Ungelesen-Ordner sichtbar (aber als gelesen gerendert, "
    "IsUnseen=false), und verschwindet erst danach oder bei echter Loeschung "
    "(Hidden=true) sofort.\n\n"
    "AUFGABE: Aktualisiere GENAU TestLocalUnreadMailsAggregatesFolders in "
    "pkg/mailwork/localread_test.go, sonst nichts an der Datei: Die gerade "
    "als \\Seen markierte INBOX-UID-2-Mail ist aktuell noch IN ihrer "
    "Gnadenfrist (SeenAt = gerade eben) -- LocalUnreadCount(box) muss also "
    "jetzt 3 sein, nicht 2 (INBOX-1 unseen, INBOX-2 gerade gelesen aber noch "
    "in Gnadenfrist, Archive unseen; Trash/Junk weiterhin ausgeschlossen). "
    "Passe die Assertions entsprechend an (count, page.Messages-Laenge, "
    "page.Total, page.Unseen muss weiterhin nur die ECHT unseen Mails zaehlen "
    "also 2, nicht 3 -- pruefe im Code von LocalUnreadMails/LocalMailPage wie "
    "Unseen dort berechnet wird, bevor du den erwarteten Wert festlegst). Die "
    "bestehende Schleife, die prueft 'if !mail.IsUnseen { t.Fatalf(...) }' fuer "
    "jede zurueckgegebene Mail ist jetzt FALSCH fuer die gerade gelesene "
    "Mail -- korrigiere diese Pruefung so, dass sie zur neuen Semantik passt "
    "(die gerade gelesene Mail erscheint mit IsUnseen=false in der Liste, "
    "das ist jetzt erwuenscht, kein Fehlerfall mehr). Ergaenze AUSSERDEM eine "
    "neue, eigene Testfunktion (z.B. "
    "TestLocalUnreadMailsExcludesMailReadLongAgo), die verifiziert: eine Mail "
    "deren SeenAt laenger als mailstore.UnreadGracePeriod zurueckliegt wird "
    "NICHT mehr im Ungelesen-Ordner gelistet (du musst dafuer direkt per "
    "store/FolderStore-API eine CachedMail mit einem alten SeenAt-Wert "
    "injizieren -- schau dir an, wie andere Tests in dieser Datei den Store "
    "direkt befuellen, z.B. per UpsertMails, und nutze dasselbe Muster). "
    "Veraendere KEINE andere bestehende Testfunktion in der Datei."
)

try:
    result = call_deepseek(prompt, None, files, PROJECT_PATH, project_context=project_context, mock=False)
    out_path = "/home/franz/agent-org-sandbox/sessions/gogin-audit/step2b-test-update.json"
    with open(out_path, "w") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
    print(f"OK proposed_changes={len(result.get('proposed_changes', []))} saved to {out_path}")
    for c in result.get("proposed_changes", []):
        print(f"  - {c['file']} ({c['action']}) len={len(c.get('content') or '')}")
except Exception as e:
    print("EXCEPTION:", type(e).__name__, str(e))
    traceback.print_exc()
