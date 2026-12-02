import json
import sys
from pathlib import Path

sys.path.insert(0, "/home/franz/agent-org-sandbox")

from tools.pipeline import run_research_step
from tools.context import load_project_context

PROJECT_PATH = "/home/franz/golang/gogin"
OUT_DIR = Path("/home/franz/agent-org-sandbox/sessions/gogin-audit")

prompt = (
    "Gruendliches Code-Audit der restlichen Go-Pakete eines Webmail-Clients "
    "(gogin/CatMail): Struktur, toter Code, unsichere Muster, Verbesserungen. "
    "Fokus: tote Funktionen/Dateien, Secrets-Handling (.env, cert/, OAuth-Token-"
    "Speicherung, Passwort-Verschluesselung), Path-Traversal-Risiken bei IMAP-"
    "Ordnernamen (NFC-Normalisierung, QueryUnescape), Code-Duplikate, fehlende "
    "Eingabevalidierung an HTTP-Handlern, und Strukturverbesserungen (z.B. die "
    "in vibe/TASKS.md bereits vermerkte P1-11: Aufteilung von mailwork.go in "
    "mehrere Dateien -- hier nur bewerten/bestaetigen, nicht neu erfinden). "
    "Liefere jedes Finding mit Dateipfad, Zeilennummer, Schweregrad "
    "(kritisch/hoch/mittel/niedrig) in 'finding', Begruendung in 'relevance'."
)
files = [
    "pkg/mailstore/folders.go",
    "pkg/mailstore/headers.go",
    "pkg/mailstore/outbox.go",
    "pkg/mailstore/store.go",
    "pkg/kontakte/kontakte.go",
    "pkg/gmail/gmail.go",
    "pkg/foldertree/foldertree.go",
    "pkg/snippets/snippets.go",
    "main.go",
    "pkg/set/set.go",
]

project_context = load_project_context(PROJECT_PATH, files)
research = run_research_step(f"[audit] {prompt}", files, "audit", project_context=project_context, mock=False)
out_path = OUT_DIR / "structure-deadcode-security.research_only.json"
out_path.write_text(json.dumps(research, indent=2, ensure_ascii=False))
print(f"findings={len(research['output'].get('findings', []))} saved to {out_path}")
