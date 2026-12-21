import pytest

import config
import tools.orchestrator as orchestrator_module
from tools.orchestrator import (
    create_plan,
    review_output,
    run_plan,
    validate_plan,
)
from tools.pipeline import HitlPending


def test_mock_plan_is_valid_and_has_both_agents():
    result = create_plan(
        user_prompt="Audit das Projekt",
        task_type="audit",
        project_path="/tmp/project",
        project_files=["app.py"],
        mock=True,
    )

    ok, message = validate_plan(result["plan"])

    assert ok is True, message
    assert [step["agent"] for step in result["plan"]["steps"]] == ["gemini", "deepseek"]


def test_validate_plan_rejects_missing_coder_step():
    ok, message = validate_plan(
        {
            "steps": [
                {
                    "step": 1,
                    "agent": "gemini",
                    "goal": "research",
                    "detail_prompt": "do it",
                    "files": [],
                }
            ]
        }
    )

    assert ok is False
    assert "deepseek" in message


def test_validate_plan_allows_coder_only_when_diagnosis_already_done():
    ok, message = validate_plan(
        {
            "steps": [
                {
                    "step": 1,
                    "agent": "deepseek",
                    "goal": "fix",
                    "detail_prompt": "fix it",
                    "files": ["app.py"],
                }
            ]
        },
        require_research=False,
    )

    assert ok is True, message


def test_create_plan_real_call_uses_orchestrator_model(monkeypatch):
    captured = {}

    def fake_call_orchestrator_json(**kwargs):
        captured.update(kwargs)
        return {
            "summary": "plan",
            "steps": [
                {
                    "step": 1,
                    "agent": "gemini",
                    "goal": "research",
                    "detail_prompt": "research it",
                    "files": ["app.py"],
                },
                {
                    "step": 2,
                    "agent": "deepseek",
                    "goal": "fix",
                    "detail_prompt": "fix it",
                    "files": ["app.py"],
                },
            ],
            "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
        }

    monkeypatch.setattr(orchestrator_module, "call_orchestrator_json", fake_call_orchestrator_json)

    result = create_plan("Audit", "audit", "/tmp/project", ["app.py"], mock=False)

    assert captured["role"] == "plan"
    assert result["plan"]["steps"][1]["agent"] == "deepseek"
    assert result["usage_records"][0]["provider"] == "deepseek"


def test_create_plan_includes_diagnosis_in_prompt(monkeypatch):
    captured = {}

    def fake_call_orchestrator_json(**kwargs):
        captured.update(kwargs)
        return {
            "summary": "plan",
            "steps": [
                {
                    "step": 1,
                    "agent": "gemini",
                    "goal": "research",
                    "detail_prompt": "research it",
                    "files": ["app.py"],
                },
                {
                    "step": 2,
                    "agent": "deepseek",
                    "goal": "fix",
                    "detail_prompt": "fix it",
                    "files": ["app.py"],
                },
            ],
        }

    monkeypatch.setattr(orchestrator_module, "call_orchestrator_json", fake_call_orchestrator_json)

    create_plan(
        "Audit",
        "audit",
        "/tmp/project",
        ["app.py"],
        diagnosis={"findings": [{"topic": "t", "finding": "root cause x"}]},
        mock=False,
    )

    assert "DIAGNOSE-FINDINGS" in captured["prompt"]
    assert "root cause x" in captured["prompt"]


def test_review_output_combines_contract_with_spec_quality_consistency(monkeypatch):
    def fake_call_orchestrator_json(**kwargs):
        return {
            "checks": {"spec": True, "quality": True, "consistency": False},
            "pass": True,
            "reasoning": "inconsistent",
            "fix_instructions": "align with findings",
            "usage": {"prompt_tokens": 1, "completion_tokens": 2, "total_tokens": 3},
        }

    monkeypatch.setattr(orchestrator_module, "call_orchestrator_json", fake_call_orchestrator_json)

    result = review_output(
        user_prompt="Audit",
        task_type="audit",
        stage="code",
        worker_output={"proposed_changes": []},
        contract_ok=True,
    )

    assert result["verdict"]["pass"] is False
    assert result["verdict"]["checks"]["consistency"] is False
    assert result["verdict"]["fix_instructions"] == "align with findings"


