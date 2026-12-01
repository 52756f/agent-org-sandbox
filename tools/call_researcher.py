from typing import Callable

import config
from tools.call_gemini import call_gemini
from tools.call_huggingface import call_huggingface


def call_researcher(
    detail_prompt: str,
    project_files: list[str],
    task_type: str,
    project_context: dict[str, str] | None = None,
    mock: bool = False,
    tools: list[dict] | None = None,
    tool_executor: Callable[[str, dict], str] | None = None,
) -> dict:
    """Route the read-only researcher role to the configured provider."""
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
    if provider == "huggingface":
        return call_huggingface(**kwargs)
    if provider == "gemini":
        return call_gemini(**kwargs)
    raise ValueError(
        f"Unknown researcher provider {provider!r}; "
        "set SUPERHIRN_RESEARCHER_PROVIDER to 'huggingface' or 'gemini'"
    )
