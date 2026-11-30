from pathlib import Path


class PathEscapeError(ValueError):
    pass


def ensure_within(path: str, root: str) -> str:
    """Resolve `path` and verify it is inside `root`. Returns the resolved path as a string.

    DeepSeek's write/commit tools are the only high-risk capability in Superhirn
    (AGENT_ARCH.md risk: "DeepSeek schlaegt Aenderungen ausserhalb des Projekt-Scopes vor").
    Every write must pass through this check before touching disk.
    """
    resolved_root = Path(root).resolve()
    resolved_path = Path(path).resolve()

    if resolved_root not in (resolved_path, *resolved_path.parents):
        raise PathEscapeError(f"{path!r} escapes project root {root!r}")

    return str(resolved_path)
