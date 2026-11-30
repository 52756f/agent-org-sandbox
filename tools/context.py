from pathlib import Path

from tools.path_safety import PathEscapeError, resolve_project_path

# Full-file replacement is only safe when the worker saw the whole file. These
# caps fit a 3k-line Go file (~100k chars) plus its neighbours in one prompt.
# Raise via the constants (not truncating below a file the worker may modify).
MAX_TOTAL_CONTEXT_CHARS = 400_000
MAX_FILE_CONTEXT_CHARS = 200_000


def load_project_context(
    project_path: str,
    project_files: list[str],
    max_total_chars: int = MAX_TOTAL_CONTEXT_CHARS,
    max_file_chars: int = MAX_FILE_CONTEXT_CHARS,
) -> dict[str, str]:
    """Read the files the plan named, so workers actually see code instead of paths.

    Paths are resolved against ``project_path`` and must stay inside it. Binary
    files are skipped; oversized files are truncated with a marker. The result is
    a plain ``{path: content}`` dict that both worker prompts embed.
    """
    context: dict[str, str] = {}
    total = 0

    for requested in project_files:
        if total >= max_total_chars:
            break
        try:
            target = resolve_project_path(requested, project_path)
        except (PathEscapeError, TypeError, ValueError):
            continue

        path = Path(target)
        if not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue

        truncated = False
        if len(text) > max_file_chars:
            text = text[:max_file_chars]
            truncated = True
        remaining = max_total_chars - total
        if len(text) > remaining:
            text = text[:remaining]
            truncated = True
        if truncated:
            text += "\n[... Datei fuer den Kontext gekuerzt ...]"

        context[requested] = text
        total += len(text)

    return context


def search_project_files(
    project_path: str,
    files: list[str],
    query: str,
    max_results: int = 20,
) -> list[dict]:
    """Case-insensitive substring search across the given files, so the
    autonomous orchestrator can locate relevant files instead of guessing from
    a flat path list. Read-only and free — makes no model/API call, so it is
    never counted against the agent-call budget.
    """
    needle = query.lower()
    matches: list[dict] = []

    for requested in files:
        if len(matches) >= max_results:
            break
        try:
            target = resolve_project_path(requested, project_path)
        except (PathEscapeError, TypeError, ValueError):
            continue

        path = Path(target)
        if not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue

        for line_number, line in enumerate(text.splitlines(), start=1):
            if needle in line.lower():
                matches.append({"file": requested, "line": line_number, "snippet": line})
                if len(matches) >= max_results:
                    break

    return matches


def format_context(context: dict[str, str]) -> str:
    if not context:
        return "(keine Dateiinhalte geladen)"
    blocks = [
        f"=== FILE: {path} ===\n{content}\n=== END FILE: {path} ==="
        for path, content in context.items()
    ]
    return "\n\n".join(blocks)
