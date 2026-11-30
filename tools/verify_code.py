import ast
import json
from pathlib import Path


def is_probably_diff(content: str) -> bool:
    """Detect unified-diff output. Models like to send diffs for "modify" changes,
    but ``apply_changes`` writes ``content`` verbatim as the complete new file —
    accepting a diff there would replace the file with diff text.
    """
    if not isinstance(content, str):
        return False
    lines = content.lstrip().splitlines()
    if not lines:
        return False
    if lines[0].startswith(("diff --git", "Index: ")):
        return True
    if lines[0].startswith("--- ") and len(lines) > 1 and lines[1].startswith("+++ "):
        return True
    return any(line.startswith("@@ ") for line in lines[:20])


def check_syntax(file_path: str, content: str) -> tuple[bool, str]:
    """Used by DeepSeekCoderVerifier's Quality check ("syntaktisch valide").
    Extension-aware: .py via ast.parse, .json via json.loads. Unknown
    extensions pass through (we don't have a checker, which is not a failure).
    """
    ext = Path(file_path).suffix.lower()

    if ext == ".py":
        try:
            ast.parse(content, filename=file_path)
        except SyntaxError as e:
            return False, f"{file_path}: syntax error at line {e.lineno}: {e.msg}"
        return True, f"{file_path}: valid Python syntax"

    if ext == ".json":
        try:
            json.loads(content)
        except json.JSONDecodeError as e:
            return False, f"{file_path}: invalid JSON: {e.msg} (line {e.lineno})"
        return True, f"{file_path}: valid JSON"

    return True, f"{file_path}: no syntax checker for extension {ext!r} — passed through"
