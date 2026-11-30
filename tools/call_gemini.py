import json
import os
import re
import urllib.request

from tools.retry import call_with_backoff
from tools.usage import normalize_gemini_usage


def _post_json(url: str, payload: dict, headers: dict, timeout: int) -> dict:
    """The only network-touching line in this module — tests monkeypatch this,
    never the real network, so no test ever calls out to Gemini."""
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _extract_json_block(text: str) -> dict:
    """Models sometimes wrap JSON in ```json fences — strip those before parsing."""
    cleaned = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.MULTILINE).strip()
    return json.loads(cleaned)


def call_gemini(detail_prompt: str, project_files: list[str], task_type: str, mock: bool = False) -> dict:
    """ResearcherAgent wrapper (AGENT_ARCH.md). Gemini gets its own read access to
    `project_files` and returns {findings: [...], summary: str}. Real calls need
    GOOGLE_API_KEY; mock=True returns deterministic data for pipeline testing.
    """
    if mock:
        return {
            "findings": [
                {
                    "topic": task_type,
                    "finding": f"Mock finding for: {detail_prompt[:60]}",
                    "source": "mock",
                    "relevance": "high",
                }
            ],
            "summary": f"Mock research summary covering {len(project_files)} file(s).",
            "usage": normalize_gemini_usage({}),
        }

    api_key = os.environ.get("GOOGLE_API_KEY")
    if not api_key:
        raise RuntimeError("GOOGLE_API_KEY is not set — cannot call Gemini in non-mock mode")

    model = os.environ.get("GOOGLE_MODEL", "gemini-2.5-pro")
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"

    prompt = (
        "Du bist ResearcherAgent in Superhirn (siehe AGENT_ARCH.md). "
        f"task_type={task_type}. Projektdateien: {project_files}. "
        f"Auftrag: {detail_prompt}\n\n"
        'Antworte AUSSCHLIESSLICH mit JSON der Form '
        '{"findings": [{"topic": str, "finding": str, "source": str, "relevance": str}], "summary": str}.'
    )
    payload = {"contents": [{"parts": [{"text": prompt}]}]}

    response = call_with_backoff(
        lambda: _post_json(url, payload, {"Content-Type": "application/json"}, timeout=60)
    )

    try:
        text = response["candidates"][0]["content"]["parts"][0]["text"]
        parsed = _extract_json_block(text)
    except (KeyError, IndexError, json.JSONDecodeError) as e:
        raise ValueError(f"Gemini returned a response GeminiResearchVerifier's contract check would reject: {e}") from e

    parsed["usage"] = normalize_gemini_usage(response.get("usageMetadata", {}))
    return parsed
