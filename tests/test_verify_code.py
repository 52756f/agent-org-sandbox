from tools.verify_code import check_syntax, is_probably_diff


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


def test_detects_unified_diff():
    diff = "--- a/app.py\n+++ b/app.py\n@@ -1 +1 @@\n-x = 1\n+x = 2\n"
    assert is_probably_diff(diff) is True


def test_full_file_content_is_not_a_diff():
    assert is_probably_diff("def add(a, b):\n    return a + b\n") is False


def test_markdown_frontmatter_is_not_a_diff():
    assert is_probably_diff("---\ntitle: x\n---\n# Heading\n") is False
