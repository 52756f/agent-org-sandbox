import urllib.error

import pytest

import tools.call_gemini as call_gemini_module
import config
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
        project_context={"app/auth.py": "import hashlib\n"},
        mock=False,
    )

    assert result["summary"] == "one finding"
    assert result["findings"][0]["topic"] == "auth"
    assert result["provider"] == "gemini"
    assert "fake-key-for-test" in captured["url"]
    assert "Suche nach schwachen Hashfunktionen" in str(captured["payload"])
    assert "import hashlib" in str(captured["payload"])
    assert captured["payload"]["generationConfig"]["temperature"] == 0
    assert captured["payload"]["generationConfig"]["thinkingConfig"]["thinkingLevel"] == config.GOOGLE_THINKING_LEVEL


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


def test_real_mode_404_explains_retired_model_and_suggests_alias(monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "fake-key-for-test")

    def fake_post_json(url, payload, headers, timeout):
        raise urllib.error.HTTPError(url, 404, "NOT_FOUND", {}, None)

    monkeypatch.setattr(call_gemini_module, "_post_json", fake_post_json)

    with pytest.raises(ValueError, match="gemini-pro-latest"):
        call_gemini(detail_prompt="x", project_files=[], task_type="audit", mock=False)


def test_real_mode_routes_model_by_task(monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "fake-key-for-test")
    monkeypatch.setattr(config, "GOOGLE_MODEL", None)
    monkeypatch.setattr(
        config,
        "GOOGLE_MODEL_BY_TASK",
        {"audit": "gemini-4-carbon", "new_project": "gemini-4-neon"},
    )
    urls = []

    def fake_post_json(url, payload, headers, timeout):
        urls.append(url)
        return {"candidates": [{"content": {"parts": [{"text": '{"findings": [], "summary": "ok"}'}]}}]}

    monkeypatch.setattr(call_gemini_module, "_post_json", fake_post_json)

    call_gemini(detail_prompt="x", project_files=[], task_type="audit", mock=False)
    call_gemini(detail_prompt="x", project_files=[], task_type="new_project", mock=False)

    assert "gemini-4-carbon" in urls[0]
    assert "gemini-4-neon" in urls[1]


def test_real_mode_retries_transient_network_error_then_succeeds(monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "fake-key-for-test")
    monkeypatch.setattr("time.sleep", lambda s: None)
    calls = []

    def flaky_post_json(url, payload, headers, timeout):
        calls.append(1)
        if len(calls) < 2:
            raise urllib.error.URLError("transient")
        return {"candidates": [{"content": {"parts": [{"text": '{"findings": [], "summary": "ok"}'}]}}]}

    monkeypatch.setattr(call_gemini_module, "_post_json", flaky_post_json)

    result = call_gemini(
        detail_prompt="irrelevant",
        project_files=[],
        task_type="audit",
        mock=False,
    )

    assert result["summary"] == "ok"
    assert len(calls) == 2


def test_real_mode_includes_normalized_usage_from_response(monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "fake-key-for-test")

    def fake_post_json(url, payload, headers, timeout):
        return {
            "candidates": [{"content": {"parts": [{"text": '{"findings": [], "summary": "ok"}'}]}}],
            "usageMetadata": {"promptTokenCount": 50, "candidatesTokenCount": 10, "totalTokenCount": 60},
        }

    monkeypatch.setattr(call_gemini_module, "_post_json", fake_post_json)

    result = call_gemini(detail_prompt="x", project_files=[], task_type="audit", mock=False)

    assert result["usage"] == {
        "prompt_tokens": 50,
        "completion_tokens": 10,
        "total_tokens": 60,
        "reasoning_tokens": 0,
    }


def test_mock_mode_includes_zeroed_usage():
    result = call_gemini(detail_prompt="x", project_files=[], task_type="audit", mock=True)
    assert result["usage"] == {
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "total_tokens": 0,
        "reasoning_tokens": 0,
    }


def test_real_mode_executes_tool_calls_before_parsing_final_json(monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "fake-key-for-test")
    calls = []

    def fake_post_json(url, payload, headers, timeout):
        calls.append(payload)
        if len(calls) == 1:
            return {
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {"functionCall": {"name": "pg__execute_sql", "args": {"sql": "select 1"}}}
                            ]
                        }
                    }
                ]
            }
        return {
            "candidates": [
                {
                    "content": {
                        "parts": [{"text": '{"findings": [], "summary": "used mcp"}'}]
                    }
                }
            ]
        }

    monkeypatch.setattr(call_gemini_module, "_post_json", fake_post_json)
    executed = []

    result = call_gemini(
        detail_prompt="query",
        project_files=[],
        task_type="audit",
        mock=False,
        tools=[{"key": "pg__execute_sql", "name": "execute_sql", "description": "sql", "input_schema": {"type": "object"}}],
        tool_executor=lambda key, args: executed.append((key, args)) or "1",
    )

    assert result["summary"] == "used mcp"
    assert executed == [("pg__execute_sql", {"sql": "select 1"})]
    assert "tools" in calls[0]
