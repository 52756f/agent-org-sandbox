import json

from tools.event_log import emit, rotate_event_log


def test_emit_writes_one_json_line(monkeypatch, tmp_path):
    path = tmp_path / "events.jsonl"
    monkeypatch.setenv("SUPERHIRN_EVENT_LOG", str(path))

    emit("gemini_tool_call", tool="run_readonly_query", arguments={"sql": "select 1"})
    emit("mcp_tool", tool="run_readonly_query", result="1", password="geheim")

    lines = path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2
    first = json.loads(lines[0])
    assert first["event"] == "gemini_tool_call"
    assert first["tool"] == "run_readonly_query"
    second = json.loads(lines[1])
    assert second["password"] == "***"


def test_rotate_event_log_keeps_three_and_drops_older(tmp_path):
    base = tmp_path / "events.jsonl"
    for suffix in ("", ".1", ".2", ".3", ".4"):
        (tmp_path / f"events.jsonl{suffix}").write_text(suffix + "\n")

    rotate_event_log(str(base), keep=3)

    assert not (tmp_path / "events.jsonl.3").exists()
    assert not (tmp_path / "events.jsonl.4").exists()
    assert (tmp_path / "events.jsonl.1").read_text() == "\n"
    assert (tmp_path / "events.jsonl.2").read_text() == ".1\n"
