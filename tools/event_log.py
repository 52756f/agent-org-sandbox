"""Shared JSONL event hook for all Superhirn participants.

Set ``SUPERHIRN_EVENT_LOG`` (or pass ``--event-log`` to the CLI) and every
participant appends one JSON object per line. Start ``superhirn-log --follow``
in a second terminal to watch the conversation live.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import threading
import time
from typing import Any

_LOCK = threading.Lock()
_SENSITIVE_KEYS = {
    "api_key",
    "apikey",
    "authorization",
    "password",
    "secret",
    "hub_key",
    "private_key",
}


def _scrub(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            key: "***" if key.lower() in _SENSITIVE_KEYS else _scrub(val)
            for key, val in value.items()
        }
    if isinstance(value, list):
        return [_scrub(item) for item in value]
    return value


def _path() -> str:
    return os.environ.get("SUPERHIRN_EVENT_LOG", "")


def emit(event: str, **fields: Any) -> None:
    path = _path()
    if not path:
        return
    payload = {"ts": time.time(), "iso": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "event": event}
    payload.update(_scrub(fields))
    line = json.dumps(payload, ensure_ascii=False, default=str) + "\n"
    with _LOCK:
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(line)


def rotate_event_log(path: str | None = None, keep: int = 3) -> None:
    """Rotate the current event file before a new run.

    Keeps ``path``, ``path.1`` and ``path.2`` by default; older numbered files
    are deleted. Called once per CLI start, before any participant emits.
    """
    if not path:
        path = _path()
    if not path:
        return
    if keep < 1:
        raise ValueError("keep must be >= 1")

    base = Path(path)
    # Delete anything older than the retained window first.
    index = keep
    while True:
        old = Path(f"{base}.{index}")
        if not old.exists():
            break
        old.unlink()
        index += 1

    # Shift the retained files upward: current -> .1, .1 -> .2, ...
    for index in range(keep - 1, 0, -1):
        source = base if index == 1 else Path(f"{base}.{index - 1}")
        target = Path(f"{base}.{index}")
        if source.exists():
            if target.exists():
                target.unlink()
            source.replace(target)
