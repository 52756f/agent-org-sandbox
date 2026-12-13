import pytest

import config
import tools.call_orchestrator as orchestrator_dispatch_module


def test_orchestrator_routes_to_deepseek_by_default(monkeypatch):
    monkeypatch.setattr(config, "ORCHESTRATOR_PROVIDER", "deepseek")
    monkeypatch.setattr(
        orchestrator_dispatch_module,
        "call_deepseek_json",
        lambda **kwargs: {"summary": "deepseek plan"},
    )

    result = orchestrator_dispatch_module.call_orchestrator_json(
        system_prompt="sys", prompt="x", role="plan"
    )

    assert result["summary"] == "deepseek plan"


def test_orchestrator_can_use_claude_console(monkeypatch):
    monkeypatch.setattr(config, "ORCHESTRATOR_PROVIDER", "claude_console")
    monkeypatch.setattr(
        orchestrator_dispatch_module,
        "call_claude_console_json",
        lambda **kwargs: {"summary": "claude console plan"},
    )

    result = orchestrator_dispatch_module.call_orchestrator_json(
        system_prompt="sys", prompt="x", role="plan"
    )

    assert result["summary"] == "claude console plan"


def test_orchestrator_rejects_unknown_provider(monkeypatch):
    monkeypatch.setattr(config, "ORCHESTRATOR_PROVIDER", "something-else")

    with pytest.raises(ValueError, match="something-else"):
        orchestrator_dispatch_module.call_orchestrator_json(
            system_prompt="sys", prompt="x", role="plan"
        )
