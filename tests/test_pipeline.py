import pytest

import config
import tools.pipeline as pipeline_module
from tools.pipeline import (
    HitlPending,
    execute_write,
    run_code_step,
    run_pipeline,
    run_research_step,
    verify_code_contract,
    verify_research_contract,
)


# --- contract checkers -------------------------------------------------

def test_verify_research_contract_accepts_well_shaped_output():
    ok, _ = verify_research_contract({"findings": [{"topic": "a", "finding": "b", "source": "c", "relevance": "d"}], "summary": "s"})
    assert ok is True


def test_verify_research_contract_rejects_missing_summary():
    ok, message = verify_research_contract({"findings": []})
    assert ok is False
    assert "summary" in message


def test_verify_code_contract_accepts_well_shaped_output(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    output = {
        "proposed_changes": [
            {"file": str(project / "a.py"), "action": "modify", "content": "x = 1\n"}
        ],
        "write_executed": False,
    }
    ok, _ = verify_code_contract(output, str(project))
    assert ok is True


def test_verify_code_contract_rejects_path_escaping_project(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    output = {
        "proposed_changes": [
            {"file": str(tmp_path / "outside.py"), "action": "modify", "content": "x = 1\n"}
        ],
        "write_executed": False,
    }
    ok, message = verify_code_contract(output, str(project))
    assert ok is False
    assert "escapes" in message.lower() or "outside" in message.lower()


def test_verify_code_contract_rejects_invalid_syntax(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    output = {
        "proposed_changes": [
            {"file": str(project / "a.py"), "action": "modify", "content": "def broken(\n"}
        ],
        "write_executed": False,
    }
    ok, message = verify_code_contract(output, str(project))
    assert ok is False


def test_verify_code_contract_accepts_project_relative_path(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    output = {
        "proposed_changes": [
            {"file": "app/a.py", "action": "modify", "content": "x = 1\n"}
        ],
        "write_executed": False,
    }

    ok, message = verify_code_contract(output, str(project))

    assert ok is True, message


def test_verify_code_contract_rejects_diff_content(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    output = {
        "proposed_changes": [
            {
                "file": "app/a.py",
                "action": "modify",
                "content": "--- a/app/a.py\n+++ b/app/a.py\n@@ -1 +1 @@\n-x = 1\n+x = 2\n",
            }
        ],
        "write_executed": False,
    }

    ok, message = verify_code_contract(output, str(project))

    assert ok is False
    assert "diff" in message


def test_verify_code_contract_rejects_missing_content(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    output = {
        "proposed_changes": [{"file": "app/a.py", "action": "modify"}],
        "write_executed": False,
    }

    ok, message = verify_code_contract(output, str(project))

    assert ok is False
    assert "content" in message


def test_verify_code_contract_rejects_legacy_diff_or_content(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    output = {
        "proposed_changes": [
            {"file": "app/a.py", "action": "modify", "diff_or_content": "x = 1\n"}
        ],
        "write_executed": False,
    }

    ok, message = verify_code_contract(output, str(project))

    assert ok is False
    assert "content" in message


def test_verify_code_contract_flags_large_rewrite_of_existing_file(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    (project / "a.py").write_text("\n".join(f"line_{i} = {i}" for i in range(20)) + "\n")
    output = {
        "proposed_changes": [
            {
                "file": "a.py",
                "action": "modify",
                "content": "\n".join(f"different_{i} = {i * 2}" for i in range(20)) + "\n",
            }
        ],
        "write_executed": False,
    }

    ok, message = verify_code_contract(output, str(project))

    assert ok is True
    assert "note:" in message
    assert "a.py" in message


def test_verify_code_contract_does_not_flag_small_targeted_edit(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    lines = [f"line_{i} = {i}" for i in range(20)]
    (project / "a.py").write_text("\n".join(lines) + "\n")
    lines[0] = "line_0 = 999"
    output = {
        "proposed_changes": [
            {"file": "a.py", "action": "modify", "content": "\n".join(lines) + "\n"}
        ],
        "write_executed": False,
    }

    ok, message = verify_code_contract(output, str(project))

    assert ok is True
    assert "note:" not in message


def test_verify_code_contract_does_not_flag_newly_created_files(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    output = {
        "proposed_changes": [
            {"file": "new.py", "action": "create", "content": "x = 1\n" * 20}
        ],
        "write_executed": False,
    }

    ok, message = verify_code_contract(output, str(project))

    assert ok is True
    assert "note:" not in message


# --- retry logic ---------------------------------------------------------

def test_run_research_step_succeeds_first_try_in_mock_mode():
    result = run_research_step("Suche Best Practices", ["app.py"], "audit", mock=True)
    assert result["attempts"] == 1
    assert result["verdict"]["pass"] is True


def test_run_research_step_retries_once_then_succeeds(monkeypatch):
    calls = []

    def flaky_call_researcher(detail_prompt, project_files, task_type, project_context=None, mock=False):
        calls.append(detail_prompt)
        if len(calls) == 1:
            return {"findings": []}  # missing summary -> contract fail
        return {"findings": [], "summary": "ok on retry"}

    monkeypatch.setattr(pipeline_module, "call_researcher", flaky_call_researcher)

    result = run_research_step("Suche Best Practices", ["app.py"], "audit", mock=True)

    assert result["attempts"] == 2
    assert "FEEDBACK ZUM VORHERIGEN VERSUCH" in calls[1]


def test_run_research_step_escalates_to_hitl_after_exhausting_retries(monkeypatch):
    monkeypatch.setattr(pipeline_module, "call_researcher", lambda *a, **kw: {"findings": []})

    with pytest.raises(HitlPending) as exc_info:
        run_research_step("Suche Best Practices", ["app.py"], "audit", mock=True)

    assert exc_info.value.checkpoint == "research_escalation"


def test_run_code_step_escalates_when_proposed_path_always_escapes(monkeypatch, tmp_path):
    project = tmp_path / "project"
    project.mkdir()

    def always_escaping(detail_prompt, research_findings, project_files, project_path, project_context=None, mock=False):
        return {"proposed_changes": [{"file": str(tmp_path / "evil.py"), "action": "create", "content": "x=1\n"}], "write_executed": False}

    monkeypatch.setattr(pipeline_module, "call_deepseek", always_escaping)

    with pytest.raises(HitlPending) as exc_info:
        run_code_step("Fixe etwas", {"summary": "n/a"}, ["app.py"], str(project), mock=True)

    assert exc_info.value.checkpoint == "code_escalation"


def test_run_code_step_escalates_to_hitl_when_worker_raises(monkeypatch, tmp_path):
    project = tmp_path / "project"
    project.mkdir()

    def boom(*args, **kwargs):
        raise RuntimeError("api down")

    monkeypatch.setattr(pipeline_module, "call_deepseek", boom)

    with pytest.raises(HitlPending) as exc_info:
        run_code_step("Fixe etwas", {"summary": "n/a"}, ["app.py"], str(project), mock=False)

    assert exc_info.value.checkpoint == "code_escalation"
    assert "api down" in exc_info.value.payload["verdict"]
    assert exc_info.value.payload["attempts"] == 2


# --- HITL gates -----------------------------------------------------------

def test_run_pipeline_blocks_until_plan_approved(tmp_path):
    project = tmp_path / "project"
    project.mkdir()

    with pytest.raises(HitlPending) as exc_info:
        run_pipeline(
            user_prompt="Audit das Projekt",
            task_type="audit",
            project_path=str(project),
            project_files=["app.py"],
            plan_approved=False,
            mock=True,
        )

    assert exc_info.value.checkpoint == "plan"


def test_run_pipeline_runs_research_and_code_once_plan_approved(tmp_path):
    project = tmp_path / "project"
    project.mkdir()

    result = run_pipeline(
        user_prompt="Audit das Projekt",
        task_type="audit",
        project_path=str(project),
        project_files=["app.py"],
        plan_approved=True,
        mock=True,
    )

    assert result["research"]["output"]["summary"]
    assert result["code"]["output"]["write_executed"] is False
    assert not (project / "app.py").exists()  # no write without checkpoint 2


def test_run_pipeline_returns_usage_records_for_cost_tracking(tmp_path):
    from tools.cost_tracker import accumulate

    project = tmp_path / "project"
    project.mkdir()

    result = run_pipeline(
        user_prompt="Audit das Projekt",
        task_type="audit",
        project_path=str(project),
        project_files=["app.py"],
        plan_approved=True,
        mock=True,
    )

    assert result["usage_records"] == [
        {
            "provider": config.researcher_provider(),
            "model": config.researcher_model_for("audit"),
            "usage": result["research"]["output"]["usage"],
        },
        {
            "provider": "deepseek",
            "model": config.DEEPSEEK_MODEL,
            "usage": result["code"]["output"]["usage"],
        },
    ]
    accumulate(result["usage_records"])  # must not raise


def test_run_pipeline_passes_file_contents_to_both_workers(monkeypatch, tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    (project / "app.py").write_text("secret = 1\n")
    seen = {}

    def fake_researcher(detail_prompt, project_files, task_type, project_context=None, mock=False):
        seen["researcher"] = project_context
        return {"findings": [], "summary": "ok", "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}}

    def fake_deepseek(detail_prompt, research_findings, project_files, project_path, project_context=None, mock=False):
        seen["deepseek"] = project_context
        return {
            "proposed_changes": [
                {"file": "app.py", "action": "modify", "content": "secret = 2\n"}
            ],
            "write_executed": False,
            "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
        }

    monkeypatch.setattr(pipeline_module, "call_researcher", fake_researcher)
    monkeypatch.setattr(pipeline_module, "call_deepseek", fake_deepseek)

    result = run_pipeline(
        user_prompt="Audit das Projekt",
        task_type="audit",
        project_path=str(project),
        project_files=["app.py"],
        plan_approved=True,
        mock=False,
    )

    assert seen["researcher"] == {"app.py": "secret = 1\n"}
    assert seen["deepseek"] == {"app.py": "secret = 1\n"}
    assert result["context_files"] == ["app.py"]


def test_execute_write_blocks_until_write_approved(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    changes = [{"file": str(project / "app.py"), "action": "create", "content": "x = 1\n"}]

    with pytest.raises(HitlPending) as exc_info:
        execute_write(changes, str(project), write_approved=False)

    assert exc_info.value.checkpoint == "write"
    assert not (project / "app.py").exists()


def test_execute_write_applies_changes_once_approved(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    changes = [{"file": str(project / "app.py"), "action": "create", "content": "x = 1\n"}]

    applied = execute_write(changes, str(project), write_approved=True)

    assert applied == [str((project / "app.py").resolve())]
    assert (project / "app.py").read_text() == "x = 1\n"


# --- end-to-end with a mock project ---------------------------------------

def test_e2e_audit_flow_modifies_existing_file(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    (project / "app.py").write_text("insecure = True\n")

    result = run_pipeline(
        user_prompt="Audit das Projekt",
        task_type="audit",
        project_path=str(project),
        project_files=["app.py"],
        plan_approved=True,
        mock=True,
    )
    applied = execute_write(result["code"]["output"]["proposed_changes"], str(project), write_approved=True)

    assert applied == [str((project / "app.py").resolve())]
    assert "mock fix" in (project / "app.py").read_text()


def test_e2e_new_project_flow_creates_new_file(tmp_path):
    project = tmp_path / "project"
    project.mkdir()

    result = run_pipeline(
        user_prompt="Erstelle ein neues Projekt",
        task_type="new_project",
        project_path=str(project),
        project_files=[],
        plan_approved=True,
        mock=True,
    )
    applied = execute_write(result["code"]["output"]["proposed_changes"], str(project), write_approved=True)

    assert applied == [str((project / "app" / "new_file.py").resolve())]
    assert (project / "app" / "new_file.py").exists()