def test_review_output_rejects_when_mechanical_contract_failed(monkeypatch):
    def fake_call_orchestrator_json(**kwargs):
        return {"checks": {"spec": True, "quality": True, "consistency": True}, "pass": True}

    monkeypatch.setattr(orchestrator_module, "call_orchestrator_json", fake_call_orchestrator_json)

    result = review_output(
        user_prompt="Audit",
        task_type="audit",
        stage="research",
        worker_output={},
        contract_ok=False,
    )

    assert result["verdict"]["pass"] is False
    assert result["verdict"]["checks"]["contract"] is False


def test_review_output_honors_a_lowered_pass_threshold(monkeypatch):
    def fake_call_orchestrator_json(**kwargs):
        return {
            "checks": {"spec": True, "quality": True, "consistency": False},
            "reasoning": "minor inconsistency",
            "fix_instructions": "",
        }

    monkeypatch.setattr(orchestrator_module, "call_orchestrator_json", fake_call_orchestrator_json)
    monkeypatch.setattr(config, "VERIFIER_PASS_THRESHOLD", 3)

    result = review_output(
        user_prompt="Audit",
        task_type="audit",
        stage="code",
        worker_output={"proposed_changes": []},
        contract_ok=True,
    )

    assert result["verdict"]["pass"] is True  # 3 of 4 checks pass, threshold lowered to 3


def test_review_output_never_passes_when_contract_fails_even_at_lowered_threshold(monkeypatch):
    def fake_call_orchestrator_json(**kwargs):
        return {
            "checks": {"spec": True, "quality": True, "consistency": True},
            "reasoning": "",
            "fix_instructions": "",
        }

    monkeypatch.setattr(orchestrator_module, "call_orchestrator_json", fake_call_orchestrator_json)
    monkeypatch.setattr(config, "VERIFIER_PASS_THRESHOLD", 3)

    result = review_output(
        user_prompt="Audit",
        task_type="audit",
        stage="code",
        worker_output={"proposed_changes": []},
        contract_ok=False,
    )

    assert result["verdict"]["pass"] is False  # contract is a hard gate, not a vote


