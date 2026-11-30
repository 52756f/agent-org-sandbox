from tools.apply_changes import apply_changes
from tools.call_deepseek import call_deepseek
from tools.call_gemini import call_gemini
from tools.path_safety import PathEscapeError, ensure_within
from tools.verify_code import check_syntax

MAX_RETRIES = 1  # one retry, then HITL (AGENT_ARCH.md VerifierAgent configuration)


class HitlPending(Exception):
    """Raised whenever the pipeline reaches a point SKILL.md requires a human
    decision for — either a checkpoint (plan/write) or a verifier double-fail
    escalation. The caller (Claude, following SKILL.md, or a test) re-enters
    with the human's decision; this module never blocks or waits itself.
    """

    def __init__(self, checkpoint: str, payload: dict):
        self.checkpoint = checkpoint
        self.payload = payload
        super().__init__(f"HITL pending: {checkpoint}")


# --- contract-level verification (the mechanical part of each Verifier) ---
# Spec/Quality/Consistency judgment still happens in Claude's own reasoning
# per AGENT_ARCH.md; this only catches the checks a script can do reliably.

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
        if not {"file", "action", "diff_or_content"} <= change.keys():
            return False, f"contract: change missing required keys: {change}"
        if change["action"] not in ("create", "modify", "delete"):
            return False, f"contract: invalid action {change['action']!r}"
        try:
            ensure_within(change["file"], project_path)
        except PathEscapeError as e:
            return False, f"contract: {e}"
        if change["action"] in ("create", "modify"):
            ok, message = check_syntax(change["file"], change["diff_or_content"])
            if not ok:
                return False, f"quality: {message}"

    if output.get("write_executed") is not False:
        return False, "contract: write_executed must be False before HITL Checkpoint 2"

    return True, "contract: ok"


# --- retry-once-then-HITL steps -------------------------------------------

def run_research_step(detail_prompt: str, project_files: list[str], task_type: str, mock: bool = True) -> dict:
    prompt = detail_prompt
    attempt = 0
    while True:
        attempt += 1
        output = call_gemini(prompt, project_files, task_type, mock=mock)
        ok, message = verify_research_contract(output)
        if ok:
            return {"output": output, "attempts": attempt, "verdict": {"pass": True, "message": message}}
        if attempt > MAX_RETRIES:
            raise HitlPending(
                "research_escalation",
                {"last_output": output, "verdict": message, "attempts": attempt},
            )
        prompt = f"{detail_prompt}\n\nFIX INSTRUCTIONS (vorheriger Versuch ungueltig): {message}"


def run_code_step(
    detail_prompt: str,
    research_findings: dict | None,
    project_files: list[str],
    project_path: str,
    mock: bool = True,
) -> dict:
    prompt = detail_prompt
    attempt = 0
    while True:
        attempt += 1
        output = call_deepseek(prompt, research_findings, project_files, project_path, mock=mock)
        ok, message = verify_code_contract(output, project_path)
        if ok:
            return {"output": output, "attempts": attempt, "verdict": {"pass": True, "message": message}}
        if attempt > MAX_RETRIES:
            raise HitlPending(
                "code_escalation",
                {"last_output": output, "verdict": message, "attempts": attempt},
            )
        prompt = f"{detail_prompt}\n\nFIX INSTRUCTIONS (vorheriger Versuch ungueltig): {message}"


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

    research = run_research_step(
        f"[{task_type}] {user_prompt}", project_files, task_type, mock=mock
    )
    code = run_code_step(
        f"[{task_type}] {user_prompt}", research["output"], project_files, project_path, mock=mock
    )
    usage_records = [
        {"provider": "gemini", "usage": research["output"]["usage"]},
        {"provider": "deepseek", "usage": code["output"]["usage"]},
    ]
    return {"research": research, "code": code, "usage_records": usage_records}


def execute_write(proposed_changes: list[dict], project_path: str, write_approved: bool) -> list[str]:
    """Checkpoint 2 (Write-Freigabe). Only path to any disk write in Superhirn."""
    if not write_approved:
        raise HitlPending("write", {"proposed_changes": proposed_changes})
    return apply_changes(proposed_changes, project_path)
