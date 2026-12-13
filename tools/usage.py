def normalize_gemini_usage(raw: dict) -> dict:
    """Gemini's generateContent response carries usageMetadata with these field
    names; normalized here to the same shape as normalize_openai_usage so
    cost_tracker doesn't need to know which provider a record came from.

    Thinking tokens are billed as output, but Gemini reports them separately in
    ``thoughtsTokenCount`` instead of including them in ``candidatesTokenCount``.
    They are folded into ``completion_tokens`` and kept separately so cost
    estimates do not silently undercount reasoning.
    """
    visible = raw.get("candidatesTokenCount", 0)
    thoughts = raw.get("thoughtsTokenCount", 0)
    return {
        "prompt_tokens": raw.get("promptTokenCount", 0),
        "completion_tokens": visible + thoughts,
        "total_tokens": raw.get("totalTokenCount", 0),
        "reasoning_tokens": thoughts,
    }


def normalize_openai_usage(raw: dict) -> dict:
    """DeepSeek's chat completions response is OpenAI-compatible: usage.{prompt,completion,total}_tokens."""
    return {
        "prompt_tokens": raw.get("prompt_tokens", 0),
        "completion_tokens": raw.get("completion_tokens", 0),
        "total_tokens": raw.get("total_tokens", 0),
    }


def normalize_huggingface_usage(raw: dict) -> dict:
    """HF Router uses OpenAI-style usage and may report billed reasoning tokens."""
    normalized = normalize_openai_usage(raw)
    details = raw.get("completion_tokens_details") or {}
    normalized["reasoning_tokens"] = details.get("reasoning_tokens", 0)
    return normalized


def normalize_claude_console_usage(raw: dict) -> dict:
    """The claude_console orchestrator provider gets its answer from a human/
    agent writing a response file, not an API — there are no token counts to
    report. Cost tracking is a deliberate placeholder here, not a real figure."""
    return {
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "total_tokens": 0,
        "cost_tracking": "unavailable",
    }
