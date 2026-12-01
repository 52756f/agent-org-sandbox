"""MCP server configuration and allow-list policy."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def load_mcp_config(path: str | Path) -> dict[str, Any]:
    raw = Path(path).read_text(encoding="utf-8")
    config = json.loads(raw)
    validate_mcp_config(config)
    return config


def validate_mcp_config(config: Any) -> None:
    if not isinstance(config, dict):
        raise ValueError("mcp config: root must be an object")
    servers = config.get("servers")
    if not isinstance(servers, dict) or not servers:
        raise ValueError("mcp config: 'servers' must be a non-empty object")
    for name, server in servers.items():
        if not isinstance(name, str) or not isinstance(server, dict):
            raise ValueError(f"mcp config: server {name!r} must be an object")
        if ("command" in server) == ("url" in server):
            raise ValueError(
                f"mcp config: server {name!r} needs exactly one of 'command' or 'url'"
            )
        if "command" in server and not server["command"]:
            raise ValueError(f"mcp config: server {name!r} command must be non-empty")
        if "url" in server and not server["url"].startswith(("http://", "https://")):
            raise ValueError(f"mcp config: server {name!r} url must be http(s)")
        args = server.get("args")
        if args is not None and (not isinstance(args, list) or not all(isinstance(a, str) for a in args)):
            raise ValueError(f"mcp config: server {name!r} 'args' must be a list of strings")
        env = server.get("env")
        if env is not None and (not isinstance(env, dict) or not all(isinstance(k, str) for k in env)):
            raise ValueError(f"mcp config: server {name!r} 'env' must be an object of strings")
    policy = config.get("policy", {})
    if not isinstance(policy, dict):
        raise ValueError("mcp config: 'policy' must be an object")
    for agent in policy:
        if agent not in ("orchestrator", "researcher", "coder"):
            raise ValueError(f"mcp config: unknown policy agent {agent!r}")
        agent_policy = policy[agent]
        if not isinstance(agent_policy, dict):
            raise ValueError(f"mcp config: policy[{agent!r}] must be an object")
        for server, tools in agent_policy.items():
            if server not in servers:
                raise ValueError(f"mcp config: policy references unknown server {server!r}")
            if tools != "*" and (not isinstance(tools, list) or not all(isinstance(t, str) for t in tools)):
                raise ValueError(
                    f"mcp config: policy[{agent}][{server!r}] must be '*' or a list of tool names"
                )


def policy_allows(config: dict[str, Any], agent: str, server: str, tool: str) -> bool:
    if agent not in ("orchestrator", "researcher", "coder"):
        return False
    servers = config.get("servers", {})
    if server not in servers:
        return False
    allowed = ((config.get("policy") or {}).get(agent) or {}).get(server)
    return allowed == "*" or (isinstance(allowed, list) and tool in allowed)


def redacted_mcp_config(config: dict[str, Any] | None) -> dict[str, Any]:
    if not config:
        return {}
    return {
        "servers": sorted((config.get("servers") or {}).keys()),
        "policy": config.get("policy") or {},
    }
