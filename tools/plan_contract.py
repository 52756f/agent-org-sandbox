"""Plan contract for the autonomous runtime.

The real-run plan must name intent, boundaries, work, risk and done criteria
before a human approves it. These helpers validate that shape, compare the
re-approval-relevant plan core, and install an approved plan onto the state.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from tools.plan_gates import (
    collect_scope_files,
    collect_write_scope_files,
    validate_coder_scope,
    validate_inventory,
    validate_plan_roles,
)

if TYPE_CHECKING:
    from tools.agent_runtime import AgentState


def validate_agent_plan(plan: dict) -> tuple[bool, str]:
    if not isinstance(plan, dict):
        return False, "plan: not an object"
    steps = plan.get("steps")
    if not isinstance(steps, list) or not steps:
        return False, "plan: missing or empty 'steps'"
    for step in steps:
        if not isinstance(step, dict):
            return False, f"plan: step is not an object: {step!r}"
        if step.get("agent") not in ("gemini", "deepseek"):
            return False, f"plan: invalid agent {step.get('agent')!r}"
        if not isinstance(step.get("goal"), str) or not step["goal"].strip():
            return False, f"plan: step {step.get('step')} has no goal"
        files = step.get("files")
        if files is not None and (
            not isinstance(files, list) or not all(isinstance(f, str) for f in files)
        ):
            return False, f"plan: step {step.get('step')} 'files' must be a list of strings"
    return True, "plan: ok"


def _mandatory_plan_shape(plan: dict) -> tuple[bool, str]:
    """Real-run plan contract: intent, boundaries, work, risk, and done criteria."""
    for required_field in ("goal", "baseline"):
        if not isinstance(plan.get(required_field), str) or not plan[required_field].strip():
            return False, f"plan: '{required_field}' is required"
    file_scope = plan.get("file_scope")
    if not isinstance(file_scope, dict):
        return False, "plan: 'file_scope' must be an object"
    for key in ("read", "write"):
        value = file_scope.get(key)
        if not isinstance(value, list) or not all(isinstance(p, str) for p in value):
            return False, f"plan: file_scope.{key} must be a list of paths"
    steps = plan.get("steps")
    for step in steps:
        if not isinstance(step.get("id"), str) or not step["id"].strip():
            return False, "plan: every step needs an 'id'"
        if not isinstance(step.get("done_when"), str) or not step["done_when"].strip():
            return False, f"plan: step {step.get('id')} needs 'done_when'"
        depends_on = step.get("depends_on")
        if depends_on is not None and (
            not isinstance(depends_on, list)
            or not all(isinstance(d, str) for d in depends_on)
        ):
            return False, f"plan: step {step.get('id')} 'depends_on' must be a list"
        risks = step.get("risks")
        if risks is not None and (
            not isinstance(risks, list) or not all(isinstance(r, str) for r in risks)
        ):
            return False, f"plan: step {step.get('id')} 'risks' must be a list"
    dod = plan.get("definition_of_done")
    if not isinstance(dod, list) or not dod or not all(isinstance(d, str) for d in dod):
        return False, "plan: 'definition_of_done' must be a non-empty list"
    return True, "plan: mandatory shape ok"


def _plan_core(plan: dict) -> dict:
    """Only the parts a human must re-approve when they change."""
    return {
        "goal": plan.get("goal"),
        "file_scope": plan.get("file_scope"),
        "steps": [
            {
                "id": step.get("id"),
                "agent": step.get("agent"),
                "goal": step.get("goal"),
                "done_when": step.get("done_when"),
            }
            for step in plan.get("steps") or []
        ],
    }


def _same_plan_core(left: dict | None, right: dict | None) -> bool:
    return isinstance(left, dict) and isinstance(right, dict) and left == right


def _install_approved_plan(state: AgentState, plan: dict) -> None:
    state.plan = plan
    state.plan_approved = True
    state.plan_feedback = ""
    state.plan_core = _plan_core(plan)
    state.plan_scope_files = collect_scope_files(plan)
    state.plan_write_scope_files = collect_write_scope_files(plan)
    state.inventory = plan.get("inventory")


def approve_existing_plan(state: AgentState) -> tuple[bool, str]:
    """Approve a validated plan already persisted at a HITL checkpoint."""
    if not isinstance(state.plan, dict):
        return False, "no plan available to approve"
    ok, message = validate_agent_plan(state.plan)
    if not ok:
        return False, message
    if state.require_plan_approval:
        ok, message = _mandatory_plan_shape(state.plan)
        if not ok:
            return False, message
    ok, message = validate_plan_gates(
        state.plan, state.task_type, state.project_path
    )
    if not ok:
        return False, message
    _install_approved_plan(state, state.plan)
    return True, "plan approved"


def validate_plan_gates(
    plan: dict, task_type: str, project_path: str
) -> tuple[bool, str]:
    """All deterministic plan gates before HITL Checkpoint 1."""
    steps = plan.get("steps") or []
    ok, message = validate_plan_roles(steps)
    if not ok:
        return ok, message
    ok, message = validate_coder_scope(steps)
    if not ok:
        return ok, message
    return validate_inventory(plan, task_type, project_path)
