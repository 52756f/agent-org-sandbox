import json
import sys
import traceback

sys.path.insert(0, "/home/franz/agent-org-sandbox")

from tools.call_deepseek import call_deepseek
from tools.context import load_project_context

PROJECT_PATH = "/home/franz/golang/gogin"
files = ["main.go"]
project_context = load_project_context(PROJECT_PATH, files)

prompt = (
    "Fixe GENAU zwei Dinge in main.go, sonst nichts: (1) handleGetNumMessages "
    "(ca. Zeile 1105) prueft nach mailwork.FindMailBox(konto) nicht, ob der "
    "zurueckgegebene *imapclient.Client nil ist (FindMailBox kann (nil, nil) "
    "liefern, wenn das Konto bekannt aber aktuell nicht verbunden ist) -- das "
    "fuehrt zu einem nil-pointer-panic in GetNummessageInfo. Ergaenze einen "
    "nil-Check mit passender Fehlerantwort (analog zu den anderen Error-"
    "Branches in dieser Funktion). (2) Route den Aufruf wie die anderen "
    "mailwork-Aufrufe ueber das Worker-Gateway, falls main.go dafuer bereits "
    "ein Hilfsmittel aus pkg/mailwork importiert (pruefe den Code, erfinde "
    "nichts, was es nicht gibt -- wenn kein RunOnWorker-Wrapper fuer main.go "
    "existiert, lass Punkt 2 weg und mach NUR den nil-Check). Minimale, "
    "chirurgische Aenderung -- der Rest der Datei bleibt zeichengenau gleich."
)

try:
    research_findings = {"findings": [{
        "topic": "nil-Client Panic-Risiko",
        "finding": "handleGetNumMessages prueft cl nicht auf nil vor Verwendung",
        "source": "main.go:1110-1115",
        "relevance": "FindMailBox kann (nil, nil) zurueckgeben fuer bekannte, aber getrennte Konten",
    }], "summary": "siehe finding"}
    result = call_deepseek(prompt, research_findings, files, PROJECT_PATH, project_context=project_context, mock=False)
    print("OK, proposed_changes:", len(result.get("proposed_changes", [])))
    print(json.dumps(result, indent=2, ensure_ascii=False)[:3000])
except Exception as e:
    print("EXCEPTION:", type(e).__name__, str(e))
    traceback.print_exc()
