"""Minimal MCP bridge for Superhirn."""

from __future__ import annotations

import asyncio
import json
import os
import re
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.client.streamable_http import streamable_http_client

import config
from tools.event_log import emit

_ENV_REF_RE = re.compile(r"\$\{?([A-Za-z_][A-Za-z0-9_]*)\}?")


def _expand_env(value: str) -> str:
    def replace(match: re.Match) -> str:
        name = match.group(1)
        if name not in os.environ:
            raise ValueError(f"mcp env reference {name!r} is not set")
        return os.environ[name]

    return _ENV_REF_RE.sub(replace, value)


def format_tool_result(result: Any) -> str:
    parts: list[str] = []
    for item in list(getattr(result, "content", None) or []):
        text = getattr(item, "text", None)
        if text is not None:
            parts.append(str(text))
    structured = getattr(result, "structured_content", None)
    if structured is not None:
        parts.append(json.dumps(structured, ensure_ascii=False, default=str))
    if not parts:
        try:
            parts.append(json.dumps(result.model_dump(mode="json"), ensure_ascii=False, default=str))
        except AttributeError:
            # Plain MCP results without a Pydantic model_dump fall back to repr.
            parts.append(str(result))
        except (TypeError, ValueError) as exc:
            # Surface serialization failures instead of silently masking them.
            emit("mcp_result_serialize_failed", error=str(exc))
            parts.append(str(result))
    text = "\n".join(parts).strip()
    limit = max(1024, config.MCP_TOOL_RESULT_MAX_CHARS)
    if len(text) > limit:
        text = text[:limit] + f"\n... [gekuerzt: {len(text) - limit} Zeichen]"
    return text


def format_tool_list(tools: list[Any]) -> list[dict[str, Any]]:
    formatted = []
    for tool in tools:
        schema = getattr(tool, "input_schema", None)
        if hasattr(schema, "model_dump"):
            schema = schema.model_dump(mode="json")
        elif not isinstance(schema, dict):
            schema = None
        formatted.append(
            {
                "name": getattr(tool, "name", None),
                "description": getattr(tool, "description", None),
                "input_schema": schema,
            }
        )
    return formatted


def _stdio_session(server: dict[str, Any]):
    raw_env = server.get("env") or {}
    env = {key: _expand_env(str(value)) for key, value in raw_env.items()} or None
    params = StdioServerParameters(
        command=server["command"],
        args=list(server.get("args") or []),
        env=env,
    )
    return stdio_client(params)


def _http_session(server: dict[str, Any]):
    return streamable_http_client(server["url"])


async def _list_tools(server: dict[str, Any]) -> list[Any]:
    if "command" in server:
        async with _stdio_session(server) as streams:
            read_stream, write_stream = streams
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()
                result = await session.list_tools()
                return list(result.tools)
    async with _http_session(server) as streams:
        read_stream, write_stream, _ = streams
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()
            result = await session.list_tools()
            return list(result.tools)


async def _call_tool(server: dict[str, Any], tool: str, arguments: dict[str, Any]) -> str:
    if "command" in server:
        async with _stdio_session(server) as streams:
            read_stream, write_stream = streams
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()
                result = await session.call_tool(tool, arguments=arguments)
                return format_tool_result(result)
    async with _http_session(server) as streams:
        read_stream, write_stream, _ = streams
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()
            result = await session.call_tool(tool, arguments=arguments)
            return format_tool_result(result)


def list_mcp_tools(server: dict[str, Any]) -> list[dict[str, Any]]:
    async def _run() -> list[Any]:
        async with asyncio.timeout(config.MCP_TOOL_TIMEOUT_SECONDS):
            return await _list_tools(server)

    return format_tool_list(asyncio.run(_run()))


def call_mcp_tool(server: dict[str, Any], tool: str, arguments: dict[str, Any]) -> dict:
    async def _run() -> str:
        async with asyncio.timeout(config.MCP_TOOL_TIMEOUT_SECONDS):
            return await _call_tool(server, tool, arguments or {})

    result = asyncio.run(_run())
    emit(
        "mcp_tool",
        tool=tool,
        arguments=arguments or {},
        result=result[:2000],
    )
    return {"tool": tool, "result": result}
