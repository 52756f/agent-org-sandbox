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

    specs, execute = bridge.build_agent_mcp_context(mcp_config, "researcher")

    assert specs == []
