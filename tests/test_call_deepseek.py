import pytest

import tools.call_deepseek as call_deepseek_module
from tools.call_deepseek import call_deepseek


def test_mock_mode_returns_proposed_changes_with_write_not_executed(monkeypatch):
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)

    result = call_deepseek(
        detail_prompt="Fixe die SQL-Injection in app/db.py",
        research_findings={"findings": [], "summary": "n/a"},
        project_files=["app/db.py"],
        project_path="/tmp/some-project",
        mock=True,
    )

    assert isinstance(result["proposed_changes"], list)
    assert len(result["proposed_changes"]) >= 1
    change = result["proposed_changes"][0]
    assert {"file", "action", "diff_or_content"} <= change.keys()
    assert result["write_executed"] is False


def test_real_mode_without_api_key_raises_clear_error(monkeypatch):
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)

    with pytest.raises(RuntimeError, match="DEEPSEEK_API_KEY"):
        call_deepseek(
            detail_prompt="irrelevant",
            research_findings=None,
            project_files=[],
            project_path="/tmp/some-project",
            mock=False,
        )


def test_real_mode_sends_prompt_and_parses_model_json_forcing_write_executed_false(monkeypatch):
    monkeypatch.setenv("DEEPSEEK_API_KEY", "fake-key-for-test")
    captured = {}

    def fake_post_json(url, payload, headers, timeout):
        captured["url"] = url
        captured["headers"] = headers
        captured["payload"] = payload
        model_json_text = (
            '{"proposed_changes": [{"file": "app/db.py", "action": "modify", '
            '"diff_or_content": "fixed"}], "write_executed": true}'
        )
        return {"choices": [{"message": {"content": model_json_text}}]}

    monkeypatch.setattr(call_deepseek_module, "_post_json", fake_post_json)

    result = call_deepseek(
        detail_prompt="Fixe die SQL-Injection",
        research_findings={"summary": "x"},
        project_files=["app/db.py"],
        project_path="/tmp/some-project",
        mock=False,
    )

    # Hard rule from AGENT_ARCH.md: never trust the model's own claim that it wrote
    assert result["write_executed"] is False
    assert result["proposed_changes"][0]["file"] == "app/db.py"
    assert "fake-key-for-test" in captured["headers"].get("Authorization", "")
    assert "Fixe die SQL-Injection" in str(captured["payload"])


def test_real_mode_raises_on_malformed_model_output(monkeypatch):
    monkeypatch.setenv("DEEPSEEK_API_KEY", "fake-key-for-test")

    def fake_post_json(url, payload, headers, timeout):
        return {"choices": [{"message": {"content": "not json at all"}}]}

    monkeypatch.setattr(call_deepseek_module, "_post_json", fake_post_json)

    with pytest.raises(ValueError, match="DeepSeek"):
        call_deepseek(
            detail_prompt="irrelevant",
            research_findings=None,
            project_files=[],
            project_path="/tmp/some-project",
            mock=False,
        )
