import urllib.error

import pytest

import config
import tools.call_deepseek as call_deepseek_module
from tools.call_deepseek import call_deepseek, call_deepseek_json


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
    assert {"file", "action", "content"} <= change.keys()
    assert result["write_executed"] is False


def test_coder_system_prompt_establishes_plan_boundaries_and_escalation():
    prompt = call_deepseek_module._CODER_SYSTEM_PROMPT

    assert "verbindlichen freigegebenen Gesamtplan" in prompt
    assert "eigenstaendig konkretisieren" in prompt
    assert "melde sie" in prompt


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
            '"content": "fixed"}], "write_executed": true}'
        )
        return {"choices": [{"message": {"content": model_json_text}}]}

    monkeypatch.setattr(call_deepseek_module, "_post_json", fake_post_json)

    result = call_deepseek(
        detail_prompt="Fixe die SQL-Injection",
        research_findings={"summary": "x"},
        project_files=["app/db.py"],
        project_path="/tmp/some-project",
        project_context={"app/db.py": "def query(): pass\n"},
        mock=False,
    )

    # Hard rule from AGENT_ARCH.md: never trust the model's own claim that it wrote
    assert result["write_executed"] is False
    assert result["proposed_changes"][0]["file"] == "app/db.py"
    assert "fake-key-for-test" in captured["headers"].get("Authorization", "")
    assert "Fixe die SQL-Injection" in str(captured["payload"])
    assert "def query(): pass" in str(captured["payload"])
    assert captured["payload"]["model"] == config.DEEPSEEK_CODER_MODEL
    assert captured["payload"]["temperature"] == 0
    assert captured["payload"]["max_tokens"] > 0
    assert captured["payload"]["response_format"] == {"type": "json_object"}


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


def test_real_mode_retries_transient_network_error_then_succeeds(monkeypatch):
    monkeypatch.setenv("DEEPSEEK_API_KEY", "fake-key-for-test")
    monkeypatch.setattr("time.sleep", lambda s: None)
    calls = []

    def flaky_post_json(url, payload, headers, timeout):
        calls.append(1)
        if len(calls) < 2:
            raise urllib.error.HTTPError(url, 503, "Service Unavailable", {}, None)
        return {"choices": [{"message": {"content": '{"proposed_changes": []}'}}]}

    monkeypatch.setattr(call_deepseek_module, "_post_json", flaky_post_json)

    result = call_deepseek(
        detail_prompt="irrelevant",
        research_findings=None,
        project_files=[],
        project_path="/tmp/some-project",
        mock=False,
    )

    assert result["proposed_changes"] == []
    assert len(calls) == 2


def test_real_mode_rejects_truncated_response(monkeypatch):
    monkeypatch.setenv("DEEPSEEK_API_KEY", "fake-key-for-test")

    def fake_post_json(url, payload, headers, timeout):
        return {"choices": [{"message": {"content": ""}, "finish_reason": "length"}]}

    monkeypatch.setattr(call_deepseek_module, "_post_json", fake_post_json)

    with pytest.raises(ValueError, match="truncated"):
        call_deepseek(
            detail_prompt="x",
            research_findings=None,
            project_files=[],
            project_path="/tmp/p",
            mock=False,
        )


def test_real_mode_escalates_max_tokens_on_truncation(monkeypatch):
    monkeypatch.setenv("DEEPSEEK_API_KEY", "fake-key-for-test")
    monkeypatch.setattr(call_deepseek_module.config, "DEEPSEEK_MAX_TOKENS", 100)
    monkeypatch.setattr(call_deepseek_module.config, "DEEPSEEK_MAX_TOKENS_CEILING", 400)
    seen = []

    def fake_post_json(url, payload, headers, timeout):
        seen.append(payload["max_tokens"])
        if len(seen) < 3:
            return {"choices": [{"message": {"content": ""}, "finish_reason": "length"}]}
        return {"choices": [{"message": {"content": '{"proposed_changes": []}'}, "finish_reason": "stop"}]}

    monkeypatch.setattr(call_deepseek_module, "_post_json", fake_post_json)

    result = call_deepseek(
        detail_prompt="x",
        research_findings=None,
        project_files=[],
        project_path="/tmp/p",
        mock=False,
    )

    assert seen == [100, 200, 400]
    assert result["proposed_changes"] == []


