import json

import pytest

from tools.mcp_policy import (
    load_mcp_config,
    policy_allows,
    redacted_mcp_config,
    validate_mcp_config,
)


def _config():
    return {
        "servers": {
            "pg": {
                "command": "postgres-mcp",
                "args": ["--access-mode=restricted"],
                "env": {"DATABASE_URI": "postgresql://ro@localhost/db"},
            },
            "web": {"url": "http://127.0.0.1:8000/mcp"},
        },
        "policy": {
            "orchestrator": {"pg": ["execute_sql"]},
            "researcher": {"pg": "*", "web": ["search"]},
            "coder": {},
        },
    }


def test_load_mcp_config_roundtrip(tmp_path):
    path = tmp_path / "mcp.json"
    path.write_text(json.dumps(_config()))
    assert load_mcp_config(path)["servers"]["pg"]["command"] == "postgres-mcp"


def test_validate_mcp_config_rejects_ambiguous_transport():
    cfg = _config()
    cfg["servers"]["pg"]["url"] = "http://127.0.0.1:8000/mcp"
    with pytest.raises(ValueError):
        validate_mcp_config(cfg)


def test_policy_allows_enforces_default_deny():
    cfg = _config()
    assert policy_allows(cfg, "orchestrator", "pg", "execute_sql") is True
    assert policy_allows(cfg, "orchestrator", "pg", "list_schemas") is False
    assert policy_allows(cfg, "coder", "pg", "execute_sql") is False


def test_redacted_mcp_config_never_returns_env_or_url():
    assert redacted_mcp_config(_config()) == {
        "servers": ["pg", "web"],
        "policy": _config()["policy"],
    }
