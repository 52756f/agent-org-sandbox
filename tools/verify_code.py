import ast
import json
from pathlib import Path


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