def test_real_mode_rejects_empty_content(monkeypatch):
    monkeypatch.setenv("DEEPSEEK_API_KEY", "fake-key-for-test")

    def fake_post_json(url, payload, headers, timeout):
        return {"choices": [{"message": {"content": "", "reasoning_content": "thinking..."}}]}

    monkeypatch.setattr(call_deepseek_module, "_post_json", fake_post_json)

    with pytest.raises(ValueError, match="empty"):
        call_deepseek(
            detail_prompt="x",
            research_findings=None,
            project_files=[],
            project_path="/tmp/p",
            mock=False,
        )


def test_real_mode_executes_tool_calls_before_parsing_final_json(monkeypatch):
    monkeypatch.setenv("DEEPSEEK_API_KEY", "fake-key-for-test")
    calls = []

    def fake_post_json(url, payload, headers, timeout):
        calls.append(payload)
        if len(calls) == 1:
            return {
                "choices": [
                    {
                        "message": {
                            "content": None,
                            "tool_calls": [
                                {
                                    "id": "call_1",
                                    "type": "function",
                                    "function": {
                                        "name": "pg__execute_sql",
                                        "arguments": '{"sql": "select 1"}',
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
                        "content": '{"proposed_changes": [], "write_executed": false}'
                    },
                    "finish_reason": "stop",
                }
            ]
        }

    monkeypatch.setattr(call_deepseek_module, "_post_json", fake_post_json)
    executed = []

    result = call_deepseek(
        detail_prompt="query",
        research_findings=None,
        project_files=[],
        project_path="/tmp/p",
        mock=False,
        tools=[{"key": "pg__execute_sql", "name": "execute_sql", "description": "sql", "input_schema": {"type": "object"}}],
        tool_executor=lambda key, args: executed.append((key, args)) or "1",
    )

    assert result["proposed_changes"] == []
    assert executed == [("pg__execute_sql", {"sql": "select 1"})]
    assert "tools" in calls[0]


def test_real_mode_includes_normalized_usage_from_response(monkeypatch):
    monkeypatch.setenv("DEEPSEEK_API_KEY", "fake-key-for-test")

    def fake_post_json(url, payload, headers, timeout):
        return {
            "choices": [{"message": {"content": '{"proposed_changes": []}'}}],
            "usage": {"prompt_tokens": 70, "completion_tokens": 30, "total_tokens": 100},
        }

    monkeypatch.setattr(call_deepseek_module, "_post_json", fake_post_json)

    result = call_deepseek(
        detail_prompt="x", research_findings=None, project_files=[], project_path="/tmp/p", mock=False
    )

    assert result["usage"] == {"prompt_tokens": 70, "completion_tokens": 30, "total_tokens": 100}


def test_mock_mode_includes_zeroed_usage():
    result = call_deepseek(
        detail_prompt="x", research_findings=None, project_files=[], project_path="/tmp/p", mock=True
    )
    assert result["usage"] == {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}


def test_coder_system_prompt_forbids_incidental_changes(monkeypatch):
    monkeypatch.setenv("DEEPSEEK_API_KEY", "fake-key-for-test")
    captured = {}

    def fake_post_json(url, payload, headers, timeout):
        captured["payload"] = payload
        return {"choices": [{"message": {"content": '{"proposed_changes": []}'}}]}

    monkeypatch.setattr(call_deepseek_module, "_post_json", fake_post_json)

    call_deepseek(
        detail_prompt="x", research_findings=None, project_files=[], project_path="/tmp/p", mock=False
    )

    system_message = captured["payload"]["messages"][0]["content"]
    assert "Zeichen-fuer-Zeichen identisch" in system_message


def test_orchestrator_json_call_uses_v4_pro_model(monkeypatch):
    monkeypatch.setenv("DEEPSEEK_API_KEY", "fake-key-for-test")
    captured = {}

    def fake_post_json(url, payload, headers, timeout):
        captured["payload"] = payload
        return {"choices": [{"message": {"content": '{"summary": "ok", "steps": []}'}}]}

    monkeypatch.setattr(call_deepseek_module, "_post_json", fake_post_json)

    result = call_deepseek_json(
        model=config.DEEPSEEK_ORCHESTRATOR_MODEL,
        system_prompt="orchestrator",
        prompt="plane",
    )

    assert captured["payload"]["model"] == config.DEEPSEEK_ORCHESTRATOR_MODEL
    assert result["summary"] == "ok"
