import json
import sys
import traceback

sys.path.insert(0, "/home/franz/agent-org-sandbox")

from tools.call_deepseek import call_deepseek
from tools.context import load_project_context

PROJECT_PATH = "/home/franz/golang/gogin"
OUT_DIR = "/home/franz/agent-org-sandbox/sessions/gogin-audit"

files = ["pkg/mailwork/regression_test.go"]
project_context = load_project_context(PROJECT_PATH, files)

prompt = (
    "mailwork.IsWorkerEnabled existiert nicht mehr (altes opt-in "
    "Worker-Feature wurde entfernt -- JEDES Konto nutzt jetzt denselben "
    "RunOnWorker-Passthrough-Pfad, es gibt keine 'Worker-Konten' vs "
    "'Nicht-Worker-Konten'-Unterscheidung mehr). Entferne GENAU die "
    "Testfunktion TestIsWorkerEnabled_FalseAndNoWorkerForNonWorkerAccount "
    "(testet exakt diese jetzt nicht mehr existierende Unterscheidung) "
    "ersatzlos. Fasse SONST NICHTS an der Datei an."
)

try:
    result = call_deepseek(prompt, None, files, PROJECT_PATH, project_context=project_context, mock=False)
    out_path = f"{OUT_DIR}/step4-08-regression-test.json"
    with open(out_path, "w") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
    print(f"OK proposed_changes={len(result.get('proposed_changes', []))} saved to {out_path}")
    for c in result.get("proposed_changes", []):
        print(f"  - {c['file']} ({c['action']}) len={len(c.get('content') or '')}")
except Exception as e:
    print("EXCEPTION:", type(e).__name__, str(e))
    traceback.print_exc()
