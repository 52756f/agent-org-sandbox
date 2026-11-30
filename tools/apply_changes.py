from pathlib import Path

from tools.path_safety import resolve_project_path
from tools.verify_code import is_probably_diff


def _validated_content(change: dict) -> str:
    if "diff_or_content" in change and "content" not in change:
        raise ValueError(
            f"{change.get('file')!r}: legacy key 'diff_or_content' is not accepted; "
            "use 'content' with the complete new file content"
        )
    content = change.get("content")
    if not isinstance(content, str):
        raise ValueError(
            f"{change.get('file')!r}: missing string 'content' "
            "(complete new file content; diffs are not accepted)"
        )
    if is_probably_diff(content):
        raise ValueError(
            f"{change.get('file')!r}: 'content' looks like a diff; "
            "send the complete new file content instead"
        )
    return content


def apply_changes(changes: list[dict], project_path: str) -> list[str]:
    """Executes DeepSeek's proposed_changes after HITL Checkpoint 2 approval.

    All paths are validated against project_path BEFORE any write happens
    (AGENT_ARCH.md risk: DeepSeek proposing changes outside the project scope).
    One escaping path aborts the whole batch — no partial writes.
    """
    resolved_targets = [resolve_project_path(change["file"], project_path) for change in changes]

    # Validate every change (including full-content/diff checks) before touching
    # disk, so one bad entry cannot leave a partially applied batch behind.
    validated: list[str | None] = []
    for change in changes:
        action = change.get("action")
        if action not in ("create", "modify", "delete"):
            raise ValueError(f"{change.get('file')!r}: invalid action {action!r}")
        validated.append(_validated_content(change) if action in ("create", "modify") else None)

    applied = []
    for change, target, content in zip(changes, resolved_targets, validated):
        path = Path(target)
        if change["action"] in ("create", "modify"):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content)
        elif change["action"] == "delete":
            path.unlink(missing_ok=True)
        applied.append(target)

    return applied
