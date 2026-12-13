import config
from tools.call_claude_console import call_claude_console_json
from tools.call_deepseek import call_deepseek_json


def call_orchestrator_json(
    *,
    system_prompt: str,
    prompt: str,
    role: str,
    mock: bool = False,
    mock_payload: dict | None = None,
) -> dict:
    """Route the top-level orchestrator role (plan/review/report) to the
    configured provider. ``role`` is only meaningful for claude_console (it
    picks the request/response filename); deepseek ignores it."""
    provider = config.orchestrator_provider()
    if provider == "deepseek":
        return call_deepseek_json(
            model=config.DEEPSEEK_ORCHESTRATOR_MODEL,
            system_prompt=system_prompt,
            prompt=prompt,
            mock=mock,
            mock_payload=mock_payload,
        )
    if provider == "claude_console":
        return call_claude_console_json(
            model="claude-console",
            system_prompt=system_prompt,
            prompt=prompt,
            role=role,
            mock=mock,
            mock_payload=mock_payload,
        )
    raise ValueError(
        f"Unknown orchestrator provider {provider!r}; "
        "set SUPERHIRN_ORCHESTRATOR_PROVIDER to 'deepseek' or 'claude_console'"
    )
