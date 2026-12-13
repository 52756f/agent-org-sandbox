import json

import pytest

import config
import tools.call_claude_console as console_module
from tools.call_claude_console import call_claude_console_json
from tools.usage import normalize_claude_console_usage


def test_mock_mode_returns_payload_without_touching_the_filesystem(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CLAUDE_CONSOLE_DIR", str(tmp_path / "unused"))

    result = call_claude_console_json(
        model="claude-console",
        system_prompt="sys",
        prompt="do it",
        role="plan",
        mock=True,
        mock_payload={"summary": "mock plan"},
    )

    assert result["summary"] == "mock plan"
    assert result["usage"] == normalize_claude_console_usage({})
    assert result["model"] == "claude-console"
    assert not (tmp_path / "unused").exists()


def test_writes_request_file_with_role_system_prompt_and_prompt(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CLAUDE_CONSOLE_DIR", str(tmp_path))
    monkeypatch.setattr(console_module.time, "time_ns", lambda: 123)

    response_path = tmp_path / "plan-123.response.json"
    response_path.write_text(json.dumps({"content": '{"summary": "ok"}'}), encoding="utf-8")

    result = call_claude_console_json(
        model="claude-console",
        system_prompt="SYS",
        prompt="PROMPT",
        role="plan",
        sleep=lambda _s: pytest.fail("should not need to sleep — response is already there"),
    )

    request_in_archive = tmp_path / "archive" / "plan-123.request.json"
    written = json.loads(request_in_archive.read_text(encoding="utf-8"))
    assert written == {"role": "plan", "system_prompt": "SYS", "prompt": "PROMPT"}
    assert result["summary"] == "ok"


def test_pre_placed_response_file_is_parsed_and_archived(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CLAUDE_CONSOLE_DIR", str(tmp_path))
    monkeypatch.setattr(console_module.time, "time_ns", lambda: 456)

    response_path = tmp_path / "review-456.response.json"
    response_path.write_text(json.dumps({"content": '{"summary": "pre-placed"}'}), encoding="utf-8")

    result = call_claude_console_json(
        model="claude-console",
        system_prompt="s",
        prompt="p",
        role="review",
        sleep=lambda _s: pytest.fail("response already exists — must not sleep"),
    )

    assert result["summary"] == "pre-placed"
    assert result["usage"] == normalize_claude_console_usage({})
    assert result["model"] == "claude-console"
    assert not response_path.exists()
    assert (tmp_path / "archive" / "review-456.request.json").exists()
    assert (tmp_path / "archive" / "review-456.response.json").exists()


def test_broken_json_response_raises_value_error_and_is_not_archived(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CLAUDE_CONSOLE_DIR", str(tmp_path))
    monkeypatch.setattr(console_module.time, "time_ns", lambda: 789)

    response_path = tmp_path / "report-789.response.json"
    response_path.write_text(json.dumps({"content": "not json at all {{{"}), encoding="utf-8")

    with pytest.raises(ValueError, match="Verifier ablehnen"):
        call_claude_console_json(
            model="claude-console",
            system_prompt="s",
            prompt="p",
            role="report",
            sleep=lambda _s: pytest.fail("response already exists — must not sleep"),
        )

    # Left in place on failure so a human can see and fix it — no auto-retry
    # in this interactive mode.
    assert response_path.exists()


def test_timeout_without_response_raises_timeout_error(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CLAUDE_CONSOLE_DIR", str(tmp_path))
    monkeypatch.setattr(config, "CLAUDE_CONSOLE_TIMEOUT_SECONDS", 10)
    monkeypatch.setattr(console_module.time, "time_ns", lambda: 999)

    clock_values = iter([0, 100])  # second read is already past the 10s deadline

    with pytest.raises(TimeoutError, match="plan-999.request.json"):
        call_claude_console_json(
            model="claude-console",
            system_prompt="s",
            prompt="p",
            role="plan",
            sleep=lambda _s: None,
            clock=lambda: next(clock_values),
        )


def test_normalize_claude_console_usage_returns_placeholder_fields():
    result = normalize_claude_console_usage({"ignored": "input"})

    assert result == {
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "total_tokens": 0,
        "cost_tracking": "unavailable",
    }
