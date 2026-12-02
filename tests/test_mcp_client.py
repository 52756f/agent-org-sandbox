import tools.mcp_client as mcp


def test_format_tool_result_uses_text_content():
    class Item:
        def __init__(self, text):
            self.text = text

    class Result:
        def __init__(self):
            self.content = [Item("hello")]

    assert mcp.format_tool_result(Result()) == "hello"


def test_format_tool_result_falls_back_to_repr_for_plain_object(monkeypatch):
    events = []
    monkeypatch.setattr(mcp, "emit", lambda *args, **kwargs: events.append((args, kwargs)))

    class Plain:
        pass

    obj = Plain()
    assert mcp.format_tool_result(obj) == str(obj)
    assert events == []


def test_format_tool_result_emits_on_serialization_failure(monkeypatch):
    events = []
    monkeypatch.setattr(mcp, "emit", lambda *args, **kwargs: events.append((args, kwargs)))

    class Broken:
        def model_dump(self, mode=None):
            raise ValueError("circular reference")

    obj = Broken()
    assert mcp.format_tool_result(obj) == str(obj)
    assert events[0][0][0] == "mcp_result_serialize_failed"
    assert "circular reference" in events[0][1]["error"]
