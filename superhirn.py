#!/usr/bin/env python3
"""Superhirn CLI — DeepSeek v4 Pro orchestrator, DeepSeek Flash coder, Gemini researcher.

DeepSeek v4 Pro is the top-level reasoning layer. ``--mode autonomous`` gives
it an iterative tool loop (research, coding, plan approval, write approval,
finish); ``--mode pipeline`` keeps the older fixed Research→Code sequence as
a fallback.

Usage:
    python3 superhirn.py "Audit das Projekt auf SQL-Injection" --path /srv/app --mode autonomous
    python3 superhirn.py "Baue ein CLI-Tool" --task new_project --mode autonomous

HITL stays mandatory unless ``--yes`` is passed explicitly.
"""

import argparse
import difflib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Callable

REPO_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO_ROOT))

import config  # noqa: E402
from tools.agent_runtime import (  # noqa: E402
    AgentState,
    Budget as AgentBudget,
    HitlDecision,
    approve_existing_plan,
    run_autonomous,
    validate_agent_plan,
)
from tools.context import load_project_context  # noqa: E402
from tools.cost_tracker import accumulate  # noqa: E402
from tools.event_log import rotate_event_log  # noqa: E402
from tools.mcp_policy import load_mcp_config  # noqa: E402
from tools.orchestrator import (  # noqa: E402
    create_plan,
    run_plan,
    synthesize_report,
    validate_plan,
)
from tools.pipeline import (  # noqa: E402
    HitlPending,
    execute_write,
    run_research_step,
    scope_drift_note,
)
from tools.session_log import write_session_log  # noqa: E402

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
MAX_DIFF_LINES_PER_FILE = 80


def _detect_task(prompt: str) -> str:
    if re.search(
        r"\b(neues? projekt|new project|scaffold|erstelle ein projekt|baue ein projekt)\b",
        prompt,
        re.IGNORECASE,
    ):
        return "new_project"
    return "audit"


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


def _print_plan(plan: dict) -> None:
    print("\n" + "=" * 72)
    print("HITL CHECKPOINT 1 — PLAN")
    print("=" * 72)
    print(f"Zusammenfassung: {plan.get('summary', '')}\n")
    for step in plan.get("steps", []):
        files = ", ".join(step.get("files") or []) or "(keine)"
        prompt = str(step.get("detail_prompt") or "")
        print(
            f"[{step.get('step')}] {step.get('agent')}: {step.get('goal', '')}\n"
            f"    Dateien: {files}\n"
            f"    Prompt: {prompt[:400]}"
        )
        if len(prompt) > 400:
            print("    ...")
    print()


