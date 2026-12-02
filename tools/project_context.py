"""Project discovery, registry lookup and dossier building for the CLI.

The CLI needs a safe, deterministic view of a project without depending on Git:
which files exist, which project a selector resolves to, and which markdown
files form the context dossier. Kept apart from the CLI so both stay focused.
"""

import json
import os
import subprocess
from pathlib import Path

from tools.context import load_project_context

SKIP_DIRS = {
    ".git",
    "node_modules",
    "__pycache__",
    ".venv",
    "venv",
    "dist",
    "build",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    ".tox",
    ".cache",
    "coverage",
    "target",
    "vendor",
}
SOURCE_SUFFIXES = {
    ".bash",
    ".c",
    ".cc",
    ".cpp",
    ".cs",
    ".css",
    ".go",
    ".h",
    ".hpp",
    ".html",
    ".java",
    ".js",
    ".jsx",
    ".kt",
    ".lua",
    ".mjs",
    ".php",
    ".pl",
    ".pm",
    ".proto",
    ".py",
    ".pyi",
    ".rb",
    ".rs",
    ".scss",
    ".sh",
    ".sql",
    ".swift",
    ".ts",
    ".tsx",
}
CONFIG_SUFFIXES = {
    ".cfg",
    ".conf",
    ".graphql",
    ".ini",
    ".json",
    ".mod",
    ".service",
    ".sum",
    ".timer",
    ".toml",
    ".xml",
    ".yaml",
    ".yml",
}
DOC_SUFFIXES = {".md", ".rst", ".txt"}
LOW_VALUE_SUFFIXES = {".csv", ".jsonl", ".log"}
BINARY_SUFFIXES = {
    ".7z",
    ".bin",
    ".bz2",
    ".db",
    ".dll",
    ".dylib",
    ".exe",
    ".gif",
    ".gz",
    ".ico",
    ".jpeg",
    ".jpg",
    ".pdf",
    ".parquet",
    ".png",
    ".so",
    ".sqlite",
    ".tar",
    ".webp",
    ".xz",
    ".zip",
}
SOURCE_DIRS = {
    "app",
    "backend",
    "bin",
    "client",
    "cmd",
    "config",
    "deploy",
    "frontend",
    "gui",
    "internal",
    "lib",
    "scripts",
    "server",
    "src",
    "t",
    "tests",
    "tools",
}
SAFE_ENV_TEMPLATES = {".env.example", ".env.sample", ".env.template"}
SECRET_FILE_NAMES = {".netrc", ".npmrc", ".pypirc"}
SECRET_FILE_PREFIXES = ("credentials.", "id_ed25519", "id_rsa", "secrets.")
SECRET_FILE_SUFFIXES = {".jks", ".key", ".keystore", ".p12", ".pem", ".pfx"}
MAX_DISCOVERED_FILES = 200
MAX_DISCOVERED_FILE_BYTES = 200_000
MAX_DOSSIER_FILES = 160
MAX_DOSSIER_TOTAL_CHARS = 250_000
MAX_DOSSIER_FILE_CHARS = 60_000


def _is_sensitive_file(path: Path) -> bool:
    name = path.name.lower()
    if name in SAFE_ENV_TEMPLATES:
        return False
    if name == ".env" or name.startswith(".env."):
        return True
    return (
        name in SECRET_FILE_NAMES
        or name.startswith(SECRET_FILE_PREFIXES)
        or path.suffix.lower() in SECRET_FILE_SUFFIXES
    )


def _discovery_priority(relative_path: str) -> tuple[int, str]:
    path = Path(relative_path)
    suffix = path.suffix.lower()
    top_level = path.parts[0] if len(path.parts) > 1 else ""
    if top_level in SOURCE_DIRS or suffix in SOURCE_SUFFIXES:
        priority = 0
    elif suffix in CONFIG_SUFFIXES:
        priority = 1
    elif suffix in DOC_SUFFIXES:
        priority = 2
    elif suffix in LOW_VALUE_SUFFIXES:
        priority = 4
    else:
        priority = 3
    return priority, relative_path.lower()


