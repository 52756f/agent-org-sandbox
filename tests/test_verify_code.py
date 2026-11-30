from tools.verify_code import check_syntax


def test_valid_python_passes():
    ok, message = check_syntax("app/util.py", "def add(a, b):\n    return a + b\n")
    assert ok is True


def test_invalid_python_fails_with_line_info():
    ok, message = check_syntax("app/util.py", "def add(a, b)\n    return a + b\n")
    assert ok is False
    assert "line" in message.lower()


def test_valid_json_passes():
    ok, message = check_syntax("config/data.json", '{"a": 1}')
    assert ok is True


def test_invalid_json_fails():
    ok, message = check_syntax("config/data.json", '{"a": 1,}')
    assert ok is False


def test_unknown_extension_passes_through_without_a_checker():
    ok, message = check_syntax("README.md", "# whatever, not parsed")
    assert ok is True
    assert "no syntax checker" in message.lower()