def _edit_plan(plan: dict) -> dict:
    editor = os.environ.get("VISUAL") or os.environ.get("EDITOR") or "vi"
    fd, path = tempfile.mkstemp(prefix="superhirn-plan-", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(plan, handle, indent=2, ensure_ascii=False)
        subprocess.run([editor, path], check=False)
        edited = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        print(f"Plan-Edit fehlgeschlagen ({e}) — unveraendert.")
        return plan
    finally:
        try:
            Path(path).unlink()
        except OSError:
            pass

    ok, message = validate_plan(edited)
    if not ok:
        print(f"Editierter Plan ungueltig: {message} — unveraendert.")
        return plan
    return edited


def _approve_plan(plan: dict) -> tuple[dict, bool]:
    while True:
        try:
            answer = input("Plan freigeben? [y]es/[n]o/[e]dit: ").strip().lower()
        except EOFError:
            return plan, False
        if answer in ("y", "yes"):
            return plan, True
        if answer in ("n", "no", ""):
            return plan, False
        if answer in ("e", "edit"):
            plan = _edit_plan(plan)
            _print_plan(plan)


def _target_path(change: dict, project_path: Path) -> Path:
    path = Path(change["file"])
    return path if path.is_absolute() else project_path / path


def _print_changes(changes: list[dict], project_path: Path) -> None:
    print("\n" + "=" * 72)
    print("HITL CHECKPOINT 2 — WRITE")
    print("=" * 72)
    for index, change in enumerate(changes, start=1):
        print(f"[{index}] {change.get('action')}: {change.get('file')}")
        if change.get("action") == "delete":
            continue
        target = _target_path(change, project_path)
        try:
            target = target.resolve()
            display = str(target.relative_to(project_path))
        except (OSError, ValueError):
            print("    ! Pfad ausserhalb des Projekt-Roots — kein Diff gelesen.")
            continue
        try:
            old = target.read_text(encoding="utf-8") if target.is_file() else ""
        except (OSError, UnicodeDecodeError):
            old = ""
        diff = list(
            difflib.unified_diff(
                old.splitlines(),
                (change.get("content") or "").splitlines(),
                fromfile=f"a/{display}",
                tofile=f"b/{display}",
                lineterm="",
            )
        )
        if len(diff) > MAX_DIFF_LINES_PER_FILE:
            diff = diff[:MAX_DIFF_LINES_PER_FILE] + [
                f"... [Diff gekuerzt, {len(diff) - MAX_DIFF_LINES_PER_FILE} weitere Zeilen]"
            ]
        print("\n".join(f"    {line}" for line in diff) or "    (leere Datei)")
        if change.get("action") == "modify":
            note = scope_drift_note(change.get("file"), str(target), change.get("content") or "")
            if note:
                print(f"    ! {note}")
    print()


def _parse_indices(text: str, count: int) -> list[int] | None:
    indices = []
    for part in re.split(r"[,\s]+", text.strip()):
        if not part:
            continue
        if not part.isdigit():
            return None
        index = int(part)
        if not 1 <= index <= count:
            return None
        indices.append(index - 1)
    return sorted(set(indices))


def _approve_write(changes: list[dict], project_path: Path) -> list[dict] | None:
    if not changes:
        print("Keine Aenderungen vorgeschlagen.")
        return []
    _print_changes(changes, project_path)
    while True:
        try:
            answer = input(
                "Write freigeben? [y]es / [n]o / [o]nly 1,2 / [e]xclude 1,2: "
            ).strip().lower()
        except EOFError:
            return None
        if answer in ("y", "yes"):
            return changes
        if answer in ("n", "no", ""):
            return None
        if answer.startswith(("only", "o ")) or answer.startswith("o"):
            payload = answer[4:].strip() if answer.startswith("only") else answer[1:].strip()
            indices = _parse_indices(payload, len(changes))
            if indices:
                return [changes[i] for i in indices]
        if answer.startswith("exclude") or answer.startswith("e"):
            payload = answer[7:].strip() if answer.startswith("exclude") else answer[1:].strip()
            indices = _parse_indices(payload, len(changes))
            if indices is not None:
                excluded = set(indices)
                return [change for i, change in enumerate(changes) if i not in excluded]
        print("Ungueltige Eingabe.")


def _edit_agent_plan(plan: dict) -> dict:
    editor = os.environ.get("VISUAL") or os.environ.get("EDITOR") or "vi"
    fd, path = tempfile.mkstemp(prefix="superhirn-agent-plan-", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(plan, handle, indent=2, ensure_ascii=False)
        subprocess.run([editor, path], check=False)
        edited = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        print(f"Plan-Edit fehlgeschlagen ({e}) — unveraendert.")
        return plan
    finally:
        try:
            Path(path).unlink()
        except OSError:
            pass

    ok, message = validate_agent_plan(edited)
    if not ok:
        print(f"Editierter Plan ungueltig: {message} — unveraendert.")
        return plan
    return edited


def _persist_checkpoint(sessions_dir: str, state: AgentState) -> str:
    session_path = write_session_log(
        sessions_dir,
        {**state.to_dict(), "mode": "autonomous"},
    )
    print(f"Resume-Punkt: {session_path}")
    return session_path


class CliHitl:
    """Interactive HITL callbacks for the autonomous runtime."""

    def __init__(
        self,
        project_path: Path,
        auto_approve_plan: bool = False,
        auto_approve_writes: bool = False,
        persist: Callable | None = None,
    ):
        self.project_path = project_path
        self.auto_approve_plan = auto_approve_plan
        self.auto_approve_writes = auto_approve_writes
        self.persist = persist

    def plan(self, plan: dict, state) -> HitlDecision:
        if self.persist is not None:
            self.persist(state)
        _print_plan(plan)
        if self.auto_approve_plan:
            return HitlDecision(approved=True)
        while True:
            try:
                answer = input("Plan freigeben? [y]es/[n]o/[e]dit: ").strip().lower()
            except EOFError:
                return HitlDecision(False, "Keine Eingabe (EOF).")
            if answer in ("y", "yes"):
                return HitlDecision(approved=True)
            if answer in ("e", "edit"):
                plan = _edit_agent_plan(plan)
                _print_plan(plan)
                continue
            if answer in ("n", "no", ""):
                try:
                    feedback = input("Feedback fuer den Orchestrator: ").strip()
                except EOFError:
                    feedback = ""
                return HitlDecision(False, feedback or "Plan abgelehnt.")

    def write(self, changes: list[dict], state) -> HitlDecision:
        if self.auto_approve_writes:
            return HitlDecision(approved=True)
        selected = _approve_write(changes, self.project_path)
        if selected is None:
            try:
                feedback = input("Feedback fuer den Orchestrator: ").strip()
            except EOFError:
                feedback = ""
            return HitlDecision(False, feedback or "Write abgelehnt.")
        return HitlDecision(True, selected_changes=selected)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prompt", nargs="*", help="Auftrag (Audit oder neues Projekt)")
    parser.add_argument("--path", default=".", help="Projekt-Root (Default: cwd)")
    parser.add_argument(
        "--project",
        default=None,
        help="Projekt-ID oder -Name aus ~/projects.json; ueberschreibt --path",
    )
    parser.add_argument(
        "--context-file",
        default=None,
        help="Zusaetzliche Projekt-Kontextdatei, die ins Dossier geladen wird",
    )
    parser.add_argument("--task", choices=["audit", "new_project"], default=None)
    parser.add_argument(
        "--mode",
        choices=["pipeline", "autonomous"],
        default="pipeline",
        help="pipeline = fester Ablauf; autonomous = iterativer DeepSeek-Orchestrator",
    )
    parser.add_argument("--files", nargs="*", default=None, help="Explizite Projektdateien")
    parser.add_argument("--sessions", default=str(REPO_ROOT / "sessions"))
    parser.add_argument(
        "--resume-session",
        default=None,
        help="Session-JSON laden und autonomen Lauf dort fortsetzen",
    )
    parser.add_argument(
        "--feedback",
        default=None,
        help="Menschliches Feedback beim Resume in den Orchestrator-Zustand geben",
    )
    parser.add_argument("--mock", action="store_true", help="Keine API-Calls")
    parser.add_argument(
        "--yes",
        action="store_true",
        help="Writes automatisch freigeben; die Planfreigabe bleibt menschlich",
    )
    parser.add_argument(
        "--approve-plan",
        action="store_true",
        help="Beim Resume den gespeicherten Plan als menschlich freigegeben markieren",
    )
    parser.add_argument(
        "--diagnose-first",
        action="store_true",
        help="Erst Gemini-Ursachenanalyse zeigen, dann den Reparaturplan erstellen",
    )
    parser.add_argument("--plan-only", action="store_true", help="Nur Plan erzeugen")
    parser.add_argument("--no-report", action="store_true", help="Report-Call sparen")
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Worker-Ausgaben und HITL-Payloads ungekuerzt anzeigen/loggen",
    )
    parser.add_argument(
        "--event-log",
        default=None,
        help="JSONL-Event-Log fuer alle Agenten (Default: /tmp/superhirn-events.jsonl bei --debug)",
    )
    parser.add_argument(
        "--mcp-config",
        default=None,
        help="JSON-Datei mit MCP-Servern und Policy (siehe howto/MCP.md)",
    )
    parser.add_argument("--orchestrator-model", default=None)
    parser.add_argument("--coder-model", default=None)
    parser.add_argument("--max-agent-calls", type=int, default=None)
    parser.add_argument("--max-iterations", type=int, default=None)
    parser.add_argument("--max-cost", type=float, default=None)
    return parser


def _run_autonomous_cli(
    args,
    user_prompt: str,
    task_type: str,
    project_path: Path,
    project_files: list[str],
    project_context: dict[str, str],
    models: dict[str, str],
    resume_state: AgentState | None = None,
    mcp_config: dict | None = None,
    context_file: str | None = None,
) -> int:
    repo_files = _discover_files(project_path)
    if not project_files and not args.mock:
        print("Fehler: keine Projektdateien gefunden — Abbruch.", file=sys.stderr)
        return 2
    if context_file is None:
        project = _registry_project(project_path)
        context_file = project.get("context_file") if project else None
    project_dossier = _build_project_dossier(project_path, context_file)
    if not project_dossier and not args.mock:
        print(
            "Fehler: keine .md-Dateien oder kein Kontext-Dossier gefunden — Abbruch.",
            file=sys.stderr,
        )
        return 2
    budget = AgentBudget(
        max_iterations=args.max_iterations or config.AUTONOMOUS_MAX_ITERATIONS,
        max_agent_calls=args.max_agent_calls or config.AUTONOMOUS_MAX_AGENT_CALLS,
        max_cost_usd=(
            args.max_cost
            if args.max_cost is not None
            else config.AUTONOMOUS_MAX_COST_USD
        ),
        max_runtime_seconds=config.AUTONOMOUS_MAX_RUNTIME_SECONDS,
        max_identical_actions=config.AUTONOMOUS_MAX_IDENTICAL_ACTIONS,
        max_plan_rejections=config.AUTONOMOUS_MAX_PLAN_REJECTIONS,
    )
    hitl = CliHitl(
        project_path,
        auto_approve_plan=args.mock and args.yes,
        auto_approve_writes=args.yes,
        persist=lambda state: _persist_checkpoint(args.sessions, state),
    )

    def observer(entry: dict, state) -> None:
        action = entry.get("action")
        result = entry.get("result") or {}
        print(f"\n[{entry['iteration']}] {action}: {entry.get('thought', '')}")
        if action == "delegate_research":
            print(
                f"    Research #{result.get('research_index')}: "
                f"{str(result.get('summary', ''))[:600]}"
            )
            if args.debug:
                print("    DEBUG research_result=" + json.dumps(result, ensure_ascii=False, default=str)[:8000])
        elif action == "delegate_coding":
            print(
                f"    Code #{result.get('patch_index')}: "
                f"{len(result.get('files') or [])} Datei(en)"
            )
            if args.debug:
                print("    DEBUG coding_result=" + json.dumps(result, ensure_ascii=False, default=str)[:8000])
        elif action == "submit_plan":
            if args.mock and args.yes:
                _print_plan(entry.get("args", {}).get("plan") or {})
            print(f"    Plan: {'APPROVED' if result.get('plan_approved') else 'REJECTED'}")
        elif action == "discard_patch":
            print(
                f"    Discard: P{result.get('discarded')} "
                f"pending={result.get('pending')}"
            )
        elif action == "call_mcp_tool":
            print(
                f"    MCP: {result.get('server')}.{result.get('tool')} -> "
                f"{str(result.get('result', ''))[:4000]}"
            )
        elif action == "submit_changes":
            written = result.get("written") or []
            print(f"    Write: {len(written)} Datei(en) {result.get('feedback', '')}")
        elif action == "finish":
            print(f"    Finish: {result.get('outcome')}")
        elif action == "abort":
            print(f"    Abort: {result.get('reason')}")
        elif result.get("error"):
            print(f"    Fehler: {result['error']}")

    state = run_autonomous(
        user_prompt=user_prompt,
        task_type=task_type,
        project_path=str(project_path),
        project_files=project_files,
        project_context=project_context,
        hitl=hitl,
        repo_files=repo_files,
        mock=args.mock,
        budget=budget,
        stop_after_plan=args.plan_only,
        observer=observer,
        initial_state=resume_state,
        mcp_config=mcp_config,
        project_dossier=project_dossier,
    )

    print("\n" + "=" * 72)
    print(f"AUTONOMER LAUF: status={state.status} outcome={state.outcome or '-'}")
    print("=" * 72)
    if state.final_report:
        print(state.final_report)
    if state.abort_reason:
        print(f"Abbruchgrund: {state.abort_reason}")
    if state.applied_files:
        print("Geschrieben:")
        for path in state.applied_files:
            print(f"  - {path}")
    usage = state.usage()
    print(
        f"\nKosten (geschaetzt): ${usage['estimated_cost_usd']:.4f} | "
        f"Tokens: {usage['total_tokens']} "
        f"(prompt {usage['prompt_tokens']}, completion {usage['completion_tokens']})"
    )
    session_path = write_session_log(
        args.sessions,
        {**state.to_dict(), "mode": "autonomous"},
    )
    print(f"Session-Log: {session_path}")

    if state.status in ("done", "plan_approved"):
        return 0
    if state.status == "budget_exceeded":
        return 3
    if state.status == "error":
        return 2
    return 1


def _resume_autonomous(args) -> int:
    session_path = Path(args.resume_session).expanduser()
    try:
        data = json.loads(session_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        print(f"Fehler: Session nicht ladbar: {e}", file=sys.stderr)
        return 2
    user_prompt = data.get("user_prompt", "")
    task_type = data.get("task_type", "audit")
    project_path = Path(data.get("project_path", ".")).expanduser().resolve()
    project_files = list(data.get("project_files") or [])
    if not project_path.is_dir():
        print(f"Fehler: Projektpfad nicht gefunden: {project_path}", file=sys.stderr)
        return 2
    if not args.mock:
        missing = [
            name
            for name in ("DEEPSEEK_API_KEY", config.researcher_api_key_env())
            if not os.environ.get(name)
        ]
        if missing:
            print(f"Fehler: fehlende API-Keys: {', '.join(missing)}", file=sys.stderr)
            return 2
    models = {
        "orchestrator": config.DEEPSEEK_ORCHESTRATOR_MODEL,
        "coder": config.DEEPSEEK_CODER_MODEL,
        "researcher": config.researcher_model_for(task_type),
    }
    print(
        f"Superhirn Resume | task={task_type} | orchestrator={models['orchestrator']} | "
        f"coder={models['coder']} | researcher={models['researcher']} | "
        f"files={len(project_files)} | mock={args.mock}"
    )
    project_context = load_project_context(str(project_path), project_files)
    state = AgentState.from_dict(data, project_context)
    if args.feedback:
        if state.plan_approved:
            state.last_write_feedback = args.feedback
        else:
            state.plan_feedback = args.feedback
    if args.approve_plan:
        ok, message = approve_existing_plan(state)
        if not ok:
            print(f"Planfreigabe ungueltig: {message}", file=sys.stderr)
            return 2
    return _run_autonomous_cli(
        args,
        user_prompt,
        task_type,
        project_path,
        project_files,
        project_context,
        models,
        resume_state=state,
        context_file=args.context_file,
    )


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    if args.debug:
        os.environ["SUPERHIRN_DEBUG"] = "1"
    if args.event_log:
        os.environ["SUPERHIRN_EVENT_LOG"] = args.event_log
    elif args.debug and "SUPERHIRN_EVENT_LOG" not in os.environ:
        os.environ["SUPERHIRN_EVENT_LOG"] = "/tmp/superhirn-events.jsonl"
    if os.environ.get("SUPERHIRN_EVENT_LOG"):
        keep = int(os.environ.get("SUPERHIRN_EVENT_LOG_KEEP", "3"))
        rotate_event_log(os.environ["SUPERHIRN_EVENT_LOG"], keep=keep)
    if args.orchestrator_model:
        config.DEEPSEEK_ORCHESTRATOR_MODEL = args.orchestrator_model
    if args.coder_model:
        config.DEEPSEEK_CODER_MODEL = args.coder_model
        config.DEEPSEEK_MODEL = args.coder_model

    if args.resume_session:
        return _resume_autonomous(args)

    user_prompt = " ".join(args.prompt).strip()
    if not user_prompt:
        print("Fehler: kein Auftrag angegeben.", file=sys.stderr)
        return 2

    context_file = args.context_file
    if args.project:
        try:
            project_path, registry_context = _resolve_project(args.project)
            context_file = context_file or registry_context
        except ValueError as e:
            print(f"Fehler: {e}", file=sys.stderr)
            return 2
    else:
        project_path = Path(args.path).expanduser().resolve()
        if context_file is None:
            project = _registry_project(project_path)
            context_file = project.get("context_file") if project else None
    if not project_path.is_dir():
        print(f"Fehler: Projektpfad nicht gefunden: {project_path}", file=sys.stderr)
        return 2

    if not args.mock:
        missing = [
            name
            for name in ("DEEPSEEK_API_KEY", config.researcher_api_key_env())
            if not os.environ.get(name)
        ]
        if missing:
            print(
                "Fehler: fehlende API-Keys: "
                + ", ".join(missing)
                + " (siehe howto/README.md, oder --mock verwenden)",
                file=sys.stderr,
            )
            return 2

    task_type = args.task or _detect_task(user_prompt)
    project_files = args.files if args.files is not None else _discover_files(project_path)
    if not project_files:
        if args.mock:
            print("Hinweis: keine Projektdateien gefunden — Mock laeuft ohne Dateikontext.")
        else:
            print("Fehler: keine Projektdateien gefunden — Abbruch.", file=sys.stderr)
            return 2
    project_dossier = _build_project_dossier(project_path, context_file)
    if not project_dossier:
        if args.mock:
            print("Hinweis: keine .md-Dateien gefunden — Mock laeuft ohne Dossier.")
        else:
            print(
                "Fehler: keine .md-Dateien oder kein Kontext-Dossier gefunden — Abbruch.",
                file=sys.stderr,
            )
            return 2

    models = {
        "orchestrator": config.DEEPSEEK_ORCHESTRATOR_MODEL,
        "coder": config.DEEPSEEK_CODER_MODEL,
        "researcher": config.researcher_model_for(task_type),
    }
    print(
        f"Superhirn | task={task_type} | orchestrator={models['orchestrator']} | "
        f"coder={models['coder']} | researcher={models['researcher']} | "
        f"files={len(project_files)} | mock={args.mock}"
    )

    project_context = load_project_context(str(project_path), project_files)
    mcp_config = load_mcp_config(args.mcp_config) if args.mcp_config else None
    if mcp_config:
        print(f"MCP-Server: {', '.join(sorted(mcp_config.get('servers', {})))}")

    if args.mode == "autonomous":
        if args.diagnose_first:
            print("Hinweis: --diagnose-first ist im autonomen Modus implizit.")
        return _run_autonomous_cli(
            args,
            user_prompt,
            task_type,
            project_path,
            project_files,
            project_context,
            models,
            mcp_config=mcp_config,
            context_file=context_file,
        )

    diagnosis = None
    if args.diagnose_first:
        diagnosis_prompt = (
            "READ-ONLY FEHLERSUCHE. Analysiere ausschliesslich die Ursache des "
            "folgenden Problems. Schlage noch keinen Code vor und aendere nichts.\n\n"
            f"PROBLEM:\n{user_prompt}\n\n"
            "Liefere pro Finding: topic, finding (mit konkretem Datei-/Funktionsbezug), "
            "source (Datei:Zeile oder Code-Stelle) und relevance. Die summary muss die "
            "wahrscheinlichste Ursachenkette zusammenfassen."
        )
        print("\n" + "=" * 72)
        print(
            f"FEHLERSUCHE (read-only, {config.researcher_provider_label()})"
        )
        print("=" * 72)
        try:
            diagnosis = run_research_step(
                diagnosis_prompt,
                project_files,
                task_type,
                project_context=project_context,
                mock=args.mock,
            )
        except HitlPending as e:
            print(f"HITL pending: {e.checkpoint}")
            print(json.dumps(e.payload, indent=2, ensure_ascii=False, default=str)[:8000])
            return 3
        except Exception as e:  # noqa: BLE001
            print(f"Fehler bei der Fehlersuche: {type(e).__name__}: {e}", file=sys.stderr)
            return 2

        for finding in diagnosis["output"].get("findings", []):
            print(f"- {finding.get('topic')}: {finding.get('finding')}")
            print(
                f"  Quelle: {finding.get('source')} | "
                f"Relevanz: {finding.get('relevance')}"
            )
        print(f"\nZusammenfassung: {diagnosis['output'].get('summary', '')}\n")

    try:
        plan_result = create_plan(
            user_prompt,
            task_type,
            str(project_path),
            project_files,
            project_context=project_context,
            diagnosis=diagnosis["output"] if diagnosis else None,
            mock=args.mock,
        )
    except Exception as e:  # noqa: BLE001 — CLI must surface errors, not traceback
        print(f"Fehler bei der Plan-Erstellung: {type(e).__name__}: {e}", file=sys.stderr)
        return 2

    plan = plan_result["plan"]
    _print_plan(plan)
    if not args.yes:
        plan, approved = _approve_plan(plan)
        if not approved:
            write_session_log(
                args.sessions,
                {
                    "user_prompt": user_prompt,
                    "task_type": task_type,
                    "project_path": str(project_path),
                    "plan": plan,
                    "plan_approved": False,
                    "models": models,
                    "diagnosis": diagnosis["output"] if diagnosis else None,
                },
            )
            print("Plan abgelehnt — nichts ausgefuehrt.")
            return 1
        plan_result["plan"] = plan

    if args.plan_only:
        print("Plan freigegeben. --plan-only: keine Worker-Calls.")
        return 0

    try:
        execution = run_plan(
            plan_result=plan_result,
            user_prompt=user_prompt,
            task_type=task_type,
            project_path=str(project_path),
            project_files=project_files,
            project_context=project_context,
            research_result=diagnosis,
            mock=args.mock,
        )
    except HitlPending as e:
        print(f"\nHITL pending: {e.checkpoint}")
        print(json.dumps(e.payload, indent=2, ensure_ascii=False, default=str)[:8000])
        write_session_log(
            args.sessions,
            {
                "user_prompt": user_prompt,
                "task_type": task_type,
                "project_path": str(project_path),
                "plan": plan,
                "plan_approved": True,
                "hitl_pending": {"checkpoint": e.checkpoint, "payload": e.payload},
                "models": models,
            },
        )
        return 3
    except Exception as e:  # noqa: BLE001
        print(f"Fehler in der Pipeline: {type(e).__name__}: {e}", file=sys.stderr)
        return 2

    changes = execution["code"]["output"].get("proposed_changes", [])
    research_ok = execution["research_review"]["verdict"]["pass"]
    code_ok = execution["code_review"]["verdict"]["pass"]
    print(
        f"\nResearch-Review: {'PASS' if research_ok else 'FAIL'} | "
        f"Code-Review: {'PASS' if code_ok else 'FAIL'} | "
        f"Changes: {len(changes)}"
    )

    if args.yes:
        selected = changes
    else:
        selected = _approve_write(changes, project_path)
        if selected is None:
            write_session_log(
                args.sessions,
                {
                    "user_prompt": user_prompt,
                    "task_type": task_type,
                    "project_path": str(project_path),
                    "plan": plan,
                    "plan_approved": True,
                    "research_output": execution["research"]["output"],
                    "research_verdict": execution["research_review"]["verdict"],
                    "code_output": execution["code"]["output"],
                    "code_verdict": execution["code_review"]["verdict"],
                    "write_approved": False,
                    "models": models,
                },
            )
            print("Write abgelehnt — nichts geschrieben.")
            return 1

    try:
        applied = execute_write(selected, str(project_path), write_approved=True)
    except Exception as e:  # noqa: BLE001
        print(f"Fehler beim Schreiben: {type(e).__name__}: {e}", file=sys.stderr)
        return 2
    print(f"Geschrieben: {len(applied)} Datei(en)")
    for path in applied:
        print(f"  - {path}")

    report = ""
    usage_records = list(execution["usage_records"])
    if not args.no_report:
        try:
            report_result = synthesize_report(
                user_prompt=user_prompt,
                task_type=task_type,
                plan=plan,
                research=execution["research"]["output"],
                code=execution["code"]["output"],
                reviews={
                    "research": execution["research_review"]["verdict"],
                    "code": execution["code_review"]["verdict"],
                },
                mock=args.mock,
            )
            report = report_result["report"]
            usage_records.extend(report_result["usage_records"])
        except Exception as e:  # noqa: BLE001
            print(f"Report fehlgeschlagen: {type(e).__name__}: {e}", file=sys.stderr)

    costs = accumulate(usage_records)
    if report:
        print("\n" + report)
    print(
        f"\nKosten (geschaetzt): ${costs['estimated_cost_usd']:.4f} | "
        f"Tokens: {costs['total_tokens']} "
        f"(prompt {costs['prompt_tokens']}, completion {costs['completion_tokens']})"
    )

    session_path = write_session_log(
        args.sessions,
        {
            "user_prompt": user_prompt,
            "task_type": task_type,
            "project_path": str(project_path),
            "plan": plan,
            "plan_approved": True,
            "research_output": execution["research"]["output"],
            "research_verdict": execution["research_review"]["verdict"],
            "code_output": execution["code"]["output"],
            "code_verdict": execution["code_review"]["verdict"],
            "attempts_research": execution["research"]["attempts"],
            "attempts_code": execution["code"]["attempts"],
            "write_approved": True,
            "applied_files": applied,
            "final_report": report,
            "usage": costs,
            "usage_records": usage_records,
            "models": execution.get("models", models),
        },
    )
    print(f"Session-Log: {session_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