def _walk_project_files(project_path: Path) -> list[str]:
    """Return safe, deterministic project files without relying on Git."""
    candidates: list[str] = []
    for root, dirs, names in os.walk(project_path):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        for name in sorted(names):
            path = Path(root) / name
            if path.is_symlink() or _is_sensitive_file(path):
                continue
            if path.suffix.lower() in BINARY_SUFFIXES:
                continue
            try:
                if not path.is_file() or path.stat().st_size > MAX_DISCOVERED_FILE_BYTES:
                    continue
                relative = path.relative_to(project_path).as_posix()
            except OSError:
                continue
            candidates.append(relative)

    candidates.sort(key=_discovery_priority)
    return candidates[:MAX_DISCOVERED_FILES]


def _discover_git_files(project_path: Path) -> list[str]:
    """Optional fallback for an otherwise empty project tree."""
    try:
        result = subprocess.run(
            ["git", "-C", str(project_path), "ls-files", "-z"],
            capture_output=True,
            check=True,
            timeout=10,
        )
        candidates = [p for p in result.stdout.decode("utf-8", "replace").split("\0") if p]
    except (OSError, subprocess.SubprocessError):
        return []

    files = []
    for rel in candidates:
        path = project_path / rel
        try:
            if (
                path.is_file()
                and not path.is_symlink()
                and not _is_sensitive_file(path)
                and path.suffix.lower() not in BINARY_SUFFIXES
                and path.stat().st_size <= MAX_DISCOVERED_FILE_BYTES
            ):
                files.append(rel)
        except OSError:
            continue
        if len(files) >= MAX_DISCOVERED_FILES:
            break
    files.sort(key=_discovery_priority)
    return files


def _discover_files(project_path: Path) -> list[str]:
    """Use the filesystem first; Git is only an empty-tree fallback."""
    files = _walk_project_files(project_path)
    if files:
        return files
    return _discover_git_files(project_path)


def _load_project_registry() -> list[dict]:
    try:
        data = json.loads(Path.home().joinpath("projects.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    projects = data.get("projects")
    return projects if isinstance(projects, list) else []


def _registry_project(project_path: Path) -> dict | None:
    resolved = project_path.resolve()
    for project in _load_project_registry():
        if not isinstance(project, dict) or not project.get("path"):
            continue
        if Path(project["path"]).expanduser().resolve() == resolved:
            return project
    return None


def _resolve_project(selector: str) -> tuple[Path, str | None]:
    normalized = selector.strip().lower()
    for project in _load_project_registry():
        if not isinstance(project, dict):
            continue
        if str(project.get("id")) == selector or str(project.get("name", "")).strip().lower() == normalized:
            path = Path(project["path"]).expanduser().resolve()
            context_file = project.get("context_file")
            return path, str(context_file) if context_file else None
    raise ValueError(f"Projekt nicht in ~/projects.json gefunden: {selector}")


def _dossier_paths(project_path: Path, context_file: str | None) -> list[str]:
    """Context file first, then every .md in the project, deterministic."""
    paths: list[str] = []
    if context_file:
        context_path = Path(context_file).expanduser()
        try:
            relative = context_path.resolve().relative_to(project_path)
            paths.append(relative.as_posix())
        except (OSError, ValueError):
            pass
    for root, dirs, names in os.walk(project_path):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        for name in sorted(names):
            if not name.endswith(".md"):
                continue
            path = Path(root) / name
            if path.is_symlink():
                continue
            try:
                relative = path.relative_to(project_path).as_posix()
            except ValueError:
                continue
            if relative not in paths:
                paths.append(relative)
            if len(paths) >= MAX_DOSSIER_FILES:
                return paths
    return paths


def _build_project_dossier(
    project_path: Path, context_file: str | None
) -> dict[str, str]:
    paths = _dossier_paths(project_path, context_file)
    return load_project_context(
        str(project_path),
        paths,
        max_total_chars=MAX_DOSSIER_TOTAL_CHARS,
        max_file_chars=MAX_DOSSIER_FILE_CHARS,
    )
