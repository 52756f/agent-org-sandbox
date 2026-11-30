def normalize_gemini_usage(raw: dict) -> dict:
    """Gemini's generateContent response carries usageMetadata with these field
    names; normalized here to the same shape as normalize_openai_usage so
    cost_tracker doesn't need to know which provider a record came from.
    """
    return {
        "prompt_tokens": raw.get("promptTokenCount", 0),
        "completion_tokens": raw.get("candidatesTokenCount", 0),
        "total_tokens": raw.get("totalTokenCount", 0),
    }


def normalize_openai_usage(raw: dict) -> dict:
    """DeepSeek's chat completions response is OpenAI-compatible: usage.{prompt,completion,total}_tokens."""
    return {
        "prompt_tokens": raw.get("prompt_tokens", 0),
        "completion_tokens": raw.get("completion_tokens", 0),
        "total_tokens": raw.get("total_tokens", 0),
    }
