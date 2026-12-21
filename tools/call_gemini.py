import json
import os
import sys
import urllib.request
from typing import Callable

import config
from tools.event_log import emit
from tools.jsonutil import extract_json_object
from tools.research_prompt import build_research_prompt
from tools.retry import call_with_backoff
from tools.usage import normalize_gemini_usage


def _debug(message: str) -> None:
    if os.environ.get("SUPERHIRN_DEBUG") == "1":
        print(f"[superhirn][gemini] {message}", file=sys.stderr)


def _gemini_tool_declarations(specs: list[dict]) -> list[dict]:
    return [
        {
            "name": spec["key"],
            "description": spec["description"],
            "parameters": spec["input_schema"],
        }
        for spec in specs
    ]


def _post_json(url: str, payload: dict, headers: dict, timeout: int) -> dict:
    """The only network-touching line in this module — tests monkeypatch this,
    never the real network, so no test ever calls out to Gemini."""
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def call_gemini(
    detail_prompt: str,
    project_files: list[str],
    task_type: str,
    project_context: dict[str, str] | None = None,
    mock: bool = False,
    tools: list[dict] | None = None,
    tool_executor: Callable[[str, dict], str] | None = None,
) -> dict:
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

    model = config.google_model_for(task_type)
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"

    prompt = build_research_prompt(detail_prompt, project_files, task_type, project_context)
    generation_config = {"temperature": 0, "responseMimeType": "application/json"}
    if config.GOOGLE_THINKING_LEVEL:
        generation_config["thinkingConfig"] = {"thinkingLevel": config.GOOGLE_THINKING_LEVEL}
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": generation_config,
    }
    if tools:
        payload["tools"] = [{"functionDeclarations": _gemini_tool_declarations(tools)}]

    rounds = 0
    while True:
        try:
            response = call_with_backoff(
                lambda: _post_json(
                    url, payload, {"Content-Type": "application/json"}, timeout=config.GEMINI_TIMEOUT
                )
            )
        except urllib.error.HTTPError as e:
            if e.code == 404:
                raise ValueError(
                    f"Gemini model {model!r} is not available (retired or unknown). "
                    "Set GOOGLE_MODEL to a supported model such as 'gemini-pro-latest'."
                ) from e
            raise

        candidate = response["candidates"][0]
        parts = candidate["content"]["parts"]
        text_parts = [p.get("text", "") for p in parts if "text" in p]
        call_parts = [p.get("functionCall") for p in parts if "functionCall" in p]

        if not call_parts:
            text = "".join(text_parts)
            if candidate.get("finishReason") == "MAX_TOKENS":
                raise ValueError("Gemini response was truncated (finishReason=MAX_TOKENS)")
            if not text.strip():
                raise ValueError("Gemini returned empty message content")
            break

        if not tool_executor:
            raise ValueError("Gemini requested a tool call but no MCP executor is configured")
        rounds += 1
        if rounds > config.WORKER_TOOL_MAX_ROUNDS:
            raise ValueError(f"Gemini exceeded {config.WORKER_TOOL_MAX_ROUNDS} MCP tool rounds")

        responses = []
        for call in call_parts:
            key = call.get("name", "")
            args = call.get("args") or {}
            _debug(f"call_tool {key} args={json.dumps(args, ensure_ascii=False, default=str)}")
            emit("gemini_tool_call", tool=key, arguments=args)
            result = tool_executor(key, args)
            _debug(f"tool_result {key}: {result[:1200]}")
            emit("gemini_tool_result", tool=key, result=result[:2000])
            responses.append(
                {"functionResponse": {"name": key, "response": {"result": result}}}
            )
        payload["contents"].append({"role": "model", "parts": parts})
        payload["contents"].append({"role": "user", "parts": responses})

    _debug(f"raw_text={text}")
    try:
        parsed = extract_json_object(text)
    except ValueError as e:
        raise ValueError(
            f"Gemini returned a response the verifier would reject: {e}"
        ) from e

    parsed["usage"] = normalize_gemini_usage(response.get("usageMetadata", {}))
    parsed["model"] = response.get("modelVersion", model)
    parsed["provider"] = "gemini"
    emit("gemini_response", model=parsed["model"], task_type=task_type, raw_text=text, parsed=parsed)
    return parsed
