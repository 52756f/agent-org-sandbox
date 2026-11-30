from pathlib import Path

import pytest

from tools.apply_changes import apply_changes
from tools.path_safety import PathEscapeError


def test_applies_create_action_inside_project_path(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    changes = [
        {"file": str(project / "src" / "new_file.py"), "action": "create", "content": "print('hi')\n"}
    ]

    applied = apply_changes(changes, str(project))

    assert applied == [str((project / "src" / "new_file.py").resolve())]
    assert (project / "src" / "new_file.py").read_text() == "print('hi')\n"


def test_rejects_change_escaping_project_path_and_applies_nothing(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    outside = tmp_path / "outside.py"
    changes = [
        {"file": str(project / "ok.py"), "action": "create", "content": "ok\n"},
        {"file": str(outside), "action": "create", "content": "evil\n"},
    ]

    with pytest.raises(PathEscapeError):
        apply_changes(changes, str(project))

    assert not (project / "ok.py").exists()
    assert not outside.exists()


def test_accepts_project_relative_path(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    changes = [{"file": "src/new.py", "action": "create", "content": "x = 1\n"}]

    applied = apply_changes(changes, str(project))

    assert applied == [str((project / "src" / "new.py").resolve())]
    assert (project / "src" / "new.py").read_text() == "x = 1\n"


def test_rejects_diff_content_and_writes_nothing(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    changes = [
        {"file": "ok.py", "action": "create", "content": "x = 1\n"},
        {
            "file": "app.py",
            "action": "modify",
            "content": "--- a/app.py\n+++ b/app.py\n@@ -1 +1 @@\n-x = 1\n+x = 2\n",
        },
    ]

    with pytest.raises(ValueError, match="diff"):
        apply_changes(changes, str(project))

    assert not (project / "ok.py").exists()
    assert not (project / "app.py").exists()


def test_rejects_legacy_diff_or_content_key(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    changes = [{"file": "app.py", "action": "modify", "diff_or_content": "x = 1\n"}]

    with pytest.raises(ValueError, match="content"):
        apply_changes(changes, str(project))

    assert not (project / "app.py").exists()
