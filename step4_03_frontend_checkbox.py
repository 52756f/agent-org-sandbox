import json
import sys
import traceback

sys.path.insert(0, "/home/franz/agent-org-sandbox")

from tools.call_deepseek import call_deepseek
from tools.context import load_project_context

PROJECT_PATH = "/home/franz/golang/gogin"
OUT_DIR = "/home/franz/agent-org-sandbox/sessions/gogin-audit"

files = ["html/tpl/settings-konto.tmpl", "html/dashboard/js/settings.js"]
project_context = load_project_context(PROJECT_PATH, files)

prompt = (
    "Entferne die 'use-worker'-Checkbox (Label etwa 'Hintergrund-Worker "
    "verwenden' o.ae.) aus html/tpl/settings-konto.tmpl -- das zugehoerige "
    "Opt-in-Feature wird gerade komplett entfernt und durch einen immer "
    "aktiven Mechanismus ersetzt, es braucht keine Checkbox mehr. Entferne "
    "in html/dashboard/js/settings.js saemtliche Logik, die diese Checkbox "
    "liest, in Formulardaten packt, beim Speichern validiert oder beim Laden "
    "der Kontoeinstellungen vorbelegt (jede Stelle, die 'use-worker' oder "
    "UseWorker referenziert). Fasse sonst NICHTS an diesen Dateien an -- "
    "andere Checkboxen/Einstellungen (z.B. DefaultAccount) bleiben "
    "unveraendert."
)

try:
    result = call_deepseek(prompt, None, files, PROJECT_PATH, project_context=project_context, mock=False)
    out_path = f"{OUT_DIR}/step4-03-frontend-checkbox.json"
    with open(out_path, "w") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
    print(f"OK proposed_changes={len(result.get('proposed_changes', []))} saved to {out_path}")
    for c in result.get("proposed_changes", []):
        print(f"  - {c['file']} ({c['action']}) len={len(c.get('content') or '')}")
except Exception as e:
    print("EXCEPTION:", type(e).__name__, str(e))
    traceback.print_exc()
