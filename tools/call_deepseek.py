import json
import os
import re
import urllib.request

from tools.retry import call_with_backoff
from tools.usage import normalize_openai_usage


def _post_json(url: str, payload: dict, headers: dict, timeout: int) -> dict:
    """The only network-touching line in this module — tests monkeypatch this,
    never the real network, so no test ever calls out to DeepSeek."""
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _extract_json_block(text: str) -> dict:
    cleaned = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.MULTILINE).strip()
    return json.loads(cleaned)


def call_deepseek(
    detail_prompt: str,
    research_findings: dict | None,
    project_files: list[str],
    project_path: str,
    mock: bool = False,
) -> dict:
    """CoderAgent wrapper (AGENT_ARCH.md). DeepSeek proposes changes but never writes
    them itself here — `write_executed` is always False from this call, even if the
    model claims otherwise; actual writes happen only through tools.apply_changes
    after HITL Checkpoint 2 approves them.
    """
    if mock:
        target = project_files[0] if project_files else "app/new_file.py"
        return {
            "proposed_changes": [
                {
                    "file": f"{project_path.rstrip('/')}/{target}",
                    "action": "modify",
                    "diff_or_content": f"# mock fix for: {detail_prompt[:60]}\n",
                }
            ],
            "write_executed": False,
            "usage": normalize_openai_usage({}),
        }

    api_key = os.environ.get("DEEPSEEK_API_KEY")
    if not api_key:
        raise RuntimeError("DEEPSEEK_API_KEY is not set — cannot call DeepSeek in non-mock mode")

    url = "https://api.deepseek.com/chat/completions"
    prompt = (
        "Du bist CoderAgent in Superhirn (siehe AGENT_ARCH.md). "
        f"project_path={project_path}. Projektdateien: {project_files}. "
        f"Research-Findings: {research_findings}. Auftrag: {detail_prompt}\n\n"
        'Antworte AUSSCHLIESSLICH mit JSON der Form '
        '{"proposed_changes": [{"file": str, "action": "create|modify|delete", "diff_or_content": str}]}. '
        "Du schreibst hier nichts selbst — nur der Vorschlag wird zurueckgegeben."
    )
    payload = {
        "model": "deepseek-coder",
        "messages": [{"role": "user", "content": prompt}],
    }
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}",
    }

    response = call_with_backoff(lambda: _post_json(url, payload, headers, timeout=90))

    try:
        text = response["choices"][0]["message"]["content"]
        parsed = _extract_json_block(text)
    except (KeyError, IndexError, json.JSONDecodeError) as e:
        raise ValueError(f"DeepSeek returned a response DeepSeekCoderVerifier's contract check would reject: {e}") from e

    parsed["write_executed"] = False  # never trust the model's own claim
    parsed["usage"] = normalize_openai_usage(response.get("usage", {}))
    return parsed
