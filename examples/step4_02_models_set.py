import json
import sys
import traceback

sys.path.insert(0, "/home/franz/agent-org-sandbox")

from tools.call_deepseek import call_deepseek
from tools.context import load_project_context

PROJECT_PATH = "/home/franz/golang/gogin"
OUT_DIR = "/home/franz/agent-org-sandbox/sessions/gogin-audit"

files = ["pkg/models/models.go", "pkg/set/set.go"]
project_context = load_project_context(PROJECT_PATH, files)

prompt = (
    "Entferne das obsolete 'UseWorker'-Feld (string, '1'/'0'-Konvention) aus "
    "beiden Dateien -- es gehoert zu einem opt-in IMAP-Worker-Feature, das "
    "gerade vollstaendig entfernt und durch einen immer aktiven Mechanismus "
    "ersetzt wird (kein Opt-in mehr noetig). In pkg/models/models.go ist es "
    "ein Feld im ImapConnInfo-Struct. In pkg/set/set.go ist es ein Feld im "
    "entsprechenden Settings-DTO-Struct (gleiche '1'/'0'-Konvention wie "
    "DefaultAccount). Entferne das Feld jeweils vollstaendig samt JSON-Tag "
    "und Kommentar. Falls set.go das Feld irgendwo explizit liest/schreibt/"
    "validiert (z.B. beim Zusammenbauen oder Parsen der Kontoeinstellungen), "
    "entferne auch diese Stellen. Fasse sonst NICHTS an den Dateien an."
)

try:
    result = call_deepseek(prompt, None, files, PROJECT_PATH, project_context=project_context, mock=False)
    out_path = f"{OUT_DIR}/step4-02-models-set.json"
    with open(out_path, "w") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
    print(f"OK proposed_changes={len(result.get('proposed_changes', []))} saved to {out_path}")
    for c in result.get("proposed_changes", []):
        print(f"  - {c['file']} ({c['action']}) len={len(c.get('content') or '')}")
except Exception as e:
    print("EXCEPTION:", type(e).__name__, str(e))
    traceback.print_exc()
