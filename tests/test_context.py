from tools.context import load_project_context, search_project_files


def test_loads_named_files_with_their_content(tmp_path):
    project = tmp_path / "project"
    (project / "app").mkdir(parents=True)
    (project / "app" / "main.py").write_text("x = 1\n")

    context = load_project_context(str(project), ["app/main.py"])

    assert context == {"app/main.py": "x = 1\n"}


def test_skips_paths_escaping_the_project(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    (tmp_path / "outside.py").write_text("secret\n")

    context = load_project_context(str(project), ["../outside.py"])

    assert context == {}


def test_skips_binary_files(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    (project / "blob.bin").write_bytes(b"\xff\xfe\x00\x01")

    context = load_project_context(str(project), ["blob.bin"])

    assert context == {}


def test_truncates_oversized_files_with_a_marker(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    (project / "big.txt").write_text("a" * 100)

    context = load_project_context(
        str(project), ["big.txt"], max_total_chars=50, max_file_chars=40
    )

    assert context["big.txt"].startswith("a" * 40)
    assert "gekuerzt" in context["big.txt"]


def test_search_project_files_finds_matching_line(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    (project / "app.py").write_text("x = 1\ndef handler():\n    return x\n")

    matches = search_project_files(str(project), ["app.py"], "def handler")

    assert matches == [{"file": "app.py", "line": 2, "snippet": "def handler():"}]


def test_search_project_files_is_case_insensitive(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    (project / "app.py").write_text("TODO: fix this\n")

    matches = search_project_files(str(project), ["app.py"], "todo")

    assert len(matches) == 1


def test_search_project_files_skips_paths_outside_project(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    (tmp_path / "outside.py").write_text("secret token here\n")

    matches = search_project_files(str(project), ["../outside.py"], "secret")

    assert matches == []


def test_search_project_files_respects_max_results(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    (project / "app.py").write_text("match\n" * 10)

    matches = search_project_files(str(project), ["app.py"], "match", max_results=3)

    assert len(matches) == 3


def test_search_project_files_truncates_very_long_lines(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    long_line = ("a" * 5000) + "needle" + ("b" * 5000)
    (project / "big.txt").write_text(long_line + "\n")

    matches = search_project_files(str(project), ["big.txt"], "needle")

    assert len(matches) == 1
    snippet = matches[0]["snippet"]
    assert len(snippet) <= 206  # 200-char window plus up to two "..." markers
    assert "needle" in snippet
