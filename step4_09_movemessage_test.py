import json
import sys
import traceback

sys.path.insert(0, "/home/franz/agent-org-sandbox")

from tools.call_deepseek import call_deepseek
from tools.context import load_project_context

PROJECT_PATH = "/home/franz/golang/gogin"
OUT_DIR = "/home/franz/agent-org-sandbox/sessions/gogin-audit"

files = ["pkg/mailwork/movemessage_test.go"]
project_context = load_project_context(PROJECT_PATH, files)

prompt = (
    "StartWorker/StopWorker existieren nicht mehr (altes opt-in "
    "Worker-Feature entfernt -- JEDES Konto nutzt jetzt denselben "
    "RunOnWorker-Passthrough-Pfad, es gibt keine Unterscheidung zwischen "
    "'Worker-Konto' und 'Nicht-Worker-Konto' mehr).\n\n"
    "moveMessageCrossAccountTest(t, startSourceWorker, startTargetWorker) "
    "testet aktuell MoveMessage ueber zwei echte Konten in allen vier "
    "Kombinationen (welches der beiden Konten den Task-Channel-Pfad nimmt "
    "vs. den Passthrough-Pfad). Da es diese Unterscheidung nicht mehr "
    "gibt -- ALLE Konten nehmen jetzt immer den Passthrough-Pfad -- sind "
    "die drei separaten Testfunktionen (SourceWorkerEnabledTargetNot/"
    "TargetWorkerEnabledSourceNot/BothWorkerEnabled) jetzt redundant: sie "
    "wuerden alle exakt denselben Codepfad pruefen.\n\n"
    "AUFGABE: Vereinfache moveMessageCrossAccountTest(t) auf keine Parameter "
    "mehr (entferne startSourceWorker/startTargetWorker komplett, samt der "
    "'if startSourceWorker { StartWorker... }'/'if startTargetWorker "
    "{ StartWorker... }'-Bloecke inkl. ihrer StopWorker-Cleanups). Der Rest "
    "der Funktion (Setup beider Konten, MoveMessage-Aufruf, Assertions) "
    "bleibt unveraendert. Ersetze die drei Testfunktionen "
    "TestMoveMessage_CrossAccount_SourceWorkerEnabledTargetNot/"
    "TestMoveMessage_CrossAccount_TargetWorkerEnabledSourceNot/"
    "TestMoveMessage_CrossAccount_BothWorkerEnabled durch GENAU EINE "
    "Testfunktion TestMoveMessage_CrossAccount(t *testing.T) { "
    "moveMessageCrossAccountTest(t) }. Passe den Doc-Kommentar ueber "
    "moveMessageCrossAccountTest an, der aktuell erklaert, wie "
    "startSourceWorker/startTargetWorker entscheiden welcher Pfad genommen "
    "wird -- diese Erklaerung entfaellt, da es nur noch einen Pfad gibt; "
    "beschreibe stattdessen kurz, dass es zwei echte, unabhaengige Konten "
    "testet (nicht zwei Ordner auf einer Verbindung), was fuer "
    "MoveMessage's drei unabhaengige RunOnWorker-Aufrufe (je Konto, je "
    "Schritt) weiterhin eine sinnvolle, eigenstaendige Korrektheitspruefung "
    "ist. Fasse die beiden anderen Testfunktionen in der Datei "
    "(TestMoveMessage_ReturnsErrorWhenFetchEmpty, "
    "TestMoveMessage_MovesMessageSuccessfully) NICHT an."
)

try:
    result = call_deepseek(prompt, None, files, PROJECT_PATH, project_context=project_context, mock=False)
    out_path = f"{OUT_DIR}/step4-09-movemessage-test.json"
    with open(out_path, "w") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
    print(f"OK proposed_changes={len(result.get('proposed_changes', []))} saved to {out_path}")
    for c in result.get("proposed_changes", []):
        print(f"  - {c['file']} ({c['action']}) len={len(c.get('content') or '')}")
except Exception as e:
    print("EXCEPTION:", type(e).__name__, str(e))
    traceback.print_exc()
