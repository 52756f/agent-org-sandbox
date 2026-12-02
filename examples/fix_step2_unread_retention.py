import json
import sys
import traceback

sys.path.insert(0, "/home/franz/agent-org-sandbox")

from tools.pipeline import run_pipeline, HitlPending

PROJECT_PATH = "/home/franz/golang/gogin"
OUT_DIR = "/home/franz/agent-org-sandbox/sessions/gogin-audit"

prompt = (
    "Feature-Aenderung am synthetischen 'Ungelesen'-Suchordner (aggregiert "
    "unseen Mails ueber alle lokalen Ordner eines Kontos, backend-seitig in "
    "pkg/mailwork/localread.go::collectUnread via pkg/mailstore/headers.go:: "
    "FolderStore.Unseen(), die aktuell rein auf '!IsUnseen()' filtert -- kein "
    "Zeitstempel vorhanden). Aktuelles Verhalten: Sobald eine Mail als "
    "gelesen markiert wird, verschwindet sie SOFORT aus dem Ungelesen-Ordner "
    "(Backend beim naechsten Query, Frontend sogar optimistisch sofort per "
    "maillist.js::_dropRowFromUnreadView).\n\n"
    "GEWUENSCHTES Verhalten: Eine als gelesen markierte Mail soll noch 60 "
    "Minuten lang im Ungelesen-Ordner sichtbar bleiben (visuell als gelesen "
    "erkennbar, z.B. ohne Fett-Markierung/unread-Badge), danach automatisch "
    "verschwinden. Wird die Mail jedoch GELOESCHT (oder in einen anderen "
    "Ordner verschoben/in den Papierkorb verschoben), soll sie SOFORT aus "
    "dem Ungelesen-Ordner verschwinden -- keine Gnadenfrist bei Loeschung.\n\n"
    "Implementierungsvorschlag (nicht bindend, aber beachten): "
    "CachedMail (pkg/mailstore/headers.go) braucht ein neues Feld, z.B. "
    "'SeenAt time.Time' (omitempty in JSON), das gesetzt wird, sobald eine "
    "Mail von unseen zu seen uebergeht (muss an der richtigen Stelle beim "
    "Flag-Update passieren -- finde heraus wo im Code Flag-Aenderungen "
    "aktuell in den lokalen Store geschrieben werden, z.B. UpsertMails oder "
    "ein Flag-Sync-Pfad in sync.go, und ob das Lesen einer einzelnen Mail "
    "(GetSingleMail in mailwork.go) den lokalen Store ueberhaupt zeitnah "
    "aktualisiert oder nur der periodische Flag-Sync das irgendwann tut -- "
    "falls letzteres, ist das selbst ein Problem fuer diese Aufgabe und "
    "muss mitgeloest werden, z.B. durch ein direktes lokales Update beim "
    "Oeffnen einer Mail statt auf den naechsten periodischen Sync zu warten). "
    "collectUnread/Unseen() muss dann statt eines reinen '!Seen'-Filters "
    "einen '!Seen() ODER (Seen() UND SeenAt innerhalb der letzten 60 Minuten)' "
    "Filter verwenden -- UND weiterhin 'Hidden' (geloeschte Mails) sofort "
    "ausschliessen, das bleibt wie es ist. Das Frontend "
    "(maillist.js::_dropRowFromUnreadView bzw. der Klick-Handler der sie "
    "aufruft) darf die Zeile beim Oeffnen NICHT mehr sofort entfernen, "
    "sondern nur noch visuell als gelesen markieren (z.B. 'unread'-Klasse "
    "entfernen, Icon auf 'read' setzen) und erst bei echter Loeschung "
    "entfernen."
)
files = [
    "pkg/mailstore/headers.go",
    "pkg/mailwork/localread.go",
    "pkg/mailwork/mailwork.go",
    "pkg/mailwork/sync.go",
    "html/dashboard/js/maillist.js",
]

try:
    result = run_pipeline(
        user_prompt=prompt,
        task_type="audit",
        project_path=PROJECT_PATH,
        project_files=files,
        plan_approved=True,
        mock=False,
    )
    out_path = f"{OUT_DIR}/step2-unread-retention.json"
    with open(out_path, "w") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
    n_f = len(result["research"]["output"].get("findings", []))
    n_c = len(result["code"]["output"].get("proposed_changes", []))
    print(f"OK findings={n_f} proposed_changes={n_c} saved to {out_path}")
    for c in result["code"]["output"].get("proposed_changes", []):
        print(f"  - {c['file']} ({c['action']}) len={len(c.get('content') or '')}")
except HitlPending as e:
    out_path = f"{OUT_DIR}/step2-unread-retention.hitl.json"
    with open(out_path, "w") as f:
        json.dump({"checkpoint": e.checkpoint, "payload": e.payload}, f, indent=2, ensure_ascii=False)
    print(f"HITL PENDING checkpoint={e.checkpoint} saved to {out_path}")
except Exception as e:
    print("EXCEPTION:", type(e).__name__, str(e))
    traceback.print_exc()
