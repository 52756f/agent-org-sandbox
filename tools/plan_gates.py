"""Deterministic plan and definition-of-done gates.

The orchestrator reasons about semantics; these functions decide only the
things a script can check reliably. They exist because a model-based review
alone does not reliably catch a missing file, a role mix-up, or a plan that
was approved but never fully written — and in trading work that gap costs real
money.

Gates:
  1. Role gate      — Gemini is read-only research, never assigned write goals.
  2. Coder scope    — every DeepSeek step must name the files it may write.
  3. Inventory gate — a repair run must enumerate what has to change, and the
                      coder's write scope must cover those targets.
  4. Done gate      — ``finish: solved`` is blocked unless every planned write
                      file was actually applied.
"""

from pathlib import Path

from tools.path_safety import PathEscapeError, resolve_project_path

# Verbs that mark a step as an implementation/write task. A Gemini step with
# such a goal is a role mix-up (the researcher cannot write).
WRITE_VERBS = (
    "implementiere",
    "implementieren",
    "schreibe",
    "schreiben",
    "codiere",
    "codieren",
    "modifiziere",
    "modifizieren",
    "loesche",
    "löschen",
    "scaffold",
    "baue",
    "bauen",
)


def _norm(path: str, project_path: str) -> str:
    """Normalize a path for scope comparison without failing on bad input."""
    try:
        return resolve_project_path(path, project_path)
    except (PathEscapeError, TypeError, ValueError):
        return path


def validate_plan_roles(steps: list[dict]) -> tuple[bool, str]:
    """Reject a plan that hands write work to the read-only researcher."""
    for step in steps:
        if not isinstance(step, dict) or step.get("agent") != "gemini":
            continue
        goal = (step.get("goal") or "").lower()
        if any(verb in goal for verb in WRITE_VERBS):
            return False, (
                f"plan: gemini step {step.get('step')} has a write goal "
                f"{step.get('goal')!r}; gemini is read-only research"
            )
    return True, "plan roles: ok"


def validate_coder_scope(steps: list[dict]) -> tuple[bool, str]:
    """Require every coder step to name its write scope explicitly."""
    for step in steps:
        if not isinstance(step, dict) or step.get("agent") != "deepseek":
            continue
        files = step.get("files") or []
        if not files:
            return False, (
                f"plan: deepseek step {step.get('step')} must list 'files' "
                "(the files it may write)"
            )
    return True, "plan coder scope: ok"


def collect_scope_files(plan: dict) -> list[str]:
    """Union of every file named in the plan (read and write files)."""
    files: list[str] = []
    for step in plan.get("steps") or []:
        for path in step.get("files") or []:
            if path not in files:
                files.append(path)
    return files


def collect_write_scope_files(plan: dict) -> list[str]:
    """Union of files the plan may actually change.

    The mandatory real-run plan declares the write scope explicitly via
    ``file_scope.write``; only those files count as code-change targets. A
    read-only audit names files under ``file_scope.read`` and in the coder
    steps' ``files`` for analysis, not for writing. Legacy plans without a
    ``file_scope`` fall back to the coder (deepseek) steps' files.
    """
    file_scope = plan.get("file_scope")
    if isinstance(file_scope, dict) and isinstance(file_scope.get("write"), list):
        return [path for path in file_scope["write"] if isinstance(path, str)]
    files: list[str] = []
    for step in plan.get("steps") or []:
        if step.get("agent") != "deepseek":
            continue
        for path in step.get("files") or []:
            if path not in files:
                files.append(path)
    return files


def validate_inventory(
    plan: dict, task_type: str, project_path: str
) -> tuple[bool, str]:
    """Bestandsaufnahme: a repair run must enumerate its change targets, and
    the coder's write scope must cover all required targets.
    """
    inventory = plan.get("inventory")
    if task_type == "audit":
        if not isinstance(inventory, dict):
            return False, (
                "inventory: required for audit runs — list what must change "
                "before planning (Bestandsaufnahme)"
            )
        targets = inventory.get("targets")
        if not isinstance(targets, list) or not targets:
            return False, "inventory: 'targets' must be a non-empty list"
        for target in targets:
            if (
                not isinstance(target, dict)
                or not isinstance(target.get("file"), str)
                or not target["file"].strip()
            ):
                return False, "inventory: each target needs a string 'file'"

    if isinstance(inventory, dict):
        # Template/pattern references must exist inside the project.
        for ref in inventory.get("template") or []:
            if not isinstance(ref, str) or not ref.strip():
                return False, "inventory: 'template' entries must be file paths"
            try:
                target = Path(resolve_project_path(ref, project_path))
            except (PathEscapeError, TypeError, ValueError):
                return False, f"inventory: template path escapes project: {ref}"
            if not target.is_file():
                return False, f"inventory: template file not found: {ref}"

    if task_type == "audit":
        write_steps = [
            step
            for step in plan.get("steps") or []
            if step.get("agent") == "deepseek"
        ]
        if not write_steps:
            return True, "inventory: ok (read-only audit, no write scope)"
        required = [
            t["file"]
            for t in inventory["targets"]
            if t.get("required", True)
        ]
        write_scope = {_norm(p, project_path) for p in collect_write_scope_files(plan)}
        missing = [
            f for f in required if _norm(f, project_path) not in write_scope
        ]
        if missing:
            return False, (
                "inventory: required targets are missing from the coder's "
                f"write scope: {missing}"
            )

    return True, "inventory: ok"


def definition_of_done(
    applied_files: list[str],
    write_scope_files: list[str],
    project_path: str,
    outcome: str,
) -> tuple[bool, str, list[str]]:
    """Block ``finish: solved`` unless every planned write was actually done."""
    applied = {_norm(f, project_path) for f in applied_files}
    missing = [f for f in write_scope_files if _norm(f, project_path) not in applied]

    if outcome != "solved":
        return True, f"finish allowed ({outcome})", missing
    if missing:
        return (
            False,
            f"definition_of_done: write-scope files not applied: {missing}",
            missing,
        )
    return True, "definition_of_done: ok", []
