import json

import tools.agent_runtime as runtime
from tools.agent_runtime import (
    AgentState,
    AutoApproveHitl,
    Budget,
    HitlDecision,
    ScriptedDecisionMaker,
    run_autonomous,
    validate_agent_plan,
)
from tools.pipeline import HitlPending


def _research(*args, **kwargs):
    return {
        "output": {
            "findings": [
                {"topic": "t", "finding": "root cause", "source": "app.py:1", "relevance": "high"}
            ],
            "summary": "diagnosis summary",
            "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
            "model": "researcher-model",
        },
        "attempts": 1,
        "verdict": {"pass": True, "message": "ok"},
    }


def _coding(*args, **kwargs):
    return {
        "output": {
            "proposed_changes": [
                {"file": "app.py", "action": "modify", "content": "x = 2\n"}
            ],
            "write_executed": False,
            "usage": {"prompt_tokens": 20, "completion_tokens": 10, "total_tokens": 30},
            "model": "coder-model",
        },
        "attempts": 1,
        "verdict": {"pass": True, "message": "ok"},
    }


def _coding_targeting(*files, action="create"):
    def _fake(*args, **kwargs):
        return {
            "output": {
                "proposed_changes": [{"file": f, "action": action, "content": "x = 2\n"} for f in files],
                "write_executed": False,
                "usage": {"prompt_tokens": 20, "completion_tokens": 10, "total_tokens": 30},
                "model": "coder-model",
            },
            "attempts": 1,
            "verdict": {"pass": True, "message": "ok"},
        }
    return _fake


def _actions(*items):
    return ScriptedDecisionMaker(list(items))


def _inventory(*files):
    return {"targets": [{"file": f} for f in files]}


def _plan_action():
    return {
        "thought": "plan",
        "action": "submit_plan",
        "args": {
            "plan": {
                "summary": "fix it",
                "steps": [
                    {"step": 1, "agent": "gemini", "goal": "diagnose", "detail_prompt": "d"},
                    {"step": 2, "agent": "deepseek", "goal": "fix", "detail_prompt": "f", "files": ["app.py"]},
                ],
                "inventory": _inventory("app.py"),
            }
        },
    }


def _run(tmp_path, decisions, hitl=None, budget=None):
    project = tmp_path / "project"
    project.mkdir(exist_ok=True)
    (project / "app.py").write_text("x = 1\n")
    return run_autonomous(
        user_prompt="fix the bug",
        task_type="audit",
        project_path=str(project),
        project_files=["app.py"],
        project_context={"app.py": "x = 1\n"},
        hitl=hitl or AutoApproveHitl(),
        decision_maker=_actions(*decisions),
        mock=True,
        budget=budget,
    )


def test_validate_agent_plan_accepts_minimal_plan():
    ok, message = validate_agent_plan(
        {"steps": [{"step": 1, "agent": "gemini", "goal": "diagnose"}]}
    )
    assert ok is True, message


def test_validate_agent_plan_rejects_invalid_agent():
    ok, message = validate_agent_plan(
        {"steps": [{"step": 1, "agent": "invalid_agent", "goal": "diagnose"}]}
    )
    assert ok is False
    assert "agent" in message


def test_validate_agent_plan_accepts_step_with_files_list():
    ok, message = validate_agent_plan(
        {"steps": [{"step": 1, "agent": "deepseek", "goal": "fix", "files": ["app.py"]}]}
    )
    assert ok is True, message


def test_validate_agent_plan_rejects_non_list_files():
    ok, message = validate_agent_plan(
        {"steps": [{"step": 1, "agent": "deepseek", "goal": "fix", "files": "app.py"}]}
    )
    assert ok is False
    assert "files" in message


def test_validate_agent_plan_rejects_non_string_items_in_files():
    ok, message = validate_agent_plan(
        {"steps": [{"step": 1, "agent": "deepseek", "goal": "fix", "files": [5]}]}
    )
    assert ok is False
    assert "files" in message


def test_submit_plan_with_malformed_files_is_rejected_and_leaves_plan_unapproved(tmp_path):
    decisions = [
        {
            "thought": "bad plan",
            "action": "submit_plan",
            "args": {
                "plan": {
                    "summary": "x",
                    "steps": [
                        {"step": 1, "agent": "deepseek", "goal": "fix", "detail_prompt": "f", "files": "app.py"},
                    ],
                }
            },
        },
        {"thought": "done", "action": "finish", "args": {"report": "ok", "outcome": "blocked"}},
    ]

    state = _run(tmp_path, decisions)

    assert "files" in state.history[0]["result"]["error"]
    assert state.plan_approved is False
    assert state.plan_scope_files == []


