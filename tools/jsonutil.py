import json
import re

_FENCE = re.compile(r"```(?:json)?\s*(.*?)\s*```", re.DOTALL | re.IGNORECASE)


def extract_json_object(text: str) -> dict:
    """Parse a JSON object from a model response.

    Handles ```json fences, leading prose, and trailing prose. Raises ValueError
    (never returns a non-dict) so callers can turn malformed output into a
    contract failure instead of crashing the pipeline.
    """
    if not isinstance(text, str) or not text.strip():
        raise ValueError("empty model response")

    cleaned = text.strip()
    fenced = _FENCE.search(cleaned)
    if fenced:
        cleaned = fenced.group(1).strip()

    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError:
        start = cleaned.find("{")
        if start == -1:
            raise
        parsed, _ = json.JSONDecoder().raw_decode(cleaned[start:])

    if not isinstance(parsed, dict):
        raise ValueError(f"expected a JSON object, got {type(parsed).__name__}")
    return parsed
