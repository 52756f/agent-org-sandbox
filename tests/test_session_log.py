import json

from tools.session_log import write_session_log


def test_writes_json_file_at_given_timestamp(tmp_path):
    path = write_session_log(str(tmp_path), {"plan": {"steps": 2}}, timestamp="20260101T000000Z")

    assert path == str(tmp_path / "20260101T000000Z.json")
    assert json.loads(open(path).read()) == {"plan": {"steps": 2}}


def test_generates_a_timestamp_when_none_given(tmp_path):
    path = write_session_log(str(tmp_path), {"plan": "x"})
    assert path.startswith(str(tmp_path))
    assert path.endswith(".json")


def test_redacts_keys_that_look_like_secrets_anywhere_in_the_state(tmp_path):
    state = {
        "plan": "ok",
        "api_key": "sk-should-not-appear",
        "nested": {"DEEPSEEK_API_KEY": "sk-also-should-not-appear", "summary": "fine"},
    }

    path = write_session_log(str(tmp_path), state, timestamp="20260101T000000Z")
    logged = json.loads(open(path).read())

    assert logged["plan"] == "ok"
    assert logged["api_key"] == "<redacted>"
    assert logged["nested"]["DEEPSEEK_API_KEY"] == "<redacted>"
    assert logged["nested"]["summary"] == "fine"
    assert "sk-should-not-appear" not in open(path).read()
    assert "sk-also-should-not-appear" not in open(path).read()


def test_creates_sessions_directory_if_missing(tmp_path):
    sessions_dir = tmp_path / "does" / "not" / "exist"
    path = write_session_log(str(sessions_dir), {"plan": "x"}, timestamp="20260101T000000Z")
    assert sessions_dir.exists()
    assert path == str(sessions_dir / "20260101T000000Z.json")


def test_usage_counters_are_not_redacted(tmp_path):
    state = {
        "usage": {
            "prompt_tokens": 10,
            "completion_tokens": 5,
            "total_tokens": 15,
            "reasoning_tokens": 2,
        },
        "access_token": "secret",
    }

    path = write_session_log(str(tmp_path), state, timestamp="20260101T000000Z")
    logged = json.loads(open(path).read())

    assert logged["usage"]["prompt_tokens"] == 10
    assert logged["usage"]["completion_tokens"] == 5
    assert logged["usage"]["total_tokens"] == 15
    assert logged["usage"]["reasoning_tokens"] == 2
    assert logged["access_token"] == "<redacted>"