def test_full_flow_research_plan_coding_write_finish(monkeypatch, tmp_path):
    monkeypatch.setattr(runtime, "run_research_step", _research)
    monkeypatch.setattr(runtime, "run_code_step", _coding)
    decisions = [
        {"thought": "research", "action": "delegate_research", "args": {"task": "diagnose"}},
        _plan_action(),
        {"thought": "code", "action": "delegate_coding", "args": {"task": "fix"}},
        {"thought": "write", "action": "submit_changes", "args": {}},
        {"thought": "done", "action": "finish", "args": {"report": "fixed", "outcome": "solved"}},
    ]

    state = _run(tmp_path, decisions)

    assert state.status == "done"
    assert state.outcome == "solved"
    assert state.plan_approved is True
    assert state.applied_patches == [0]
    assert state.applied_files == [str((tmp_path / "project" / "app.py").resolve())]
    assert (tmp_path / "project" / "app.py").read_text() == "x = 2\n"
    assert state.final_report == "fixed"
    assert [entry["action"] for entry in state.history] == [
        "delegate_research",
        "submit_plan",
        "delegate_coding",
        "submit_changes",
        "finish",
    ]


def test_coding_before_plan_is_rejected(monkeypatch, tmp_path):
    monkeypatch.setattr(runtime, "run_research_step", _research)
    monkeypatch.setattr(runtime, "run_code_step", _coding)
    decisions = [
        {"thought": "too early", "action": "delegate_coding", "args": {"task": "fix"}},
        _plan_action(),
        {"thought": "code", "action": "delegate_coding", "args": {"task": "fix"}},
        {"thought": "write", "action": "submit_changes", "args": {}},
        {"thought": "done", "action": "finish", "args": {"report": "ok", "outcome": "solved"}},
    ]

    state = _run(tmp_path, decisions)

    assert state.history[0]["result"]["error"] == "plan_not_approved"
    assert state.applied_patches == [0]
    assert (tmp_path / "project" / "app.py").read_text() == "x = 2\n"


class _RejectPlanOnce:
    def __init__(self):
        self.plan_calls = 0

    def plan(self, plan, state):
        self.plan_calls += 1
        if self.plan_calls == 1:
            return HitlDecision(False, "please add tests")
        return HitlDecision(True)

    def write(self, changes, state):
        return HitlDecision(True)


def test_plan_rejection_feedback_reaches_orchestrator(monkeypatch, tmp_path):
    monkeypatch.setattr(runtime, "run_research_step", _research)
    monkeypatch.setattr(runtime, "run_code_step", _coding)
    decisions = [
        _plan_action(),
        {**_plan_action(), "thought": "revised plan"},
        {"thought": "code", "action": "delegate_coding", "args": {"task": "fix"}},
        {"thought": "write", "action": "submit_changes", "args": {}},
        {"thought": "done", "action": "finish", "args": {"report": "ok", "outcome": "solved"}},
    ]

    state = _run(tmp_path, decisions, hitl=_RejectPlanOnce())

    assert state.plan_rejections == 1
    assert state.history[0]["result"]["feedback"] == "please add tests"
    assert state.plan_approved is True
    assert (tmp_path / "project" / "app.py").read_text() == "x = 2\n"


class _RejectWriteOnce:
    def __init__(self):
        self.write_calls = 0

    def plan(self, plan, state):
        return HitlDecision(True)

    def write(self, changes, state):
        self.write_calls += 1
        if self.write_calls == 1:
            return HitlDecision(False, "do not touch app.py")
        return HitlDecision(True)


def test_write_rejection_does_not_write_and_can_be_resubmitted(monkeypatch, tmp_path):
    monkeypatch.setattr(runtime, "run_research_step", _research)
    monkeypatch.setattr(runtime, "run_code_step", _coding)
    decisions = [
        _plan_action(),
        {"thought": "code", "action": "delegate_coding", "args": {"task": "fix"}},
        {"thought": "write", "action": "submit_changes", "args": {}},
        {"thought": "revise", "action": "delegate_coding", "args": {"task": "fix v2"}},
        {"thought": "write again", "action": "submit_changes", "args": {}},
        {"thought": "done", "action": "finish", "args": {"report": "ok", "outcome": "solved"}},
    ]

    state = _run(tmp_path, decisions, hitl=_RejectWriteOnce())

    assert state.history[2]["result"]["written"] == []
    assert state.history[2]["result"]["feedback"] == "do not touch app.py"
    assert state.rejected_patches == [0]
    assert state.applied_patches == [1]
    assert (tmp_path / "project" / "app.py").read_text() == "x = 2\n"


def test_coding_is_blocked_while_a_patch_is_pending(monkeypatch, tmp_path):
    monkeypatch.setattr(runtime, "run_research_step", _research)
    monkeypatch.setattr(runtime, "run_code_step", _coding)
    decisions = [
        _plan_action(),
        {"thought": "code", "action": "delegate_coding", "args": {"task": "fix"}},
        {"thought": "code again", "action": "delegate_coding", "args": {"task": "fix again"}},
        {"thought": "write", "action": "submit_changes", "args": {}},
        {"thought": "done", "action": "finish", "args": {"report": "ok", "outcome": "solved"}},
    ]

    state = _run(tmp_path, decisions)

    assert state.history[2]["result"]["error"] == "pending_patch_exists"
    assert len(state.patches) == 1
    assert state.applied_patches == [0]


