import urllib.error

import pytest

import tools.call_huggingface as huggingface_module
from tools.call_huggingface import call_huggingface
from tools.research_prompt import build_research_prompt


def test_research_prompt_establishes_plan_boundaries_and_escalation():
    prompt = build_research_prompt(
        "Analysiere auth.py",
        ["auth.py"],
        "audit",
        {"auth.py": "token = rotate()\n"},
    )

    assert "verbindlicher Arbeitsauftrag" in prompt
    assert "selbst konkretisieren" in prompt
    assert "an den Orchestrator zurueck" in prompt


def test_mock_mode_returns_research_contract_without_token(monkeypatch):
    monkeypatch.delenv("HF_TOKEN", raising=False)

    result = call_huggingface(
        detail_prompt="Suche nach Auth-Schwachstellen",
        project_files=["app/auth.py"],
        task_type="audit",
        mock=True,
    )

    assert result["findings"][0]["source"] == "mock"
    assert result["summary"]


def test_real_mode_without_token_raises_clear_error(monkeypatch):
    monkeypatch.delenv("HF_TOKEN", raising=False)

    with pytest.raises(RuntimeError, match="HF_TOKEN"):
        call_huggingface("x", [], "audit", mock=False)


def test_real_mode_uses_router_and_parses_json(monkeypatch):
    monkeypatch.setenv("HF_TOKEN", "fake-hf-token")
    captured = {}

    def fake_post_json(url, payload, headers, timeout):
        captured.update(url=url, payload=payload, headers=headers, timeout=timeout)
        return {
            "model": "zai-org/GLM-5.3",
            "choices": [
                {
                    "message": {
                        "content": '{"findings": [], "summary": "research complete"}'
                    },
                    "finish_reason": "stop",
                }
            ],
            "usage": {
                "prompt_tokens": 50,
                "completion_tokens": 10,
                "total_tokens": 60,
                "completion_tokens_details": {"reasoning_tokens": 4},
            },
        }

    monkeypatch.setattr(huggingface_module, "_post_json", fake_post_json)

    result = call_huggingface(
        "Prüfe die Authentifizierung",
        ["app/auth.py"],
        "audit",
        project_context={"app/auth.py": "token = rotate()\n"},
    )

    assert result["summary"] == "research complete"
    assert result["provider"] == "huggingface"
    assert result["usage"]["reasoning_tokens"] == 4
    assert captured["url"].endswith("/chat/completions")
    assert captured["payload"]["model"] == "zai-org/GLM-5.3:featherless-ai"
    assert captured["headers"]["Authorization"] == "Bearer fake-hf-token"
    assert "rotate()" in str(captured["payload"])


def test_real_mode_executes_openai_style_tool_calls(monkeypatch):
    monkeypatch.setenv("HF_TOKEN", "fake-hf-token")
    calls = []

    def fake_post_json(url, payload, headers, timeout):
        calls.append(payload)
        if len(calls) == 1:
            return {
                "choices": [
                    {
                        "message": {
                            "content": "",
                            "tool_calls": [
                                {
                                    "id": "call_1",
                                    "type": "function",
                                    "function": {
                                        "name": "pg__execute_sql",
                                        "arguments": '{"sql":"select 1"}',
                                    },
                                }
                            ],
                        },
                        "finish_reason": "tool_calls",
                    }
                ]
            }
        return {
            "choices": [
                {
                    "message": {
                        "content": '{"findings": [], "summary": "used mcp"}'
                    },
                    "finish_reason": "stop",
                }
            ]
        }

    monkeypatch.setattr(huggingface_module, "_post_json", fake_post_json)
    executed = []

    result = call_huggingface(
        "query",
        [],
        "audit",
        tools=[
            {
                "key": "pg__execute_sql",
                "name": "execute_sql",
                "description": "sql",
                "input_schema": {"type": "object"},
            }
        ],
        tool_executor=lambda key, args: executed.append((key, args)) or "1",
    )

    assert result["summary"] == "used mcp"
    assert executed == [("pg__execute_sql", {"sql": "select 1"})]
    assert calls[0]["tools"][0]["function"]["name"] == "pg__execute_sql"
    assert calls[1]["messages"][-1]["role"] == "tool"


def test_real_mode_maps_auth_errors_to_actionable_message(monkeypatch):
    monkeypatch.setenv("HF_TOKEN", "bad-token")

    def fake_post_json(url, payload, headers, timeout):
        raise urllib.error.HTTPError(url, 401, "Unauthorized", {}, None)

    monkeypatch.setattr(huggingface_module, "_post_json", fake_post_json)

    with pytest.raises(RuntimeError, match="Inference Providers"):
        call_huggingface("x", [], "audit")
