from tools.usage import (
    normalize_gemini_usage,
    normalize_huggingface_usage,
    normalize_openai_usage,
)


def test_normalize_gemini_usage_maps_known_fields():
    raw = {"promptTokenCount": 120, "candidatesTokenCount": 40, "totalTokenCount": 160}
    assert normalize_gemini_usage(raw) == {
        "prompt_tokens": 120,
        "completion_tokens": 40,
        "total_tokens": 160,
        "reasoning_tokens": 0,
    }


def test_normalize_gemini_usage_defaults_missing_fields_to_zero():
    assert normalize_gemini_usage({}) == {
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "total_tokens": 0,
        "reasoning_tokens": 0,
    }


def test_normalize_gemini_usage_folds_thinking_tokens_into_completion():
    raw = {
        "promptTokenCount": 120,
        "candidatesTokenCount": 40,
        "thoughtsTokenCount": 30,
        "totalTokenCount": 190,
    }
    assert normalize_gemini_usage(raw) == {
        "prompt_tokens": 120,
        "completion_tokens": 70,
        "total_tokens": 190,
        "reasoning_tokens": 30,
    }


def test_normalize_openai_usage_maps_known_fields():
    raw = {"prompt_tokens": 80, "completion_tokens": 20, "total_tokens": 100}
    assert normalize_openai_usage(raw) == {
        "prompt_tokens": 80,
        "completion_tokens": 20,
        "total_tokens": 100,
    }


def test_normalize_openai_usage_defaults_missing_fields_to_zero():
    assert normalize_openai_usage({}) == {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}


def test_normalize_huggingface_usage_includes_reasoning_tokens():
    raw = {
        "prompt_tokens": 80,
        "completion_tokens": 20,
        "total_tokens": 100,
        "completion_tokens_details": {"reasoning_tokens": 7},
    }
    assert normalize_huggingface_usage(raw) == {
        "prompt_tokens": 80,
        "completion_tokens": 20,
        "total_tokens": 100,
        "reasoning_tokens": 7,
    }