def test_run_plan_mock_mode_runs_research_then_code(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    (project / "app.py").write_text("insecure = True\n")

    plan_result = create_plan(
        "Audit das Projekt",
        "audit",
        str(project),
        ["app.py"],
        mock=True,
    )
    result = run_plan(
        plan_result=plan_result,
        user_prompt="Audit das Projekt",
        task_type="audit",
        project_path=str(project),
        project_files=["app.py"],
        project_context={"app.py": "insecure = True\n"},
        mock=True,
    )

    assert result["research_review"]["verdict"]["pass"] is True
    assert result["code_review"]["verdict"]["pass"] is True
    assert result["code"]["output"]["write_executed"] is False
    assert result["models"]["orchestrator"] == config.DEEPSEEK_ORCHESTRATOR_MODEL
    assert result["models"]["coder"] == config.DEEPSEEK_CODER_MODEL
    assert (project / "app.py").read_text() == "insecure = True\n"  # run_plan never writes


def _fake_research(*args, **kwargs):
    return {
        "output": {
            "findings": [],
            "summary": "ok",
            "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
        },
        "attempts": 1,
        "verdict": {"pass": True, "message": "ok"},
    }


def _fake_code(*args, **kwargs):
    return {
        "output": {
            "proposed_changes": [
                {"file": "app.py", "action": "modify", "content": "x = 2\n"}
            ],
            "write_executed": False,
            "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
        },
        "attempts": 1,
        "verdict": {"pass": True, "message": "ok"},
    }


def test_run_plan_usage_record_reflects_actual_fallback_provider(monkeypatch, tmp_path):
    # If the researcher's real provider (e.g. a Gemini fallback after Hugging
    # Face failed) differs from the statically configured one, the usage
    # record must say which provider actually ran, not the static config —
    # otherwise cost/observability reports silently mislabel fallback calls.
    project = tmp_path / "project"
    project.mkdir()
    (project / "app.py").write_text("x = 1\n")
    plan_result = create_plan("Audit", "audit", str(project), ["app.py"], mock=True)

    import tools.pipeline as pipeline_module

    def _fake_research_via_fallback(*args, **kwargs):
        return {
            "output": {
                "findings": [],
                "summary": "ok",
                "provider": "gemini",
                "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
            },
            "attempts": 1,
            "verdict": {"pass": True, "message": "ok"},
        }

    monkeypatch.setattr(config, "RESEARCHER_PROVIDER", "huggingface")
    monkeypatch.setattr(pipeline_module, "run_research_step", _fake_research_via_fallback)
    monkeypatch.setattr(pipeline_module, "run_code_step", _fake_code)

    result = run_plan(
        plan_result=plan_result,
        user_prompt="Audit",
        task_type="audit",
        project_path=str(project),
        project_files=["app.py"],
        project_context={"app.py": "x = 1\n"},
        mock=True,
    )

    gemini_records = [r for r in result["usage_records"] if r["provider"] == "gemini"]
    assert len(gemini_records) == 1


def test_run_plan_escalates_when_research_review_keeps_failing(monkeypatch, tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    (project / "app.py").write_text("x = 1\n")
    plan_result = create_plan("Audit", "audit", str(project), ["app.py"], mock=True)

    import tools.pipeline as pipeline_module

    monkeypatch.setattr(pipeline_module, "run_research_step", _fake_research)
    monkeypatch.setattr(pipeline_module, "run_code_step", _fake_code)
    monkeypatch.setattr(
        orchestrator_module,
        "review_output",
        lambda **kwargs: {
            "verdict": {
                "pass": False,
                "checks": {"contract": True, "spec": False, "quality": True, "consistency": True},
                "reasoning": "bad",
                "fix_instructions": "fix it",
            },
            "usage_records": [],
        },
    )

    with pytest.raises(HitlPending) as exc_info:
        run_plan(
            plan_result=plan_result,
            user_prompt="Audit",
            task_type="audit",
            project_path=str(project),
            project_files=["app.py"],
            project_context={"app.py": "x = 1\n"},
            mock=True,
        )

    assert exc_info.value.checkpoint == "research_escalation"


def test_run_plan_escalates_when_code_review_keeps_failing(monkeypatch, tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    (project / "app.py").write_text("x = 1\n")
    plan_result = create_plan("Audit", "audit", str(project), ["app.py"], mock=True)

    import tools.pipeline as pipeline_module

    monkeypatch.setattr(pipeline_module, "run_research_step", _fake_research)
    monkeypatch.setattr(pipeline_module, "run_code_step", _fake_code)
    monkeypatch.setattr(
        orchestrator_module,
        "review_output",
        lambda **kwargs: {
            "verdict": {
                "pass": kwargs["stage"] == "research",
                "checks": {"contract": True, "spec": True, "quality": True, "consistency": True},
                "reasoning": "",
                "fix_instructions": "fix it",
            },
            "usage_records": [],
        },
    )

    with pytest.raises(HitlPending) as exc_info:
        run_plan(
            plan_result=plan_result,
            user_prompt="Audit",
            task_type="audit",
            project_path=str(project),
            project_files=["app.py"],
            project_context={"app.py": "x = 1\n"},
            mock=True,
        )

    assert exc_info.value.checkpoint == "code_escalation"
    assert (project / "app.py").read_text() == "x = 1\n"  # still no write


def test_run_plan_reuses_supplied_diagnosis_without_second_gemini_call(monkeypatch, tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    (project / "app.py").write_text("x = 1\n")
    plan_result = create_plan("Audit", "audit", str(project), ["app.py"], mock=True)
    diagnosis = _fake_research()

    import tools.pipeline as pipeline_module

    def must_not_run(*args, **kwargs):
        raise AssertionError("run_research_step must not be called in diagnose-first mode")

    monkeypatch.setattr(pipeline_module, "run_research_step", must_not_run)
    monkeypatch.setattr(pipeline_module, "run_code_step", _fake_code)
    monkeypatch.setattr(
        orchestrator_module,
        "review_output",
        lambda **kwargs: {
            "verdict": {
                "pass": True,
                "checks": {"contract": True, "spec": True, "quality": True, "consistency": True},
                "reasoning": "",
                "fix_instructions": "",
            },
            "usage_records": [],
        },
    )

    result = run_plan(
        plan_result=plan_result,
        user_prompt="Audit",
        task_type="audit",
        project_path=str(project),
        project_files=["app.py"],
        project_context={"app.py": "x = 1\n"},
        research_result=diagnosis,
        mock=True,
    )

    assert result["research"]["output"]["summary"] == "ok"
    assert result["code_review"]["verdict"]["pass"] is True
