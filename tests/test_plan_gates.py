from tools.plan_gates import (
    collect_write_scope_files,
    definition_of_done,
    validate_coder_scope,
    validate_inventory,
    validate_plan_roles,
)


def test_roles_reject_gemini_write_goal():
    ok, message = validate_plan_roles(
        [
            {
                "step": 1,
                "agent": "gemini",
                "goal": "Implementiere alle Aenderungen",
            }
        ]
    )
    assert ok is False
    assert "gemini" in message


def test_roles_accept_gemini_research_goal():
    ok, message = validate_plan_roles(
        [{"step": 1, "agent": "gemini", "goal": "Ursachenanalyse und Recherche"}]
    )
    assert ok is True, message


def test_coder_scope_requires_files():
    ok, message = validate_coder_scope(
        [{"step": 1, "agent": "deepseek", "goal": "fix", "files": []}]
    )
    assert ok is False
    assert "files" in message


def test_inventory_required_for_audit(tmp_path):
    plan = {"steps": [{"step": 1, "agent": "deepseek", "goal": "fix", "files": ["app.py"]}]}
    ok, message = validate_inventory(plan, "audit", str(tmp_path))
    assert ok is False
    assert "inventory" in message


def test_inventory_target_must_be_in_write_scope(tmp_path):
    plan = {
        "steps": [
            {"step": 1, "agent": "deepseek", "goal": "fix", "files": ["app.py"]}
        ],
        "inventory": {
            "template": [],
            "targets": [{"file": "app.py"}, {"file": "gui/index.html"}],
        },
    }
    ok, message = validate_inventory(plan, "audit", str(tmp_path))
    assert ok is False
    assert "gui/index.html" in message


def test_inventory_template_must_exist(tmp_path):
    (tmp_path / "template.py").write_text("x = 1\n")
    plan = {
        "steps": [
            {"step": 1, "agent": "deepseek", "goal": "fix", "files": ["app.py"]}
        ],
        "inventory": {
            "template": ["template.py", "missing.py"],
            "targets": [{"file": "app.py"}],
        },
    }
    ok, message = validate_inventory(plan, "audit", str(tmp_path))
    assert ok is False
    assert "missing.py" in message


def test_inventory_covers_write_scope(tmp_path):
    (tmp_path / "template.py").write_text("x = 1\n")
    plan = {
        "steps": [
            {"step": 1, "agent": "deepseek", "goal": "fix", "files": ["app.py"]}
        ],
        "inventory": {
            "template": ["template.py"],
            "targets": [{"file": "app.py"}],
        },
    }
    ok, message = validate_inventory(plan, "audit", str(tmp_path))
    assert ok is True, message


def test_inventory_allows_read_only_audit_without_coder(tmp_path):
    plan = {
        "steps": [
            {"step": 1, "agent": "gemini", "goal": "read-only analyse", "files": ["app.py"]}
        ],
        "inventory": {
            "targets": [{"file": "app.py"}],
        },
    }
    ok, message = validate_inventory(plan, "audit", str(tmp_path))
    assert ok is True, message


def test_collect_write_scope_only_counts_deepseek_steps():
    plan = {
        "steps": [
            {"step": 1, "agent": "gemini", "goal": "r", "files": ["read.py"]},
            {"step": 2, "agent": "deepseek", "goal": "fix", "files": ["app.py", "lib.py"]},
        ]
    }
    assert collect_write_scope_files(plan) == ["app.py", "lib.py"]


def test_collect_write_scope_respects_declared_file_scope_for_read_only_audit():
    plan = {
        "file_scope": {"read": ["lib/KnifeGate.pm", "lib/History.pm"], "write": []},
        "steps": [
            {
                "id": "audit",
                "agent": "deepseek",
                "goal": "analyse",
                "files": ["lib/KnifeGate.pm", "lib/History.pm"],
            },
        ],
    }
    assert collect_write_scope_files(plan) == []


def test_definition_of_done_blocks_solved(tmp_path):
    ok, message, missing = definition_of_done(
        applied_files=[str(tmp_path / "app.py")],
        write_scope_files=["app.py", "gui/index.html"],
        project_path=str(tmp_path),
        outcome="solved",
    )
    assert ok is False
    assert "gui/index.html" in message
    assert "gui/index.html" in missing


def test_definition_of_done_allows_solved_when_complete(tmp_path):
    ok, message, missing = definition_of_done(
        applied_files=[str(tmp_path / "app.py")],
        write_scope_files=["app.py"],
        project_path=str(tmp_path),
        outcome="solved",
    )
    assert ok is True, message
    assert missing == []


def test_definition_of_done_allows_partial_with_gap(tmp_path):
    ok, _message, missing = definition_of_done(
        applied_files=[],
        write_scope_files=["app.py"],
        project_path=str(tmp_path),
        outcome="partial",
    )
    assert ok is True
    assert missing == ["app.py"]
