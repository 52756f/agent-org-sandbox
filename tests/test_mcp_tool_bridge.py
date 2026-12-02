import tools.mcp_tool_bridge as bridge


def test_build_agent_mcp_context_filters_by_policy_and_executes(monkeypatch):
    monkeypatch.setattr(
        bridge,
        "list_mcp_tools",
        lambda server: [
            {
                "name": "execute_sql",
                "description": "run sql",
                "input_schema": {"type": "object", "properties": {"sql": {"type": "string"}}},
            },
            {"name": "list_schemas", "description": "schemas", "input_schema": {"type": "object"}},
        ],
    )
    monkeypatch.setattr(
        bridge,
        "call_mcp_tool",
        lambda server, tool, arguments: {"tool": tool, "result": f"{tool}:{arguments['sql']}"},
    )
    mcp_config = {
        "servers": {"pg": {"command": "postgres-mcp", "args": ["--access-mode=restricted"]}},
        "policy": {"researcher": {"pg": ["execute_sql"]}},
    }

    specs, execute = bridge.build_agent_mcp_context(mcp_config, "researcher")

    assert [spec["name"] for spec in specs] == ["execute_sql"]
    assert specs[0]["key"].startswith("pg__execute_sql")
    assert execute(specs[0]["key"], {"sql": "select 1"}) == "execute_sql:select 1"


def test_build_agent_mcp_context_executor_rechecks_policy(monkeypatch):
    monkeypatch.setattr(
        bridge,
        "list_mcp_tools",
        lambda server: [{"name": "execute_sql", "description": "sql", "input_schema": {"type": "object"}}],
    )
    monkeypatch.setattr(bridge, "call_mcp_tool", lambda *a, **k: {"result": "should not run"})
    mcp_config = {
        "servers": {"pg": {"command": "postgres-mcp"}},
        "policy": {"researcher": {"pg": []}},
    }

    specs, _execute = bridge.build_agent_mcp_context(mcp_config, "researcher")

    assert specs == []


def test_unreachable_mcp_server_emits_event_and_continues(monkeypatch):
    events = []
    monkeypatch.setattr(
        bridge,
        "emit",
        lambda *args, **kwargs: events.append((args, kwargs)),
    )

    def list_tools(server):
        if server.get("url") == "http://ok":
            return [{"name": "ok_tool", "description": "ok", "input_schema": {"type": "object"}}]
        raise ConnectionError("boom")

    monkeypatch.setattr(bridge, "list_mcp_tools", list_tools)
    mcp_config = {
        "servers": {
            "dead": {"url": "http://dead"},
            "ok": {"url": "http://ok"},
        },
        "policy": {"researcher": {"dead": ["*"], "ok": ["ok_tool"]}},
    }

    specs, _execute = bridge.build_agent_mcp_context(mcp_config, "researcher")

    assert [spec["name"] for spec in specs] == ["ok_tool"]
    unavailable = [event for event in events if event[0][0] == "mcp_server_unavailable"]
    assert len(unavailable) == 1
    assert unavailable[0][1]["server"] == "dead"
    assert "boom" in unavailable[0][1]["error"]
