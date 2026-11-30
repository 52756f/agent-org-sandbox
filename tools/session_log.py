import json
import re
import time
from pathlib import Path

# Match secret-bearing key names, but not usage counters such as
# prompt_tokens/completion_tokens/total_tokens (those must stay numeric so a
# session can be resumed and cost-tracked).
_SECRET_KEY_PATTERN = re.compile(
    r"(api[_-]?key|secret|password|(^|[_-])token($|[_-]))", re.IGNORECASE
)


def _scrub(value):
    if isinstance(value, dict):
        return {
            key: "<redacted>" if _SECRET_KEY_PATTERN.search(key) else _scrub(val)
            for key, val in value.items()
        }
    if isinstance(value, list):
        return [_scrub(item) for item in value]
    return value


def write_session_log(sessions_dir: str, state: dict, timestamp: str | None = None) -> str:
    """AGENT_ARCH.md Phase 4: one JSON log per /superhirn run — plan, outputs,
    verdicts, HITL decisions. Any key matching api_key/token/secret/password
    (case-insensitive, anywhere in the nested state) is redacted before writing,
    so a careless `state["usage"]["api_key"] = ...` can never leak into a log.
    """
    timestamp = timestamp or time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    sessions_path = Path(sessions_dir)
    sessions_path.mkdir(parents=True, exist_ok=True)

    path = sessions_path / f"{timestamp}.json"
    path.write_text(json.dumps(_scrub(state), indent=2, default=str))
    return str(path)
