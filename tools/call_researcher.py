from typing import Callable

import config
from tools.call_gemini import call_gemini
from tools.call_huggingface import call_huggingface
from tools.event_log import emit


def _call_for(provider: str) -> Callable[..., dict]:
    if provider == "huggingface":
        return call_huggingface
    if provider == "gemini":
        return call_gemini
    raise ValueError(
        f"Unknown researcher provider {provider!r}; "
        "set SUPERHIRN_RESEARCHER_PROVIDER to 'huggingface' or 'gemini'"
    )


def call_researcher(
    detail_prompt: str,
    project_files: list[str],
    task_type: str,
    project_context: dict[str, str] | None = None,
    mock: bool = False,
    tools: list[dict] | None = None,
    tool_executor: Callable[[str, dict], str] | None = None,
) -> dict:
    """Route the read-only researcher role to the configured provider.

    If SUPERHIRN_RESEARCHER_FALLBACK_PROVIDER is set to a different provider,
    a failed primary call is retried once with it before giving up.
    """
    kwargs = {
        "detail_prompt": detail_prompt,
        "project_files": project_files,
        "task_type": task_type,
        "project_context": project_context,
        "mock": mock,
    }
    if tools:
        kwargs["tools"] = tools
        kwargs["tool_executor"] = tool_executor

    provider = config.researcher_provider()
    primary_call = _call_for(provider)

    fallback_provider = config.researcher_fallback_provider()
    if not fallback_provider or fallback_provider == provider:
        return primary_call(**kwargs)

    try:
        return primary_call(**kwargs)
    except Exception as primary_error:
        emit(
            "researcher_fallback",
            primary_provider=provider,
            fallback_provider=fallback_provider,
            task_type=task_type,
            error=str(primary_error),
        )
        fallback_call = _call_for(fallback_provider)
        return fallback_call(**kwargs)
