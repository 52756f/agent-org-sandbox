import pytest

import tools.call_gemini as call_gemini_module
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


def test_real_mode_sends_prompt_and_parses_model_json(monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "fake-key-for-test")
    captured = {}

    def fake_post_json(url, payload, headers, timeout):
        captured["url"] = url
        captured["payload"] = payload
        model_json_text = (
            '{"findings": [{"topic": "auth", "finding": "uses md5", '
            '"source": "app/auth.py", "relevance": "high"}], '
            '"summary": "one finding"}'
        )
        return {"candidates": [{"content": {"parts": [{"text": model_json_text}]}}]}

    monkeypatch.setattr(call_gemini_module, "_post_json", fake_post_json)

    result = call_gemini(
        detail_prompt="Suche nach schwachen Hashfunktionen",
        project_files=["app/auth.py"],
        task_type="audit",
        mock=False,
    )

    assert result["summary"] == "one finding"
    assert result["findings"][0]["topic"] == "auth"
    assert "fake-key-for-test" in captured["url"]
    assert "Suche nach schwachen Hashfunktionen" in str(captured["payload"])


def test_real_mode_raises_on_malformed_model_output(monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "fake-key-for-test")

    def fake_post_json(url, payload, headers, timeout):
        return {"candidates": [{"content": {"parts": [{"text": "not json at all"}]}}]}

    monkeypatch.setattr(call_gemini_module, "_post_json", fake_post_json)

    with pytest.raises(ValueError, match="Gemini"):
        call_gemini(
            detail_prompt="irrelevant",
            project_files=[],
            task_type="audit",
            mock=False,
        )