def test_rejected_patch_cannot_be_resubmitted_without_revision(monkeypatch, tmp_path):
    monkeypatch.setattr(runtime, "run_research_step", _research)
    monkeypatch.setattr(runtime, "run_code_step", _coding)
    decisions = [
        _plan_action(),
        {"thought": "code", "action": "delegate_coding", "args": {"task": "fix"}},
        {"thought": "write", "action": "submit_changes", "args": {}},
        {"thought": "resubmit", "action": "submit_changes", "args": {}},
        {"thought": "done", "action": "finish", "args": {"report": "ok", "outcome": "partial"}},
    ]
    hitl = _RejectWriteOnce()

    state = _run(tmp_path, decisions, hitl=hitl)

    assert state.history[3]["result"]["error"] == "no_patches"
    assert state.rejected_patches == [0]
    assert hitl.write_calls == 1
    assert state.applied_patches == []
    assert (tmp_path / "project" / "app.py").read_text() == "x = 1\n"


def test_initial_state_resume_can_submit_existing_patch(monkeypatch, tmp_path):
    monkeypatch.setattr(runtime, "run_code_step", _coding)
    project = tmp_path / "project"
    project.mkdir()
    (project / "app.py").write_text("x = 1\n")
    state = runtime.AgentState(
        user_prompt="fix",
        task_type="audit",
        project_path=str(project),
        project_files=["app.py"],
        project_context={"app.py": "x = 1\n"},
        plan={"summary": "p", "steps": [{"step": 1, "agent": "deepseek", "goal": "fix"}]},
        plan_approved=True,
        patches=[{"task": "fix", "changes": [{"file": "app.py", "action": "modify", "content": "x = 2\n"}]}],
    )
    decisions = [
        {"thought": "submit", "action": "submit_changes", "args": {}},
        {"thought": "done", "action": "finish", "args": {"report": "ok", "outcome": "solved"}},
    ]

    result = run_autonomous(
        user_prompt="fix",
        task_type="audit",
        project_path=str(project),
        project_files=["app.py"],
        project_context={"app.py": "x = 1\n"},
        hitl=AutoApproveHitl(),
        decision_maker=_actions(*decisions),
        mock=True,
        initial_state=state,
    )

    assert result.applied_patches == [0]
    assert (project / "app.py").read_text() == "x = 2\n"


def test_agent_call_budget_stops_run(monkeypatch, tmp_path):
    monkeypatch.setattr(runtime, "run_research_step", _research)
    decisions = [
        {"thought": "r1", "action": "delegate_research", "args": {"task": "one"}},
        {"thought": "r2", "action": "delegate_research", "args": {"task": "two"}},
    ]

    state = _run(
        tmp_path,
        decisions,
        budget=Budget(max_agent_calls=1, max_iterations=10, max_identical_actions=10),
    )

    assert state.status == "budget_exceeded"
    assert "max_agent_calls" in state.final_report
    assert len(state.history) == 1


def test_repeated_identical_action_stops_run(monkeypatch, tmp_path):
    monkeypatch.setattr(runtime, "run_research_step", _research)
    action = {"thought": "same", "action": "delegate_research", "args": {"task": "same"}}
    decisions = [dict(action), dict(action), dict(action)]

    state = _run(
        tmp_path,
        decisions,
        budget=Budget(max_agent_calls=10, max_iterations=10, max_identical_actions=1),
    )

    assert state.status == "aborted"
    assert "repeated identical action" in state.abort_reason
    assert len(state.history) == 1


def test_finish_requires_report():
    from tools.agent_runtime import AgentState, _execute_action

    state = AgentState(
        user_prompt="x",
        task_type="audit",
        project_path="/tmp/project",
        project_files=[],
        project_context={},
        require_plan_approval=False,
    )
    result = _execute_action(
        state,
        {"action": "finish", "args": {}},
        AutoApproveHitl(),
        mock=True,
    )
    assert "report" in result["error"]


