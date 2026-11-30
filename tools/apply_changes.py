from pathlib import Path

from tools.path_safety import ensure_within


def apply_changes(changes: list[dict], project_path: str) -> list[str]:
    """Executes DeepSeek's proposed_changes after HITL Checkpoint 2 approval.

    All paths are validated against project_path BEFORE any write happens
    (AGENT_ARCH.md risk: DeepSeek proposing changes outside the project scope).
    One escaping path aborts the whole batch — no partial writes.
    """
    resolved_targets = [ensure_within(change["file"], project_path) for change in changes]

    applied = []
    for change, target in zip(changes, resolved_targets):
        path = Path(target)
        if change["action"] in ("create", "modify"):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(change["diff_or_content"])
        elif change["action"] == "delete":
            path.unlink(missing_ok=True)
        applied.append(target)

    return applied
