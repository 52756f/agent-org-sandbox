import json
import sys
import traceback

sys.path.insert(0, "/home/franz/agent-org-sandbox")

from tools.pipeline import run_pipeline, HitlPending

PROJECT_PATH = "/home/franz/golang/gogin"
OUT_DIR = "/home/franz/agent-org-sandbox/sessions/gogin-audit"

prompt = (
    "Bug: Ein Kontextmenu in der Webmail-Oberflaeche schliesst sich nicht "
    "zuverlaessig, wenn ausserhalb davon geklickt wird. Es gibt ZWEI "
    "unabhaengige Kontextmenues im Code:\n"
    "(1) '#mailContextMenu' in maillist.js (init_mail_contextmenu) -- hat "
    "einen document-weiten capture-phase 'click'-Listener der prueft "
    "'!contextMenu.contains(e.target)'. Sieht auf den ersten Blick korrekt "
    "aus, trotzdem meldet der Nutzer das Problem.\n"
    "(2) '#contextMenu' (Ordnerbaum-Menue) in folders.js -- wird nur "
    "geschlossen ueber view.CloseContextMenu() (mod_view.js), aufgerufen "
    "aus index.js's _handleMailListContainerClick, welcher NUR auf Klicks "
    "innerhalb von '#mitte' reagiert -- also vermutlich NICHT bei einem "
    "Klick ausserhalb von '#mitte' (z.B. Sidebar, Toolbar).\n\n"
    "AUFGABE: Finde die tatsaechliche(n) Root Cause(s) in beiden Mechanismen "
    "(koennen auch unterschiedliche Bugs in beiden sein) und behebe sie so, "
    "dass JEDES der beiden Kontextmenues sich bei JEDEM Klick ausserhalb von "
    "sich selbst zuverlaessig schliesst -- unabhaengig davon, wo auf der "
    "Seite geklickt wird. Bevorzuge eine generische, document-weite Loesung "
    "statt einer auf einen bestimmten Container beschraenkten. Pruefe auch "
    "auf Interferenz zwischen den beiden Mechanismen (z.B. konkurrierende "
    "stopPropagation-Aufrufe, Registrierungsreihenfolge von capture-phase "
    "Listenern auf document)."
)
files = [
    "html/dashboard/js/maillist.js",
    "html/dashboard/js/folders.js",
    "html/dashboard/js/index.js",
    "html/dashboard/js/mod_view.js",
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
    out_path = f"{OUT_DIR}/step1-contextmenu.json"
    with open(out_path, "w") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
    n_f = len(result["research"]["output"].get("findings", []))
    n_c = len(result["code"]["output"].get("proposed_changes", []))
    print(f"OK findings={n_f} proposed_changes={n_c} saved to {out_path}")
    for c in result["code"]["output"].get("proposed_changes", []):
        print(f"  - {c['file']} ({c['action']}) len={len(c.get('content') or '')}")
except HitlPending as e:
    out_path = f"{OUT_DIR}/step1-contextmenu.hitl.json"
    with open(out_path, "w") as f:
        json.dump({"checkpoint": e.checkpoint, "payload": e.payload}, f, indent=2, ensure_ascii=False)
    print(f"HITL PENDING checkpoint={e.checkpoint} saved to {out_path}")
except Exception as e:
    print("EXCEPTION:", type(e).__name__, str(e))
    traceback.print_exc()
