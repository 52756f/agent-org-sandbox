"""Minimal MCP bridge for Superhirn."""

from __future__ import annotations

import asyncio
import json
from typing import Any

import config
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.client.streamable_http import streamable_http_client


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
        except Exception:
            parts.append(str(result))
    text = "\n".join(parts).strip()
    limit = max(1024, config.MCP_TOOL_RESULT_MAX_CHARS)
    if len(text) > limit:
        text = text[:limit] + f"\n... [gekuerzt: {len(text) - limit} Zeichen]"
    return text


def format_tool_list(tools: list[Any]) -> list[dict[str, Any]]:
    return [
        {
            "name": getattr(tool, "name", None),
            "description": getattr(tool, "description", None),
            "input_schema": getattr(tool, "input_schema", None).model_dump(mode="json")
            if getattr(getattr(tool, "input_schema", None), "model_dump", None)
            else None,
        }
        for tool in tools
    ]


def _stdio_session(server: dict[str, Any]):
    params = StdioServerParameters(
        command=server["command"],
        args=list(server.get("args") or []),
        env=server.get("env") or None,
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

    return {"tool": tool, "result": asyncio.run(_run())}
