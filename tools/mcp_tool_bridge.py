"""Build provider-agnostic MCP tool schemas and executors for worker turns.

The worker APIs receive tool declarations and call back into this module's
executor. Policy is checked again at execution time, so a model cannot request
something that was not in its configured allow-list.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Any

from tools.event_log import emit
from tools.mcp_client import call_mcp_tool, list_mcp_tools
from tools.mcp_policy import policy_allows


def _tool_key(server: str, tool: str) -> str:
    key = f"{server}__{tool}"
    key = re.sub(r"[^0-9A-Za-z_]", "_", key)
    if not re.match(r"^[A-Za-z_]", key):
        key = f"mcp_{key}"
    return key


def build_agent_mcp_context(
    mcp_config: dict[str, Any] | None,
    agent: str,
) -> tuple[list[dict[str, Any]], Callable[[str, dict[str, Any]], str]]:
    """Return (tool_specs, executor) for one worker agent."""
    if not mcp_config:
        return [], lambda key, arguments: ""

    servers = mcp_config.get("servers") or {}
    specs: list[dict[str, Any]] = []
    index: dict[str, tuple[str, str]] = {}

    for server, server_spec in servers.items():
        try:
            tools = list_mcp_tools(server_spec)
        except Exception as exc:  # noqa: BLE001 — an unreachable server must not disable the rest
            # One unreachable MCP server must not silently disable all tools,
            # but the worker also never receives an unrestricted fallback.
            emit(
                "mcp_server_unavailable",
                server=server,
                error=str(exc),
            )
            continue
        for tool in tools:
            name = tool.get("name")
            if not name or not policy_allows(mcp_config, agent, server, name):
                continue
            key = _tool_key(server, name)
            index[key] = (server, name)
            specs.append(
                {
                    "key": key,
                    "name": name,
                    "server": server,
                    "description": tool.get("description") or f"MCP tool {server}.{name}",
                    "input_schema": tool.get("input_schema") or {"type": "object"},
                }
            )

    def execute(key: str, arguments: dict[str, Any]) -> str:
        if key not in index:
            raise ValueError(f"unknown MCP tool key {key!r}")
        server, name = index[key]
        if not policy_allows(mcp_config, agent, server, name):
            raise PermissionError(f"MCP policy denies {server}.{name} for {agent}")
        result = call_mcp_tool(servers[server], name, arguments or {})
        text = str(result.get("result", ""))
        emit(
            "worker_mcp_tool",
            agent=agent,
            server=server,
            tool=name,
            arguments=arguments or {},
            result=text[:2000],
        )
        return text

    return specs, execute
