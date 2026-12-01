import json
import os
import sys
import urllib.error
import urllib.request
from typing import Callable

import config
from tools.event_log import emit
from tools.jsonutil import extract_json_object
from tools.research_prompt import build_research_prompt
from tools.retry import call_with_backoff
from tools.usage import normalize_huggingface_usage


def _debug(message: str) -> None:
    if os.environ.get("SUPERHIRN_DEBUG") == "1":
        print(f"[superhirn][huggingface] {message}", file=sys.stderr)


def _tool_declarations(specs: list[dict]) -> list[dict]:
    return [
        {
            "type": "function",
            "function": {
                "name": spec["key"],
                "description": spec["description"],
                "parameters": spec["input_schema"],
            },
        }
        for spec in specs
    ]


def _post_json(url: str, payload: dict, headers: dict, timeout: int) -> dict:
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _content_text(content: object) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(
            part.get("text", "")
            for part in content
            if isinstance(part, dict) and isinstance(part.get("text"), str)
        )
    return ""


def _parse_tool_arguments(raw: object, tool_name: str) -> dict:
    if isinstance(raw, dict):
        return raw
    if raw in (None, ""):
        return {}
    if not isinstance(raw, str):
        raise ValueError(f"HF tool {tool_name!r} returned non-object arguments")
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as e:
        raise ValueError(f"HF tool {tool_name!r} returned invalid JSON arguments") from e
    if not isinstance(parsed, dict):
        raise ValueError(f"HF tool {tool_name!r} arguments must decode to an object")
    return parsed


def call_huggingface(
    detail_prompt: str,
    project_files: list[str],
    task_type: str,
    project_context: dict[str, str] | None = None,
    mock: bool = False,
    tools: list[dict] | None = None,
    tool_executor: Callable[[str, dict], str] | None = None,
) -> dict:
    """ResearcherAgent backed by the Hugging Face Inference Providers router."""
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
            "usage": normalize_huggingface_usage({}),
        }

    api_key = os.environ.get("HF_TOKEN")
    if not api_key:
        raise RuntimeError(
            "HF_TOKEN is not set — cannot call Hugging Face in non-mock mode"
        )

    model = config.huggingface_model_for(task_type)
    prompt = build_research_prompt(detail_prompt, project_files, task_type, project_context)
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0,
    }
    if tools:
        payload["tools"] = _tool_declarations(tools)
        payload["tool_choice"] = "auto"

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    rounds = 0
    while True:
        try:
            response = call_with_backoff(
                lambda: _post_json(
                    config.HUGGINGFACE_API_URL,
                    payload,
                    headers,
                    timeout=config.HUGGINGFACE_TIMEOUT,
                )
            )
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):
                raise RuntimeError(
                    "Hugging Face rejected HF_TOKEN; create a token with "
                    "Inference Providers permission"
                ) from e
            if e.code == 404:
                raise ValueError(
                    f"Hugging Face model {model!r} is not available through the "
                    "selected provider; check HUGGINGFACE_MODEL"
                ) from e
            raise

        choices = response.get("choices") or []
        if not choices:
            raise ValueError("Hugging Face returned no choices")
        choice = choices[0]
        message = choice.get("message") or {}
        tool_calls = message.get("tool_calls") or []

        if not tool_calls:
            text = _content_text(message.get("content"))
            if choice.get("finish_reason") == "length":
                raise ValueError("Hugging Face response was truncated")
            if not text.strip():
                raise ValueError("Hugging Face returned empty message content")
            break

        if not tool_executor:
            raise ValueError(
                "Hugging Face requested a tool call but no MCP executor is configured"
            )
        rounds += 1
        if rounds > config.WORKER_TOOL_MAX_ROUNDS:
            raise ValueError(
                f"Hugging Face exceeded {config.WORKER_TOOL_MAX_ROUNDS} MCP tool rounds"
            )

        payload["messages"].append(
            {
                "role": "assistant",
                "content": message.get("content") or "",
                "tool_calls": tool_calls,
            }
        )
        for call in tool_calls:
            function = call.get("function") or {}
            key = function.get("name", "")
            args = _parse_tool_arguments(function.get("arguments"), key)
            _debug(f"call_tool {key} args={json.dumps(args, ensure_ascii=False, default=str)}")
            emit("huggingface_tool_call", tool=key, arguments=args)
            result = tool_executor(key, args)
            _debug(f"tool_result {key}: {result[:1200]}")
            emit("huggingface_tool_result", tool=key, result=result[:2000])
            payload["messages"].append(
                {
                    "role": "tool",
                    "tool_call_id": call.get("id", ""),
                    "name": key,
                    "content": result,
                }
            )

    _debug(f"raw_text={text}")
    try:
        parsed = extract_json_object(text)
    except ValueError as e:
        raise ValueError(
            f"Hugging Face returned a response the verifier would reject: {e}"
        ) from e

    parsed["usage"] = normalize_huggingface_usage(response.get("usage") or {})
    parsed["model"] = response.get("model", model)
    parsed["provider"] = "huggingface"
    emit(
        "huggingface_response",
        model=parsed["model"],
        task_type=task_type,
        raw_text=text,
        parsed=parsed,
    )
    return parsed
