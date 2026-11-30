import pytest

from tools.call_gemini import call_gemini


def test_mock_mode_returns_findings_and_summary_without_api_key(monkeypatch):
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)

    result = call_gemini(
        detail_prompt="Suche nach bekannten SQL-Injection-Mustern im Projekt",
        project_files=["app/db.py"],
        task_type="audit",
        mock=True,
    )

    assert isinstance(result["findings"], list)
    assert len(result["findings"]) >= 1
    finding = result["findings"][0]
    assert {"topic", "finding", "source", "relevance"} <= finding.keys()
    assert isinstance(result["summary"], str) and result["summary"]


def test_real_mode_without_api_key_raises_clear_error(monkeypatch):
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)

    with pytest.raises(RuntimeError, match="GOOGLE_API_KEY"):
        call_gemini(
            detail_prompt="irrelevant",
            project_files=[],
            task_type="audit",
            mock=False,
        )
