import config
from tools.apply_changes import apply_changes
from tools.call_deepseek import call_deepseek
from tools.call_gemini import call_gemini
from tools.context import load_project_context
from tools.path_safety import PathEscapeError, resolve_project_path
from tools.verify_code import check_syntax, is_probably_diff

MAX_RETRIES = 1  # one retry, then HITL (AGENT_ARCH.md VerifierAgent configuration)


class HitlPending(Exception):
    """Raised whenever the pipeline reaches a point SKILL.md requires a human
    decision for — either a checkpoint (plan/write) or a verifier double-fail
    escalation. The caller (the launcher, following SKILL.md, or a test)
    re-enters with the human's decision; this module never blocks or waits
    itself.
    """

    def __init__(self, checkpoint: str, payload: dict):
        self.checkpoint = checkpoint
        self.payload = payload
        super().__init__(f"HITL pending: {checkpoint}")


# --- contract-level verification (the mechanical part of each Verifier) ---
# Spec/Quality/Consistency judgment still happens in the orchestrator's own
# reasoning per AGENT_ARCH.md; this only catches the checks a script can do
# reliably.

def verify_research_contract(output: dict) -> tuple[bool, str]:
    if "findings" not in output or not isinstance(output["findings"], list):
        return False, "contract: missing or non-list 'findings'"
    for finding in output["findings"]:
        if not {"topic", "finding", "source", "relevance"} <= finding.keys():
            return False, f"contract: finding missing required keys: {finding}"
    if not output.get("summary"):
        return False, "contract: missing non-empty 'summary'"
    return True, "contract: ok"


def verify_code_contract(output: dict, project_path: str) -> tuple[bool, str]:
    changes = output.get("proposed_changes")
    if not changes or not isinstance(changes, list):
        return False, "contract: missing or empty 'proposed_changes'"

    for change in changes:
        if not isinstance(change, dict) or not {"file", "action"} <= change.keys():
            return False, f"contract: change missing required keys: {change}"
        if change["action"] not in ("create", "modify", "delete"):
            return False, f"contract: invalid action {change['action']!r}"
        try:
            resolve_project_path(change["file"], project_path)
        except (PathEscapeError, TypeError, ValueError) as e:
            return False, f"contract: {e}"
        if change["action"] in ("create", "modify"):
            content = change.get("content")
            if not isinstance(content, str):
                return False, (
                    f"contract: {change['file']!r} needs string 'content' with the "
                    "complete new file content (diffs are not accepted)"
                )
            if is_probably_diff(content):
                return False, (
                    f"contract: {change['file']!r} 'content' looks like a diff; "
                    "send the complete new file content"
                )
            ok, message = check_syntax(change["file"], content)
            if not ok:
                return False, f"quality: {message}"

    if output.get("write_executed") is not False:
        return False, "contract: write_executed must be False before HITL Checkpoint 2"

    return True, "contract: ok"


# --- retry-once-then-HITL steps -------------------------------------------

def run_research_step(
    detail_prompt: str,
    project_files: list[str],
    task_type: str,
    project_context: dict[str, str] | None = None,
    mock: bool = True,
) -> dict:
    prompt = detail_prompt
    attempt = 0
    while True:
        attempt += 1
        try:
            output = call_gemini(
                prompt,
                project_files,
                task_type,
                project_context=project_context,
                mock=mock,
            )
            ok, message = verify_research_contract(output)
        except Exception as e:  # noqa: BLE001 — worker errors must end in HITL, not a crash
            output = {"findings": [], "summary": "", "error": f"{type(e).__name__}: {e}"}
            ok, message = False, f"worker error: {type(e).__name__}: {e}"
        if ok:
            return {"output": output, "attempts": attempt, "verdict": {"pass": True, "message": message}}
        if attempt > MAX_RETRIES:
            raise HitlPending(
                "research_escalation",
                {"last_output": output, "verdict": message, "attempts": attempt},
            )
        prompt = f"{detail_prompt}\n\nFEEDBACK ZUM VORHERIGEN VERSUCH (bitte korrigieren): {message}"


def run_code_step(
    detail_prompt: str,
    research_findings: dict | None,
    project_files: list[str],
    project_path: str,
    project_context: dict[str, str] | None = None,
    mock: bool = True,
) -> dict:
    prompt = detail_prompt
    attempt = 0
    while True:
        attempt += 1
        try:
            output = call_deepseek(
                prompt,
                research_findings,
                project_files,
                project_path,
                project_context=project_context,
                mock=mock,
            )
            ok, message = verify_code_contract(output, project_path)
        except Exception as e:  # noqa: BLE001 — worker errors must end in HITL, not a crash
            output = {"proposed_changes": [], "write_executed": False, "error": f"{type(e).__name__}: {e}"}
            ok, message = False, f"worker error: {type(e).__name__}: {e}"
        if ok:
            return {"output": output, "attempts": attempt, "verdict": {"pass": True, "message": message}}
        if attempt > MAX_RETRIES:
            raise HitlPending(
                "code_escalation",
                {"last_output": output, "verdict": message, "attempts": attempt},
            )
        prompt = f"{detail_prompt}\n\nFEEDBACK ZUM VORHERIGEN VERSUCH (bitte korrigieren): {message}"


# --- HITL checkpoints -------------------------------------------------------

def run_pipeline(
    user_prompt: str,
    task_type: str,
    project_path: str,
    project_files: list[str],
    plan_approved: bool,
    mock: bool = True,
) -> dict:
    """Checkpoint 1 (Plan-Freigabe). Runs Research then Code; never writes —
    that only happens through execute_write after Checkpoint 2.
    """
    if not plan_approved:
        raise HitlPending(
            "plan",
            {"user_prompt": user_prompt, "task_type": task_type, "project_files": project_files},
        )

    project_context = load_project_context(project_path, project_files)
    research = run_research_step(
        f"[{task_type}] {user_prompt}",
        project_files,
        task_type,
        project_context=project_context,
        mock=mock,
    )
    code = run_code_step(
        f"[{task_type}] {user_prompt}",
        research["output"],
        project_files,
        project_path,
        project_context=project_context,
        mock=mock,
    )
    usage_records = [
        {
            "provider": "gemini",
            "model": research["output"].get("model", config.google_model_for(task_type)),
            "usage": research["output"]["usage"],
        },
        {
            "provider": "deepseek",
            "model": code["output"].get("model", config.DEEPSEEK_MODEL),
            "usage": code["output"]["usage"],
        },
    ]
    return {
        "research": research,
        "code": code,
        "usage_records": usage_records,
        "context_files": sorted(project_context),
    }


def execute_write(proposed_changes: list[dict], project_path: str, write_approved: bool) -> list[str]:
    """Checkpoint 2 (Write-Freigabe). Only path to any disk write in Superhirn."""
    if not write_approved:
        raise HitlPending("write", {"proposed_changes": proposed_changes})
    return apply_changes(proposed_changes, project_path)