def test_real_run_blocks_everything_but_plan_before_human_approval(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    (project / "app.py").write_text("x = 1\n")
    state = AgentState(
        user_prompt="fix the bug",
        task_type="audit",
        project_path=str(project),
        project_files=["app.py"],
        project_context={"app.py": "x = 1\n"},
        require_plan_approval=True,
    )

    for action in (
        {"thought": "research too early", "action": "delegate_research", "args": {"task": "x"}},
        {"thought": "mcp too early", "action": "call_mcp_tool", "args": {}},
        {"thought": "finish too early", "action": "finish", "args": {"report": "x", "outcome": "partial"}},
    ):
        result = runtime._execute_action(state, action, AutoApproveHitl(), mock=False)
        assert result["error"] == "first_action_must_be_submit_plan"

    result = runtime._execute_action(
        state,
        {"action": "submit_plan", "args": {"plan": _mandatory_plan()}},
        AutoApproveHitl(),
        mock=False,
    )

    assert result["plan_approved"] is True
    assert state.plan_approved is True


def _mandatory_plan():
    return {
        "goal": "fix the bug",
        "baseline": "app is broken",
        "file_scope": {"read": ["app.py"], "write": ["app.py"]},
        "steps": [
            {
                "id": "S1",
                "agent": "gemini",
                "goal": "diagnose",
                "detail_prompt": "d",
                "files": ["app.py"],
                "depends_on": [],
                "risks": [],
                "done_when": "cause found",
            },
            {
                "id": "S2",
                "agent": "deepseek",
                "goal": "fix",
                "detail_prompt": "f",
                "files": ["app.py"],
                "depends_on": ["S1"],
                "risks": [],
                "done_when": "app works",
            },
        ],
        "definition_of_done": ["tests pass"],
        "inventory": {"targets": [{"file": "app.py"}]},
    }


def test_real_plan_shape_rejects_missing_mandatory_fields(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    (project / "app.py").write_text("x = 1\n")
    state = AgentState(
        user_prompt="fix the bug",
        task_type="audit",
        project_path=str(project),
        project_files=["app.py"],
        project_context={"app.py": "x = 1\n"},
        require_plan_approval=True,
    )
    incomplete = _mandatory_plan()
    incomplete.pop("goal")
    result = runtime._execute_action(
        state,
        {"action": "submit_plan", "args": {"plan": incomplete}},
        AutoApproveHitl(),
        mock=False,
    )

    assert "goal" in result["error"]


def test_real_plan_change_control_reapproves_only_core_changes(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    (project / "app.py").write_text("x = 1\n")
    state = AgentState(
        user_prompt="fix the bug",
        task_type="audit",
        project_path=str(project),
        project_files=["app.py"],
        project_context={"app.py": "x = 1\n"},
        require_plan_approval=True,
    )

    class CountingHitl(AutoApproveHitl):
        def __init__(self):
            self.plan_calls = 0

        def plan(self, plan, state):
            self.plan_calls += 1
            return HitlDecision(approved=True)

    hitl = CountingHitl()
    plan = _mandatory_plan()
    first = runtime._execute_action(
        state, {"action": "submit_plan", "args": {"plan": plan}}, hitl, mock=False
    )
    assert first["plan_approved"] is True
    assert hitl.plan_calls == 1

    detail_only = json.loads(json.dumps(plan))
    detail_only["steps"][0]["detail_prompt"] = "refined execution detail"
    second = runtime._execute_action(
        state,
        {"action": "submit_plan", "args": {"plan": detail_only}},
        hitl,
        mock=False,
    )
    assert second["plan_approved"] is True
    assert second["plan_change"] == "execution_details_only"
    assert hitl.plan_calls == 1

    core_change = json.loads(json.dumps(plan))
    core_change["goal"] = "different goal"
    third = runtime._execute_action(
        state,
        {"action": "submit_plan", "args": {"plan": core_change}},
        hitl,
        mock=False,
    )
    assert third["plan_approved"] is True
    assert hitl.plan_calls == 2


def test_context_for_loads_newly_requested_files(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    (project / "a.py").write_text("a = 1\n")
    (project / "b.py").write_text("b = 2\n")
    state = runtime.AgentState(
        user_prompt="x",
        task_type="audit",
        project_path=str(project),
        project_files=["a.py"],
        project_context={"a.py": "a = 1\n"},
    )

    context = runtime._context_for(state, ["a.py", "b.py"])

    assert context == {"a.py": "a = 1\n", "b.py": "b = 2\n"}


def test_from_dict_sanitizes_redacted_usage():
    state = runtime.AgentState.from_dict(
        {
            "user_prompt": "x",
            "task_type": "audit",
            "project_path": "/tmp",
            "project_files": [],
            "usage_records": [
                {
                    "provider": "deepseek",
                    "model": "m",
                    "usage": {"prompt_tokens": "<redacted>", "completion_tokens": 5},
                }
            ],
        },
        {},
    )

    assert state.usage_records[0]["usage"]["prompt_tokens"] == 0
    assert state.usage_records[0]["usage"]["completion_tokens"] == 5


def test_repeated_failed_self_assessment_escalates_for_human_review(tmp_path):
    decisions = [
        {
            "thought": "r1",
            "assessment": {"pass": False, "reason": "Gemini and DeepSeek disagree on root cause"},
            "action": "delegate_research",
            "args": {"task": "one"},
        },
        {
            "thought": "r2",
            "assessment": {"pass": False, "reason": "still unresolved"},
            "action": "delegate_research",
            "args": {"task": "two"},
        },
        {
            "thought": "r3",
            "assessment": {"pass": False, "reason": "still unresolved"},
            "action": "delegate_research",
            "args": {"task": "three"},
        },
    ]

    state = _run(
        tmp_path,
        decisions,
        budget=Budget(max_agent_calls=10, max_iterations=10, max_identical_actions=10, max_failed_assessments=2),
    )

    assert state.status == "aborted"
    assert "failed self-assessment" in state.abort_reason
    assert "still unresolved" in state.abort_reason
    assert len(state.history) == 2


def test_missing_assessment_breaks_the_failed_assessment_streak(tmp_path):
    decisions = [
        {
            "thought": "r1",
            "assessment": {"pass": False, "reason": "x"},
            "action": "delegate_research",
            "args": {"task": "one"},
        },
        {"thought": "r2", "action": "delegate_research", "args": {"task": "two"}},  # no assessment at all
        {
            "thought": "r3",
            "assessment": {"pass": False, "reason": "y"},
            "action": "delegate_research",
            "args": {"task": "three"},
        },
        {"thought": "done", "action": "finish", "args": {"report": "ok", "outcome": "partial"}},
    ]

    state = _run(
        tmp_path,
        decisions,
        budget=Budget(max_agent_calls=10, max_iterations=10, max_identical_actions=10, max_failed_assessments=2),
    )

    assert state.status == "done"  # the missing assessment in r2 reset the streak, so 2 never accumulated


def _state_with_two_patches(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    (project / "app.py").write_text("x = 1\n")
    return runtime.AgentState(
        user_prompt="fix",
        task_type="audit",
        project_path=str(project),
        project_files=["app.py"],
        project_context={"app.py": "x = 1\n"},
        repo_files=["app.py"],
        plan={"summary": "p", "steps": [{"step": 1, "agent": "deepseek", "goal": "fix"}]},
        plan_approved=True,
        patches=[
            {"task": "fix 1", "changes": [{"file": "app.py", "action": "modify", "content": "x = 2\n"}]},
            {"task": "fix 2", "changes": [{"file": "app.py", "action": "modify", "content": "x = 3\n"}]},
        ],
    )


def test_multiple_pending_patches_require_explicit_index(tmp_path):
    state = _state_with_two_patches(tmp_path)
    decisions = [
        {"thought": "ambiguous", "action": "submit_changes", "args": {}},
        {"thought": "choose", "action": "submit_changes", "args": {"patch_index": 1}},
        {"thought": "done", "action": "finish", "args": {"report": "ok", "outcome": "solved"}},
    ]

    result = run_autonomous(
        user_prompt="fix",
        task_type="audit",
        project_path=state.project_path,
        project_files=["app.py"],
        project_context={"app.py": "x = 1\n"},
        hitl=AutoApproveHitl(),
        decision_maker=_actions(*decisions),
        mock=True,
        initial_state=state,
    )

    assert result.history[0]["result"]["error"] == "multiple_pending_patches"
    assert result.applied_patches == [1]
    assert (tmp_path / "project" / "app.py").read_text() == "x = 3\n"


def test_discard_patch_unblocks_selection(tmp_path):
    state = _state_with_two_patches(tmp_path)
    decisions = [
        {"thought": "discard duplicate", "action": "discard_patch", "args": {"patch_index": 0, "reason": "duplicate"}},
        {"thought": "submit remaining", "action": "submit_changes", "args": {}},
        {"thought": "done", "action": "finish", "args": {"report": "ok", "outcome": "solved"}},
    ]

    result = run_autonomous(
        user_prompt="fix",
        task_type="audit",
        project_path=state.project_path,
        project_files=["app.py"],
        project_context={"app.py": "x = 1\n"},
        hitl=AutoApproveHitl(),
        decision_maker=_actions(*decisions),
        mock=True,
        initial_state=state,
    )

    assert result.rejected_patches == [0]
    assert result.applied_patches == [1]
    assert (tmp_path / "project" / "app.py").read_text() == "x = 3\n"


def test_discard_patch_twice_reports_already_rejected(tmp_path):
    state = _state_with_two_patches(tmp_path)
    decisions = [
        {"thought": "discard", "action": "discard_patch", "args": {"patch_index": 0}},
        {"thought": "discard again", "action": "discard_patch", "args": {"patch_index": 0}},
        {"thought": "submit remaining", "action": "submit_changes", "args": {}},
        {"thought": "done", "action": "finish", "args": {"report": "ok", "outcome": "solved"}},
    ]

    result = run_autonomous(
        user_prompt="fix",
        task_type="audit",
        project_path=state.project_path,
        project_files=["app.py"],
        project_context={"app.py": "x = 1\n"},
        hitl=AutoApproveHitl(),
        decision_maker=_actions(*decisions),
        mock=True,
        initial_state=state,
    )

    assert result.history[1]["result"]["error"] == "patch_already_rejected"
    assert result.applied_patches == [1]


def test_search_files_finds_matches_without_touching_agent_call_budget(tmp_path):
    # max_agent_calls=1 would stop after a single delegate_research/delegate_coding call;
    # two search_files calls must not trip it, since neither is a delegation.
    decisions = [
        {"thought": "look1", "action": "search_files", "args": {"query": "x ="}},
        {"thought": "look2", "action": "search_files", "args": {"query": "def"}},
        {"thought": "done", "action": "finish", "args": {"report": "ok", "outcome": "solved"}},
    ]

    state = _run(
        tmp_path,
        decisions,
        budget=Budget(max_agent_calls=1, max_iterations=10, max_identical_actions=10),
    )

    assert state.status == "done"
    assert state.history[0]["result"]["match_count"] == 1


def test_search_files_requires_non_empty_query(tmp_path):
    decisions = [
        {"thought": "bad", "action": "search_files", "args": {}},
        {"thought": "done", "action": "finish", "args": {"report": "ok", "outcome": "solved"}},
    ]

    state = _run(tmp_path, decisions)

    assert "query" in state.history[0]["result"]["error"]


def test_delegate_coding_blocked_when_coder_output_targets_file_outside_plan_scope(monkeypatch, tmp_path):
    # The model can request narrow args.files and still have the coder propose
    # a change elsewhere; the guard must judge what was actually proposed, not
    # what was requested. This also proves the guard isn't bypassable under
    # --yes (AutoApproveHitl): there's no human in this loop to catch it either.
    monkeypatch.setattr(runtime, "run_code_step", _coding_targeting("other.py"))
    decisions = [
        {
            "thought": "plan",
            "action": "submit_plan",
            "args": {
                "plan": {
                    "summary": "fix app.py only",
                    "steps": [
                        {"step": 1, "agent": "deepseek", "goal": "fix", "detail_prompt": "f", "files": ["app.py"]},
                    ],
                    "inventory": _inventory("app.py"),
                }
            },
        },
        {"thought": "code", "action": "delegate_coding", "args": {"task": "fix", "files": ["app.py"]}},
        {"thought": "done", "action": "finish", "args": {"report": "blocked", "outcome": "blocked"}},
    ]

    state = _run(tmp_path, decisions, hitl=AutoApproveHitl())

    assert state.history[1]["result"]["error"] == "scope_expansion_blocked"
    assert state.history[1]["result"]["files_outside_plan"] == ["other.py"]
    assert state.patches == []


def test_delegate_coding_allowed_within_approved_plan_scope(monkeypatch, tmp_path):
    monkeypatch.setattr(runtime, "run_code_step", _coding)
    decisions = [
        {
            "thought": "plan",
            "action": "submit_plan",
            "args": {
                "plan": {
                    "summary": "fix app.py",
                    "steps": [
                        {"step": 1, "agent": "deepseek", "goal": "fix", "detail_prompt": "f", "files": ["app.py"]},
                    ],
                    "inventory": _inventory("app.py"),
                }
            },
        },
        {"thought": "code", "action": "delegate_coding", "args": {"task": "fix", "files": ["app.py"]}},
        {"thought": "write", "action": "submit_changes", "args": {}},
        {"thought": "done", "action": "finish", "args": {"report": "ok", "outcome": "solved"}},
    ]

    state = _run(tmp_path, decisions)

    assert "error" not in state.history[1]["result"]
    assert state.applied_patches == [0]


def test_resubmitting_plan_with_wider_scope_lifts_the_block(monkeypatch, tmp_path):
    # The coder always proposes other.py: outside the narrow v1 scope (blocked),
    # inside the widened v2 scope (allowed) — isolates the scope check itself.
    monkeypatch.setattr(runtime, "run_code_step", _coding_targeting("other.py"))
    decisions = [
        {
            "thought": "plan v1",
            "action": "submit_plan",
            "args": {
                "plan": {
                    "summary": "fix app.py only",
                    "steps": [
                        {"step": 1, "agent": "deepseek", "goal": "fix", "detail_prompt": "f", "files": ["app.py"]},
                    ],
                    "inventory": _inventory("app.py"),
                }
            },
        },
        {
            "thought": "scope creep",
            "action": "delegate_coding",
            "args": {"task": "fix", "files": ["app.py", "other.py"]},
        },
        {
            "thought": "plan v2",
            "action": "submit_plan",
            "args": {
                "plan": {
                    "summary": "fix app.py and other.py",
                    "steps": [
                        {
                            "step": 1,
                            "agent": "deepseek",
                            "goal": "fix",
                            "detail_prompt": "f",
                            "files": ["app.py", "other.py"],
                        },
                    ],
                    "inventory": _inventory("app.py", "other.py"),
                }
            },
        },
        {"thought": "code", "action": "delegate_coding", "args": {"task": "fix", "files": ["app.py", "other.py"]}},
        {"thought": "write", "action": "submit_changes", "args": {}},
        {"thought": "done", "action": "finish", "args": {"report": "ok", "outcome": "solved"}},
    ]

    state = _run(tmp_path, decisions)

    assert state.history[1]["result"]["error"] == "scope_expansion_blocked"
    assert "error" not in state.history[3]["result"]
    assert state.applied_patches == [0]


def test_plan_scope_is_the_union_of_files_across_all_steps(monkeypatch, tmp_path):
    # Coder output targets b.py, declared only on step 2 — proves the union
    # across all steps is what's enforced, not just the first step's files.
    monkeypatch.setattr(runtime, "run_code_step", _coding_targeting("b.py"))
    decisions = [
        {
            "thought": "plan",
            "action": "submit_plan",
            "args": {
                "plan": {
                    "summary": "two steps, one without declared files",
                    "steps": [
                        {"step": 1, "agent": "gemini", "goal": "research", "detail_prompt": "r"},
                        {
                            "step": 2,
                            "agent": "deepseek",
                            "goal": "fix",
                            "detail_prompt": "f",
                            "files": ["a.py", "b.py"],
                        },
                    ],
                    "inventory": _inventory("a.py", "b.py"),
                }
            },
        },
        {"thought": "code", "action": "delegate_coding", "args": {"task": "fix", "files": ["b.py"]}},
        {"thought": "done", "action": "finish", "args": {"report": "ok", "outcome": "solved"}},
    ]

    state = _run(tmp_path, decisions)

    assert "error" not in state.history[1]["result"]


def test_delegate_research_is_not_restricted_by_plan_scope(monkeypatch, tmp_path):
    monkeypatch.setattr(runtime, "run_research_step", _research)
    decisions = [
        {
            "thought": "plan",
            "action": "submit_plan",
            "args": {
                "plan": {
                    "summary": "fix app.py only",
                    "steps": [
                        {"step": 1, "agent": "deepseek", "goal": "fix", "detail_prompt": "f", "files": ["app.py"]},
                    ],
                    "inventory": _inventory("app.py"),
                }
            },
        },
        {
            "thought": "look elsewhere",
            "action": "delegate_research",
            "args": {"task": "investigate", "files": ["unrelated.py"]},
        },
        {"thought": "done", "action": "finish", "args": {"report": "ok", "outcome": "solved"}},
    ]

    state = _run(tmp_path, decisions)

    assert "error" not in state.history[1]["result"]


def test_resumed_session_without_plan_scope_files_leaves_guard_inactive(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    (project / "app.py").write_text("x = 1\n")
    state = runtime.AgentState.from_dict(
        {
            "user_prompt": "fix",
            "task_type": "audit",
            "project_path": str(project),
            "project_files": ["app.py"],
            "plan": {"summary": "p", "steps": [{"step": 1, "agent": "deepseek", "goal": "fix"}]},
            "plan_approved": True,
            # no "plan_scope_files" key at all — simulates a session JSON from before this plan
        },
        {"app.py": "x = 1\n"},
    )

    assert state.plan_scope_files == []


def test_call_mcp_tool_is_policy_checked_and_recorded(monkeypatch, tmp_path):
    monkeypatch.setattr(
        runtime,
        "call_mcp_tool",
        lambda server, tool, arguments: {"tool": tool, "result": "readonly result"},
    )
    project = tmp_path / "project"
    project.mkdir()
    (project / "app.py").write_text("x = 1\n")
    state = AgentState(
        user_prompt="collect db data",
        task_type="audit",
        project_path=str(project),
        project_files=["app.py"],
        project_context={"app.py": "x = 1\n"},
        mcp_config={
            "servers": {
                "pg": {"command": "postgres-mcp", "args": ["--access-mode=restricted"]}
            },
            "policy": {"orchestrator": {"pg": ["execute_sql"]}},
        },
    )
    decisions = ScriptedDecisionMaker(
        [
            {
                "thought": "query db",
                "action": "call_mcp_tool",
                "args": {"server": "pg", "tool": "execute_sql", "arguments": {"sql": "select 1"}},
            },
            {"thought": "done", "action": "finish", "args": {"report": "ok", "outcome": "solved"}},
        ]
    )

    final = run_autonomous(
        user_prompt="collect db data",
        task_type="audit",
        project_path=str(project),
        project_files=["app.py"],
        project_context={"app.py": "x = 1\n"},
        hitl=AutoApproveHitl(),
        decision_maker=decisions,
        mock=True,
        initial_state=state,
    )

    assert "error" not in final.history[0]["result"]
    assert final.history[0]["result"]["server"] == "pg"
    assert final.history[0]["result"]["tool"] == "execute_sql"
    assert final.mcp_tool_results[0]["result"] == "readonly result"


def test_decision_prompt_lists_allowed_mcp_servers_and_tools(tmp_path):
    state = AgentState(
        user_prompt="query postgres",
        task_type="audit",
        project_path=str(tmp_path),
        project_files=[],
        project_context={},
        project_dossier={"AGENTS.md": "flow_drift liegt in KnifeGate.pm"},
        mcp_config={
            "servers": {
                "postgres": {
                    "command": "/root/postgres-mcp-server/.venv/bin/python",
                    "args": ["/root/postgres-mcp-server/server.py"],
                }
            },
            "policy": {
                "orchestrator": {
                    "postgres": ["list_tables", "run_readonly_query"],
                }
            },
        },
    )

    prompt = runtime._decision_prompt(state, Budget())

    assert "MCP-SERVER (ORCHESTRATOR):" in prompt
    assert "- postgres: list_tables, run_readonly_query" in prompt
    assert "Gesamtplan ist verbindlich" in prompt
    assert "flow_drift liegt in KnifeGate.pm" in prompt


def test_decision_prompt_shows_mcp_tool_argument_schema(tmp_path):
    state = AgentState(
        user_prompt="query postgres",
        task_type="audit",
        project_path=str(tmp_path),
        project_files=[],
        project_context={},
        mcp_config={
            "servers": {"postgres": {"command": "postgres-mcp"}},
            "policy": {"orchestrator": {"postgres": ["run_readonly_query"]}},
        },
        mcp_tool_specs=[
            {
                "server": "postgres",
                "name": "run_readonly_query",
                "description": "read-only sql",
                "input_schema": {
                    "type": "object",
                    "properties": {"sql": {"type": "string"}},
                },
            }
        ],
    )

    prompt = runtime._decision_prompt(state, Budget())

    assert "postgres.run_readonly_query: read-only sql arguments=" in prompt
    assert '"sql"' in prompt


def test_call_mcp_tool_denies_tool_not_in_policy(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    (project / "app.py").write_text("x = 1\n")
    state = AgentState(
        user_prompt="collect db data",
        task_type="audit",
        project_path=str(project),
        project_files=["app.py"],
        project_context={"app.py": "x = 1\n"},
        mcp_config={
            "servers": {
                "pg": {"command": "postgres-mcp", "args": ["--access-mode=restricted"]}
            },
            "policy": {"orchestrator": {"pg": ["list_schemas"]}},
        },
    )
    decisions = ScriptedDecisionMaker(
        [
            {
                "thought": "query db",
                "action": "call_mcp_tool",
                "args": {"server": "pg", "tool": "execute_sql", "arguments": {"sql": "select 1"}},
            },
            {"thought": "done", "action": "finish", "args": {"report": "ok", "outcome": "blocked"}},
        ]
    )

    final = run_autonomous(
        user_prompt="collect db data",
        task_type="audit",
        project_path=str(project),
        project_files=["app.py"],
        project_context={"app.py": "x = 1\n"},
        hitl=AutoApproveHitl(),
        decision_maker=decisions,
        mock=True,
        initial_state=state,
    )

    assert final.history[0]["result"]["error"] == "mcp_policy_denied"


def test_research_escalation_payload_is_preserved_in_history(monkeypatch, tmp_path):
    def raise_hitl(*args, **kwargs):
        raise HitlPending(
            "research_escalation",
            {"last_output": {"findings": [], "summary": "", "error": "bad"}, "verdict": "missing summary"},
        )

    monkeypatch.setattr(runtime, "run_research_step", raise_hitl)
    decisions = [
        {"thought": "research", "action": "delegate_research", "args": {"task": "diagnose"}},
        {"thought": "done", "action": "finish", "args": {"report": "blocked", "outcome": "blocked"}},
    ]

    final = _run(tmp_path, decisions)

    assert final.history[0]["result"]["error"] == "hitl_pending"
    assert final.history[0]["result"]["checkpoint"] == "research_escalation"
    assert final.history[0]["result"]["payload"]["last_output"]["error"] == "bad"


def test_finish_solved_blocked_until_all_write_scope_files_applied(monkeypatch, tmp_path):
    # The plan promises app.py AND gui.py, but the coder only delivers app.py.
    # finish: solved must be rejected; finish: partial is then allowed.
    monkeypatch.setattr(runtime, "run_code_step", _coding_targeting("app.py"))
    decisions = [
        {
            "thought": "plan",
            "action": "submit_plan",
            "args": {
                "plan": {
                    "summary": "two files promised, one delivered",
                    "steps": [
                        {
                            "step": 1,
                            "agent": "deepseek",
                            "goal": "fix",
                            "detail_prompt": "f",
                            "files": ["app.py", "gui.py"],
                        },
                    ],
                    "inventory": _inventory("app.py", "gui.py"),
                }
            },
        },
        {"thought": "code", "action": "delegate_coding", "args": {"task": "fix", "files": ["app.py", "gui.py"]}},
        {"thought": "write", "action": "submit_changes", "args": {}},
        {"thought": "premature", "action": "finish", "args": {"report": "done", "outcome": "solved"}},
        {"thought": "honest", "action": "finish", "args": {"report": "done partially", "outcome": "partial"}},
    ]

    state = _run(tmp_path, decisions)

    solved = state.history[3]["result"]
    assert solved["error"].startswith("definition_of_done")
    assert "gui.py" in solved["missing_files"]
    assert state.status == "done"
    assert state.outcome == "partial"


def test_finish_requires_all_plan_steps_completed(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    (project / "app.py").write_text("x = 1\n")
    state = AgentState(
        user_prompt="fix the bug",
        task_type="audit",
        project_path=str(project),
        project_files=["app.py"],
        project_context={"app.py": "x = 1\n"},
        require_plan_approval=False,
    )
    state.plan = {
        "steps": [
            {"id": "S1", "agent": "gemini", "goal": "diagnose", "done_when": "cause found"},
            {"id": "S2", "agent": "deepseek", "goal": "fix", "done_when": "app works"},
        ]
    }
    state.plan_approved = True
    state.plan_scope_files = ["app.py"]
    state.plan_write_scope_files = ["app.py"]
    state.applied_files = ["app.py"]

    blocked = runtime._execute_action(
        state,
        {"action": "finish", "args": {"report": "done", "outcome": "partial"}},
        AutoApproveHitl(),
        mock=False,
    )

    assert blocked["error"] == "plan_steps_incomplete"
    assert set(blocked["missing_steps"]) == {"S1", "S2"}

    for step_id in ("S1", "S2"):
        runtime._execute_action(
            state,
            {"action": "complete_step", "args": {"step_id": step_id, "evidence": "ok"}},
            AutoApproveHitl(),
            mock=False,
        )

    done = runtime._execute_action(
        state,
        {"action": "finish", "args": {"report": "done", "outcome": "partial"}},
        AutoApproveHitl(),
        mock=False,
    )

    assert done.get("finished") is True
    assert state.outcome == "partial"
