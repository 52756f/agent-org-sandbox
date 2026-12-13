import json
import os
import sys
import time
from pathlib import Path

import config
from tools.event_log import emit
from tools.jsonutil import extract_json_object
from tools.usage import normalize_claude_console_usage


def _debug(message: str) -> None:
    if os.environ.get("SUPERHIRN_DEBUG") == "1":
        print(f"[superhirn][claude_console] {message}", file=sys.stderr)


def call_claude_console_json(
    *,
    model: str,
    system_prompt: str,
    prompt: str,
    role: str,
    mock: bool = False,
    mock_payload: dict | None = None,
    sleep=None,
    clock=None,
) -> dict:
    """Hand an orchestrator prompt to the Claude Code agent running in the same
    console via local request/response files — no ANTHROPIC_API_KEY, no network.

    A request file is written and the call blocks until a same-named response
    file appears (the human/agent in the console writes it) or the configured
    timeout elapses.

    ``sleep``/``clock`` are looked up as parameters, not module-level defaults,
    so tests can inject a fake clock without any real waiting — same pattern
    as ``tools.retry.call_with_backoff``.
    """
    if mock:
        parsed = dict(mock_payload or {})
        parsed.setdefault("usage", normalize_claude_console_usage({}))
        parsed.setdefault("model", model)
        return parsed

    if sleep is None:
        sleep = time.sleep
    if clock is None:
        clock = time.monotonic

    console_dir = Path(config.CLAUDE_CONSOLE_DIR)
    console_dir.mkdir(parents=True, exist_ok=True)

    # Nanosecond timestamp: plan/review/report can fire in quick succession
    # (e.g. research_review then code_review within the same second), so a
    # coarser timestamp could collide and overwrite a pending request.
    base_name = f"{role}-{time.time_ns()}"
    request_path = console_dir / f"{base_name}.request.json"
    response_path = console_dir / f"{base_name}.response.json"

    request_path.write_text(
        json.dumps(
            {"role": role, "system_prompt": system_prompt, "prompt": prompt},
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    emit("claude_console_request_written", role=role, path=str(request_path))
    _debug(f"request_written path={request_path}")

    deadline = clock() + config.CLAUDE_CONSOLE_TIMEOUT_SECONDS
    while not response_path.exists():
        if clock() >= deadline:
            raise TimeoutError(
                f"Claude-Console: keine Antwort innerhalb von "
                f"{config.CLAUDE_CONSOLE_TIMEOUT_SECONDS}s — beantworte die "
                f"Anfrage unter {request_path}"
            )
        sleep(config.CLAUDE_CONSOLE_POLL_SECONDS)

    raw_response = json.loads(response_path.read_text(encoding="utf-8"))
    emit("claude_console_response_received", role=role, path=str(response_path))
    _debug(f"response_received path={response_path}")

    text = raw_response.get("content") or ""
    try:
        parsed = extract_json_object(text)
    except ValueError as e:
        raise ValueError(
            f"Claude-Console-Antwort, die der Verifier ablehnen würde: {e}"
        ) from e

    _archive(request_path, response_path, console_dir)

    parsed["usage"] = normalize_claude_console_usage({})
    parsed["model"] = model
    return parsed


def _archive(request_path: Path, response_path: Path, console_dir: Path) -> None:
    archive_dir = console_dir / "archive"
    archive_dir.mkdir(parents=True, exist_ok=True)
    request_path.replace(archive_dir / request_path.name)
    response_path.replace(archive_dir / response_path.name)
