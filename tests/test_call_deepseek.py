import pytest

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
